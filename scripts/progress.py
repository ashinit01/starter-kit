"""Progress heartbeat to R2: progress/<node>.json {phase, gb, total_gb, done, t}. Phases: pulling(no: image pull is invisible here), downloading, loading, rendering, idle, done."""
import os, json, time, threading, subprocess, boto3
NODE = os.uname().nodename; _s3 = None; STATE = {"phase": "starting", "gb": 0.0, "total_gb": float(os.environ.get("TOTAL_GB", "37")), "done": 0, "t0": time.time()}
def _c():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    return _s3
def put(**kw):
    STATE.update(kw); STATE["t"] = time.time(); STATE["since_start_sec"] = round(time.time() - STATE["t0"])
    try: _c().put_object(Bucket=os.environ["R2_BUCKET"], Key=f"progress/{NODE}.json", Body=json.dumps(dict(STATE, node=NODE, machine=os.environ.get("SALAD_MACHINE_ID"), task=os.environ.get("KIT_TASK"))).encode())
    except Exception: pass
def _du(d):
    try: return int(subprocess.run(["du", "-sb", d], capture_output=True, text=True).stdout.split()[0])
    except Exception: return 0
def watch_download(dirs=("/models",), every=15):
    def loop():
        while STATE["phase"] == "downloading":
            put(gb=round(sum(_du(d) for d in dirs) / 1e9, 2)); time.sleep(every)
    put(phase="downloading"); t = threading.Thread(target=loop, daemon=True); t.start()
