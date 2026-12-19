# Handoff: starter-kit (GPU worker image)  [updated 2026-12-19]
Image: ghcr.io/ashinit01/starter-kit:latest (public, built by GitHub Actions on push to main).
R2 bucket: clip-queue (keys in Mac pipeline/.env.txt: R2_*). Layout: jobs/<id>.json, in/, out/, claims/, errors/, logs/, jobs/<id>.failed.
Test results (CloudRift 5090, 1 clip 406x720, 129 frames): pull 3m10s, models ~45s, upscale 2m20s (0.9 fps), peak 23.4/32 GB, ~$0.12 GPU (+$1 block billing). Output works; was 1080x1914 -> worker now forces 1080x1920 via ffmpeg (verified locally on synthetic clip, NOT yet re-run on GPU).
Settings that worked: batch 9, --vae_encode_tiled --vae_decode_tiled, --vae_offload_device cpu, 3B fp8.
Next: (1) wait for rebuild, (2) Mac script to enqueue clips + sync results + start/stop machines, (3) 1-clip re-smoke of the 1080x1920 fix before any batch, (4) Spheron/Salad provider setup, (5) 720->1080 mode check. Feed true 9:16 even-width inputs (e.g. 406x720 crop).
Local test output: Mac tests/upscale_test/out_test1.mp4. Leftover R2 test files: in/test1.mp4, out/test1.mp4, logs.
