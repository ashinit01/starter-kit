"""ComfyUI queue worker for ONE task type per node (KIT_TASK=qwen|ltx). Never both on one node (OOM lesson).
Jobs in R2 <QUEUE_PREFIX><id>.json:
 qwen_still: {"mode":"qwen_still","images":["in/a.png",...],"prompt":"..","seed":1,"width":1344,"height":768,"output":"out/x.png"}
 ltx_a2v:    {"mode":"ltx_a2v","image":"in/k.png","audio":"in/a.wav","prompt":"..","neg":"..","dur":5.334,"seed":1,"output":"out/x.mp4"}
Stops at the first error (writes errors/<id>.txt + <id>.failed and exits 1). Timings go to timings/<id>.json."""
import os, sys, json, time, glob, shutil, subprocess, urllib.request, urllib.parse, boto3
from botocore.exceptions import ClientError
b = os.environ["R2_BUCKET"]; TASK = os.environ["KIT_TASK"]
s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                  aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
PFX = os.environ.get("QUEUE_PREFIX", "jobs/"); IDLE = int(os.environ.get("IDLE_EXIT_SEC", "120")); CLAIM_TTL = int(os.environ.get("CLAIM_TTL_SEC", "1800"))
CM = "/opt/ComfyUI"; URL = "http://127.0.0.1:8188"; WF = "/opt/kit/workflows"
MODES = {"qwen": "qwen_still", "ltx": "ltx_a2v"}
def exists(k):
    try: s3.head_object(Bucket=b, Key=k); return True
    except ClientError: return False
def claim(jid):
    k = f"claims/{jid}"
    try:
        if time.time() - s3.head_object(Bucket=b, Key=k)["LastModified"].timestamp() < CLAIM_TTL: return False
    except ClientError: pass
    s3.put_object(Bucket=b, Key=k, Body=os.uname().nodename.encode()); return True
def jobs():
    out = []
    for pg in s3.get_paginator("list_objects_v2").paginate(Bucket=b, Prefix=PFX):
        out += [o["Key"] for o in pg.get("Contents", []) if o["Key"].endswith(".json")]
    return sorted(out)
def post(path, obj):
    return json.loads(urllib.request.urlopen(urllib.request.Request(URL + path, json.dumps(obj).encode(), {"Content-Type": "application/json"}), timeout=60).read())
def comfy_up():
    try: urllib.request.urlopen(URL + "/system_stats", timeout=5); return True
    except Exception: return False
def start_comfy():
    if comfy_up(): return
    subprocess.Popen(["python", "main.py", "--listen", "127.0.0.1", "--port", "8188"], cwd=CM, stdout=open("/work/comfy.log", "a"), stderr=subprocess.STDOUT)
    for _ in range(120):
        if comfy_up(): return
        time.sleep(3)
    raise RuntimeError("comfy did not start")
def run_prompt(p, timeout=3600):
    pid = post("/prompt", {"prompt": p})["prompt_id"]; t0 = time.time()
    while time.time() - t0 < timeout:
        h = json.loads(urllib.request.urlopen(f"{URL}/history/{pid}", timeout=30).read())
        if pid in h:
            st = h[pid]["status"]
            if st.get("status_str") == "error": raise RuntimeError("comfy error: " + json.dumps(st.get("messages", []))[-1500:])
            return h[pid]["outputs"]
        time.sleep(3)
    raise RuntimeError("comfy timeout")
def files_of(outs):
    r = []
    for o in outs.values():
        for k in ("images", "videos", "gifs"):
            for f in o.get(k, []): r.append(os.path.join(CM, f.get("type", "output"), f.get("subfolder", ""), f["filename"]))
    return [f for f in r if os.path.exists(f) and not f.endswith((".png.tmp",))]
def prep_inputs(job, jid):
    names = []
    for n, k in enumerate(job.get("images") or [job.get("image")]):
        nm = f"{jid}_img{n}{os.path.splitext(k)[1]}"; s3.download_file(b, k, f"{CM}/input/{nm}"); names.append(nm)
    return names
def do_qwen(jid, job):
    w = json.load(open(f"{WF}/qwen_edit_2511_ref_api.json")); names = prep_inputs(job, jid)
    w["20"] = dict(class_type="LoadImage", inputs=dict(image=names[0])); ins = dict(image1=["20", 0])
    for n, nm in enumerate(names[1:], 2):
        w[str(19 + n)] = dict(class_type="LoadImage", inputs=dict(image=nm)); ins[f"image{n}"] = [str(19 + n), 0]
    w["7"]["inputs"].update(prompt=job["prompt"], **ins); w["9"]["inputs"].update(width=job.get("width", 1344), height=job.get("height", 768))
    w["10"]["inputs"]["seed"] = job.get("seed", 1); w["12"]["inputs"]["filename_prefix"] = f"w/{jid}"
    return run_prompt(w)
def do_ltx(jid, job):
    w = json.load(open(f"{WF}/ltx25_a2v_api.json")); names = prep_inputs(job, jid)
    an = f"{jid}.wav"; s3.download_file(b, job["audio"], f"{CM}/input/{an}")
    w["2004"]["inputs"]["image"] = names[0]; w["5600"]["inputs"]["audio"] = an; w["5512"]["inputs"]["value"] = job["dur"]
    w["5508"]["inputs"]["value"] = job["prompt"]; w["5509"]["inputs"]["value"] = job.get("neg", w["5509"]["inputs"]["value"]); w["4852"]["inputs"]["filename_prefix"] = f"w/{jid}"
    for n in ("5516:4832", "5517:4967"):
        k = "noise_seed" if "noise_seed" in w[n]["inputs"] else "seed"; w[n]["inputs"][k] = job.get("seed", 1)
    return run_prompt(w)
def fail(jid, e):
    print("FAILED", jid, e, flush=True)
    s3.put_object(Bucket=b, Key=f"errors/{jid}.txt", Body=str(e).encode()); s3.put_object(Bucket=b, Key=f"{PFX}{jid}.failed", Body=str(e).encode())
    try: s3.upload_file("/work/comfy.log", b, f"logs/{jid}.comfy.log")
    except Exception: pass
    sys.exit(1)
import progress
os.makedirs("/work", exist_ok=True); T_BOOT = time.time(); progress.put(phase="loading")
start_comfy(); progress.put(phase="idle"); print(f"STARTUP comfy_ready_sec={time.time()-T_BOOT:.0f}", flush=True)
last = time.time(); first = True
while True:
    did = False
    for k in jobs():
        jid = os.path.basename(k)[:-5]; job = json.loads(s3.get_object(Bucket=b, Key=k)["Body"].read())
        if job.get("mode") != MODES[TASK] or exists(job["output"]) or not claim(jid): continue
        print("job", jid, flush=True); t0 = time.time(); progress.put(phase="rendering", job=jid)
        try:
            outs = (do_qwen if TASK == "qwen" else do_ltx)(jid, job); fs = files_of(outs)
            if not fs: raise RuntimeError("no output file from comfy")
            t_run = time.time() - t0
            s3.upload_file(fs[0], b, job["output"])
            s3.put_object(Bucket=b, Key=f"timings/{jid}.json", Body=json.dumps(dict(task=TASK, run_sec=round(t_run, 1), first_job=first, size=os.path.getsize(fs[0]), node=os.uname().nodename, up_sec=round(time.time()-T_BOOT))).encode())
            print(f"done {jid} run_sec={t_run:.1f}", flush=True); first = False; progress.put(phase="idle", done=progress.STATE["done"] + 1)
        except Exception as e: fail(jid, e)
        did = True; last = time.time()
    if not did and time.time() - last > IDLE: progress.put(phase="exited"); print("queue empty, exiting"); break
    if not did: time.sleep(5)
