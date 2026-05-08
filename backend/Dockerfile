FROM python:3.12-slim AS gcta-builder

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential \
       ca-certificates \
       cmake \
       git \
       libboost-dev \
       libeigen3-dev \
       libgsl-dev \
       liblapack-dev \
       liblapacke-dev \
       libopenblas-dev \
       libspectra-dev \
       libsqlite3-dev \
       libzstd-dev \
       ninja-build \
       pkg-config \
       zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp/gcta-src

RUN git clone https://github.com/JianYang-Lab/GCTA.git . \
    && git checkout 9095ce10aac7608b33b5677e76e30a05e23d6d12 \
    && git submodule update --init --recursive

COPY backend/docker/gcta-openblas.patch /tmp/gcta-openblas.patch

RUN git apply /tmp/gcta-openblas.patch \
    && cmake -DCMAKE_BUILD_TYPE=Release -G Ninja -B build -S . \
    && cmake --build build -j2

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    LANG=en_US.UTF-8 \
    LC_ALL=en_US.UTF-8

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       bash \
       bwa \
       ca-certificates \
       curl \
       fontconfig \
       libfreetype6 \
       libgomp1 \
       libgsl-dev \
       liblapacke-dev \
       libharfbuzz0b \
       locales \
       libopenblas-dev \
       libsqlite3-dev \
       libzstd-dev \
       openjdk-21-jre-headless \
       perl \
       procps \
       samtools \
       unzip \
       zip \
    && sed -i '/en_US.UTF-8/s/^# //' /etc/locale.gen \
    && locale-gen \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend

COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /tmp/requirements.txt

COPY backend /app/backend
COPY scripts /app/scripts
COPY --from=gcta-builder /tmp/gcta-src/build/gcta64 /usr/local/bin/gcta64

RUN chmod +x /app/backend/entrypoint.sh \
    && chmod +x /usr/local/bin/gcta64 \
    && mkdir -p /data/media /data/static /data/tmp /opt/bio-tools

ENTRYPOINT ["/app/backend/entrypoint.sh"]
