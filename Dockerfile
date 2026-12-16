FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg imagemagick pandoc clang golang openjdk-17-jre-headless \
    apktool apksigner curl xz-utils \
    && rm -rf /var/lib/apt/lists/*

RUN ZIG_URL="https://ziglang.org" \
    && curl -L "$ZIG_URL" | tar -xJ -C /usr/local \
    && ln -s /usr/local/zig-linux-x86_64-0.13.0/zig /usr/local/bin/zig

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p storage database

CMD ["python", "bot.py"]
