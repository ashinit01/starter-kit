"""Models are fetched at start, never baked into the image. KIT_TASK picks the set: seedvr2 (default) | qwen | ltx.
Qwen and LTX are never fetched or loaded on the same node."""
import os, shutil
from huggingface_hub import hf_hub_download
d = os.environ.get("KIT_MODELS_DIR", "/models"); tok = os.environ.get("HF_TOKEN") or None
task = os.environ.get("KIT_TASK", "seedvr2")
import progress
os.environ.setdefault("TOTAL_GB", {"ltx": "37", "ltxa": "37", "ltxi": "40", "qwen": "31", "seedvr2": "5"}.get(task, "37")); progress.STATE["total_gb"] = float(os.environ["TOTAL_GB"]); progress.watch_download()
def get(repo, f, sub):
    os.makedirs(f"{d}/{sub}", exist_ok=True)
    p = hf_hub_download(repo, f, local_dir="/models/_dl", token=tok)
    shutil.move(p, f"{d}/{sub}/{os.path.basename(f)}")
if task == "seedvr2":
    os.makedirs(f"{d}/SEEDVR2", exist_ok=True)
    for f in [os.environ.get("DIT_MODEL", "seedvr2_ema_3b_fp8_e4m3fn.safetensors"), "ema_vae_fp16.safetensors"]:
        hf_hub_download("numz/SeedVR2_comfyUI", f, local_dir=f"{d}/SEEDVR2", token=tok)
elif task == "qwen":
    get("Comfy-Org/Qwen-Image-Edit_ComfyUI", "split_files/diffusion_models/qwen_image_edit_2511_fp8mixed.safetensors", "diffusion_models")
    get("Comfy-Org/Qwen-Image_ComfyUI", "split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors", "text_encoders")
    get("Comfy-Org/Qwen-Image_ComfyUI", "split_files/vae/qwen_image_vae.safetensors", "vae")
    get("lightx2v/Qwen-Image-Edit-2511-Lightning", "Qwen-Image-Edit-2511-Lightning-8steps-V1.0-bf16.safetensors", "loras")
elif task == "ltxi":
    for f, sub in [("diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors", "diffusion_models"),
                   ("text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "text_encoders"),
                   ("vae/ltx-2.5-video-vae-bf16.safetensors", "vae"), ("vae/ltx-2.5-audio-vae-bf16.safetensors", "vae"),
                   ("latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors", "latent_upscale_models")]:
        get("Lightricks/LTX-2.5", f, sub)
elif task in ("ltx", "ltxa"):
    for f, sub in [("diffusion_models/ltx-2.5-22b-distilled-transformer-nvfp4.safetensors", "diffusion_models"),
                   ("text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "text_encoders"),
                   ("vae/ltx-2.5-video-vae-bf16.safetensors", "vae"), ("vae/ltx-2.5-audio-vae-bf16.safetensors", "vae"),
                   ("latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors", "latent_upscale_models")]:
        get("Lightricks/LTX-2.5", f, sub)
shutil.rmtree("/models/_dl", ignore_errors=True)
progress.put(phase="loading"); print("models ready", task)
