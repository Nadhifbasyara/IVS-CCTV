FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /work
# Susunan jaringan OSNet dari penulisnya, dikunci ke satu commit.
ADD --checksum=sha256:c7c1c29187d6330f859c91da229271531920464c7011aec13842a086b2263cae \
    https://raw.githubusercontent.com/KaiyangZhou/deep-person-reid/c2d9b0e8251a7eb1f8417e703a1a1d90f7fca319/torchreid/models/osnet.py osnet.py
COPY export.py .
CMD ["python", "export.py"]
