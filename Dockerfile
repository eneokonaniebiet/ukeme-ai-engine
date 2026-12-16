FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg imagemagick pandoc clang golang default-jre-headless \
    apktool apksigner \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt ziglang

COPY . .
RUN mkdir -p storage database

CMD ["python", "bot.py"]
