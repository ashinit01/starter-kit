# starter-kit
Generic GPU worker image (CUDA 12.8, PyTorch, ComfyUI, SeedVR2 upscaler). No secrets, no models baked in.
Run: `docker run --gpus all -e R2_ENDPOINT=... -e R2_BUCKET=... -e R2_ACCESS_KEY_ID=... -e R2_SECRET_ACCESS_KEY=... ghcr.io/ashinit01/starter-kit:latest`
Jobs: put `jobs/<id>.json` ({"input","output","mode"}) in the bucket. Worker processes one clip at a time and skips finished outputs.
