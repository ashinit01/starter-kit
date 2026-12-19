#!/bin/bash
# Container entrypoint. Env: R2_* ; KIT_TASK=seedvr2 (default) | qwen | ltx ; optional HF_TOKEN, IDLE_EXIT_SEC, KIT_MODELS_DIR
set -e
export KIT_MODELS_DIR=${KIT_MODELS_DIR:-/models}
export HF_HUB_ENABLE_HF_TRANSFER=1
mkdir -p "$KIT_MODELS_DIR" /work
T0=$(date +%s)
python /opt/kit/fetch_models.py
echo "STARTUP models_sec=$(( $(date +%s) - T0 ))"
if [ "${KIT_TASK:-seedvr2}" = "seedvr2" ]; then exec python /opt/kit/worker.py; fi
# qwen / ltx: link models into ComfyUI and run the ComfyUI queue worker (one task per node)
for s in diffusion_models text_encoders vae loras latent_upscale_models; do
  mkdir -p /opt/ComfyUI/models/$s; [ -d "$KIT_MODELS_DIR/$s" ] && for f in "$KIT_MODELS_DIR/$s"/*; do ln -sf "$f" /opt/ComfyUI/models/$s/; done
done
exec python /opt/kit/worker_comfy.py
