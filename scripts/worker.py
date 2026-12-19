"""Queue worker. One clip at a time, resumable.
Bucket layout:  jobs/<id>.json  -> {"input":"in/x.mp4","output":"out/x.mp4","mode":"upscale_9x16"}
                in/...  out/...  claims/<id>   (claim marker)
Skips jobs whose output already exists, so a reclaimed spot machine only loses the current clip.
Exits when no jobs are left for IDLE_EXIT_SEC (default 120)."""
import os, sys, json, time, subprocess, boto3
from botocore.exceptions import ClientError

b = os.environ["R2_BUCKET"]
s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"],
                  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                  aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
PFX = os.environ.get("QUEUE_PREFIX", "jobs/")   # per-batch queue: jobs16/ etc, so batches never share workers
IDLE = int(os.environ.get("IDLE_EXIT_SEC", "120"))
CLAIM_TTL = int(os.environ.get("CLAIM_TTL_SEC", "1800"))
DIT = os.environ.get("DIT_MODEL", "seedvr2_ema_3b_fp8_e4m3fn.safetensors")
MD = os.environ.get("KIT_MODELS_DIR", "/models") + "/SEEDVR2"
CLI = "/opt/ComfyUI/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler/inference_cli.py"

def exists(k):
    try: s3.head_object(Bucket=b, Key=k); return True
    except ClientError: return False

def list_jobs():
    out = []
    p = s3.get_paginator("list_objects_v2")
    for pg in p.paginate(Bucket=b, Prefix=PFX):
        out += [o["Key"] for o in pg.get("Contents", []) if o["Key"].endswith(".json")]
    return sorted(out)

def claim(jid):
    k = f"claims/{jid}"
    try:
        age = time.time() - s3.head_object(Bucket=b, Key=k)["LastModified"].timestamp()
        if age < CLAIM_TTL: return False
    except ClientError: pass
    s3.put_object(Bucket=b, Key=k, Body=os.uname().nodename.encode())
    return True

def run(job):
    os.makedirs("/work", exist_ok=True)
    src, dst = "/work/in.mp4", "/work/out.mp4"
    s3.download_file(b, job["input"], src)
    mode = job.get("mode", "upscale_9x16")
    res = job.get("resolution", 1920 if mode == "upscale_9x16" else 1080)
    # 9x16: short side is 1080 for portrait (405x720 -> 1080x1920). 720->1080: short side 1080.
    cmd = ["python", CLI, src, "--output", dst, "--output_format", "mp4",
           "--resolution", str(1080), "--dit_model", DIT, "--model_dir", MD,
           "--batch_size", str(job.get("batch_size", 9)), "--video_backend", "ffmpeg",
           "--vae_encode_tiled", "--vae_decode_tiled",
           "--vae_offload_device", "cpu"]
    if os.environ.get("DIT_OFFLOAD", "0") == "1":
        cmd += ["--dit_offload_device", "cpu"]
    log = "/work/job.log"
    with open(log, "w") as lf:
        r = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
    print(open(log).read()[-3000:], flush=True)
    if r.returncode != 0:
        s3.upload_file(log, b, f"logs/{os.path.basename(job['output'])}.log")
        raise RuntimeError(f"upscale exit {r.returncode}")
    if mode in ("upscale_9x16", "upscale_16x9"):  # SeedVR2 keeps aspect (e.g. 1080x1914); force exact size
        W, H = (1080, 1920) if mode == "upscale_9x16" else (1920, 1080)
        fin = "/work/final.mp4"
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
        if mode == "upscale_16x9":  # long parts: 2.5 Mbps cap (job/env settable); audio copied from the input if it has any
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", dst, "-i", src, "-map", "0:v:0", "-map", "1:a:0?", "-vf", vf,
                   "-c:v", "libx264", "-crf", str(job.get("crf", os.environ.get("LONG_CRF", "20"))), "-maxrate", job.get("maxrate", os.environ.get("LONG_MAXRATE", "2500k")),
                   "-bufsize", job.get("bufsize", os.environ.get("LONG_BUFSIZE", "5000k")), "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", fin]
        else:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", dst, "-vf", vf, "-c:v", "libx264", "-crf", "14",
                   "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", fin]
        subprocess.run(cmd, check=True)
        os.replace(fin, dst)
    s3.upload_file(dst, b, job["output"])
    for f in (src, dst): os.remove(f)

CHUNK = int(os.environ.get("CHUNK", "8"))   # 16:9 jobs: model loaded once per chunk (directory mode + cache flags)

def finish16(jid, job, src, raw):
    dst = f"/work/{jid}.final.mp4"
    W, H = 1920, 1080
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-i", src, "-map", "0:v:0", "-map", "1:a:0?", "-vf", vf,
                    "-c:v", "libx264", "-crf", str(job.get("crf", os.environ.get("LONG_CRF", "20"))),
                    "-maxrate", job.get("maxrate", os.environ.get("LONG_MAXRATE", "2500k")),
                    "-bufsize", job.get("bufsize", os.environ.get("LONG_BUFSIZE", "5000k")),
                    "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", dst], check=True)
    s3.upload_file(dst, b, job["output"]); os.remove(dst)

def run_chunk(items):  # items: [(jid, job)] all upscale_16x9
    import shutil, glob
    shutil.rmtree("/work/ci", ignore_errors=True); shutil.rmtree("/work/co", ignore_errors=True)
    os.makedirs("/work/ci"); os.makedirs("/work/co")
    for jid, job in items: s3.download_file(b, job["input"], f"/work/ci/{jid}.mp4")
    cmd = ["python", CLI, "/work/ci", "--output", "/work/co", "--output_format", "mp4",
           "--resolution", "1080", "--dit_model", DIT, "--model_dir", MD,
           "--batch_size", str(items[0][1].get("batch_size", 9)), "--video_backend", "ffmpeg",
           "--vae_encode_tiled", "--vae_decode_tiled", "--cache_dit", "--cache_vae",
           "--dit_offload_device", "cpu", "--vae_offload_device", "cpu"]
    with open("/work/job.log", "w") as lf:
        r = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
    print(open("/work/job.log").read()[-3000:], flush=True)
    if r.returncode != 0:
        s3.upload_file("/work/job.log", b, f"logs/chunk_{items[0][0]}.log")
        raise RuntimeError(f"upscale exit {r.returncode}")
    for jid, job in items:
        outs = sorted(glob.glob(f"/work/co/{jid}*.mp4"))
        if not outs: raise RuntimeError(f"no output for {jid}")
        finish16(jid, job, f"/work/ci/{jid}.mp4", outs[0])
        print("done", jid, flush=True)
    shutil.rmtree("/work/ci", ignore_errors=True); shutil.rmtree("/work/co", ignore_errors=True)

def fail(jid, e):
    print("FAILED", jid, e, flush=True)
    s3.put_object(Bucket=b, Key=f"errors/{jid}.txt", Body=str(e).encode())
    s3.put_object(Bucket=b, Key=f"{PFX}{jid}.failed", Body=str(e).encode())
    sys.exit(1)

last_work = time.time()
while True:
    did = False; batch = []
    for k in list_jobs():
        jid = os.path.basename(k)[:-5]
        job = json.loads(s3.get_object(Bucket=b, Key=k)["Body"].read())
        if exists(job["output"]) or not claim(jid): continue
        if job.get("mode") == "upscale_16x9" and CHUNK > 1:
            batch.append((jid, job))
            if len(batch) >= CHUNK: break
            continue
        print("job", jid, flush=True)
        try: run(job)
        except Exception as e: fail(jid, e)
        did = True; last_work = time.time()
    if batch:
        print("chunk", [j for j, _ in batch], flush=True)
        try: run_chunk(batch)
        except Exception as e: fail(batch[0][0], e)
        did = True; last_work = time.time()
    if not did and time.time() - last_work > IDLE:
        print("queue empty, exiting"); break
    if not did: time.sleep(10)
