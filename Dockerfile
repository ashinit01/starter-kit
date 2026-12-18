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
# Room for more nodes later (LTX, Qwen-Image-Edit): add git clone + pip lines here.
RUN pip install boto3 huggingface_hub
COPY scripts/ /opt/kit/
RUN chmod +x /opt/kit/*.sh /opt/kit/*.py
WORKDIR /opt/kit
CMD ["/opt/kit/start.sh"]
