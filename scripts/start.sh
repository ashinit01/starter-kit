#!/bin/bash
# Container entrypoint. Env: R2_ENDPOINT R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY R2_BUCKET
# optional: HF_TOKEN, MODE (upscale_9x16|upscale_720_1080), IDLE_EXIT_SEC, KIT_MODELS_DIR
set -e
export KIT_MODELS_DIR=${KIT_MODELS_DIR:-/models}
mkdir -p "$KIT_MODELS_DIR" /work
python /opt/kit/fetch_models.py
exec python /opt/kit/worker.py
