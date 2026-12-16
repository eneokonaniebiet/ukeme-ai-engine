FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg imagemagick pandoc \
    build-essential cmake ninja-build pkg-config clang mingw-w64 \
    golang default-jre-headless apktool apksigner zipalign \
    nodejs npm sqlite3 zip unzip p7zip-full binutils file curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt ziglang pyinstaller

COPY . .
RUN mkdir -p storage database

CMD ["python", "bot.py"]
