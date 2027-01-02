# Lean CUDA 12.x RunPod Ephemeral Batch Worker.
# Zero baked model weights — downloads only required stage weights on boot into /tmp/models
# (Container Disk = $0/mo once pod terminates) or /runpod-volume/models when network_volume is used.
FROM runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    HF_HUB_ENABLE_HF_TRANSFER=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg git && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    boto3 \
    requests \
    pyyaml \
    huggingface_hub \
    hf_transfer \
    faster-whisper \
    soundfile

WORKDIR /workspace
COPY bootstrap.sh /workspace/bootstrap.sh
COPY runpod_worker.py /workspace/runpod_worker.py
RUN chmod +x /workspace/bootstrap.sh

CMD ["/workspace/bootstrap.sh"]
