# Generic GPU worker image: CUDA 12.8 (Blackwell + Ada), PyTorch, ComfyUI, SeedVR2 upscaler.
# No secrets and no models baked in. Models download from Hugging Face at start.
FROM nvidia/cuda:12.8.1-cudnn-runtime-ubuntu24.04
ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-venv python3-pip git ffmpeg ca-certificates curl openssh-server \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
RUN pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
ARG COMFY_REF=master
ARG SEEDVR2_REF=main
RUN git clone --depth 1 --branch ${COMFY_REF} https://github.com/comfyanonymous/ComfyUI /opt/ComfyUI \
 && pip install -r /opt/ComfyUI/requirements.txt
RUN git clone --depth 1 --branch ${SEEDVR2_REF} https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler \
      /opt/ComfyUI/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler \
 && pip install -r /opt/ComfyUI/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler/requirements.txt
# LTX-2.5 + Qwen-Image-Edit run through core ComfyUI nodes; LTXVideo/VHS custom nodes mirror the E02 GPU setup.
# Qwen and LTX are never loaded together: each node runs ONE task (KIT_TASK=qwen|ltx), see start.sh.
RUN git clone --depth 1 https://github.com/Lightricks/ComfyUI-LTXVideo /opt/ComfyUI/custom_nodes/ComfyUI-LTXVideo \
 && git clone --depth 1 https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite /opt/ComfyUI/custom_nodes/ComfyUI-VideoHelperSuite \
 && for d in ComfyUI-LTXVideo ComfyUI-VideoHelperSuite; do [ -f /opt/ComfyUI/custom_nodes/$d/requirements.txt ] && pip install -r /opt/ComfyUI/custom_nodes/$d/requirements.txt || true; done
RUN pip install boto3 "huggingface_hub[hf_xet]" hf_transfer
COPY scripts/ /opt/kit/
RUN chmod +x /opt/kit/*.sh /opt/kit/*.py
WORKDIR /opt/kit
CMD ["/opt/kit/start.sh"]
