FROM ubuntu:24.04

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-venv python3-gi python3-numpy python3-websockets python3-psycopg python3-yaml python3-pytest \
      gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 \
      gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav \
    && rm -rf /var/lib/apt/lists/*

# Paket pip dipisah dari paket apt, tetapi tetap bisa memakai gi dan psycopg dari apt.
COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv --system-site-packages /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY . .
CMD ["python3", "-m", "ivs_engine.run_laptop"]
