# Handoff: starter-kit (GPU worker image)
State (2026-12-18): repo ashinit01/starter-kit pushed; GitHub Actions build SUCCEEDED -> ghcr.io/ashinit01/starter-kit:latest.
Next:
1. Ashish sets the package Public (github.com/users/ashinit01/packages/container/starter-kit/settings -> Change visibility).
2. R2 bucket + API token (jobs/, in/, out/, claims/, errors/ prefixes); never commit keys.
3. 1-clip smoke test on a GPU (needs Ashish's yes, cost first).
Unverified: HF model names in scripts/fetch_models.py (numz/SeedVR2_comfyUI), SeedVR2 CLI flags (README only), 9:16 resolution handling in worker.py, runtime on 5090.
