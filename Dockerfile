FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    ffmpeg \
    imagemagick \
    fonts-dejavu \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Relax ImageMagick security policies for MoviePy TextClip compatibility.
# MoviePy writes caption text to a temp file and invokes convert with @/tmp/...;
# Debian's default policy.xml blocks path pattern "@*" (and other rights=none rules).
# Rebuild with --no-cache if this layer was previously cached with a weaker fix:
#   docker compose build --no-cache clawupload worker scheduler
RUN set -eux; \
    for policy in /etc/ImageMagick-6/policy.xml /etc/ImageMagick-7/policy.xml; do \
      if [ -f "$policy" ]; then \
        sed -i 's/rights="none"/rights="read|write"/g' "$policy"; \
        sed -i 's/policy domain="path" rights="none" pattern="@\*"/policy domain="path" rights="read|write" pattern="@*"/g' "$policy"; \
      fi; \
    done

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY app/configs ./app/configs

RUN mkdir -p \
    /app/output/shorts \
    /app/output/long \
    /app/output/thumbnails \
    /app/temp/images \
    /app/temp/audio \
    /app/temp/clips \
    /app/temp/frames \
    /app/temp/subtitles \
    /app/temp/scripts \
    /app/assets/music \
    /app/logs

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/app
ENV OPENROUTER_API_KEY=""
ENV YOUTUBE_ACCESS_TOKEN=""
ENV YOUTUBE_ACCESS_TOKEN_JSON=""
ENV CLAWUPLOAD_PIPELINE="shorts"

# Add alias and executable wrapper for easy CLI usage inside container
RUN echo 'alias studio="PYTHONPATH=/app/app python app/cli/main.py"' >> ~/.bashrc
RUN printf '#!/bin/bash\nPYTHONPATH=/app/app python /app/app/cli/main.py "$@"\n' > /usr/local/bin/studio && chmod +x /usr/local/bin/studio

CMD ["python", "app/main.py"]
