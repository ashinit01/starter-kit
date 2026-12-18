"""Models are fetched at start, never baked into the image. SeedVR2 CLI also auto-downloads on first use."""
import os
from huggingface_hub import hf_hub_download
d = os.environ.get("KIT_MODELS_DIR", "/models")
os.makedirs(f"{d}/SEEDVR2", exist_ok=True)
repo = "numz/SeedVR2_comfyUI"
for f in [os.environ.get("DIT_MODEL", "seedvr2_ema_3b_fp8_e4m3fn.safetensors"), "ema_vae_fp16.safetensors"]:
    hf_hub_download(repo, f, local_dir=f"{d}/SEEDVR2", token=os.environ.get("HF_TOKEN") or None)
print("models ready")
