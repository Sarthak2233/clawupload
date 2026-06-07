FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    ffmpeg \
    imagemagick \
    fonts-dejavu \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN sed -i 's/<policy domain="coder" rights="none" pattern="PDF" \\/>/<policy domain="coder" rights="read|write" pattern="PDF" \\/>/g' /etc/ImageMagick-6/policy.xml || true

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
    /app/assets/music \
    /app/logs

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
ENV OPENROUTER_API_KEY=""
ENV YOUTUBE_ACCESS_TOKEN=""
ENV YOUTUBE_ACCESS_TOKEN_JSON=""
ENV CLAWUPLOAD_PIPELINE="shorts"

# Add alias for easy CLI usage inside container
RUN echo 'alias studio="PYTHONPATH=/app python app/cli/main.py"' >> ~/.bashrc

CMD ["python", "app/main.py"]
