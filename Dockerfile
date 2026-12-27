# docker run -v photo2character:/data -v "$PWD":/work ghcr.io/cigdem-gokdas/photo2character build me.jpg
FROM ubuntu:22.04
LABEL org.opencontainers.image.source="https://github.com/cigdem-gokdas/photo2character" \
      org.opencontainers.image.description="One photo to a small animated 3D cartoon character for a web page" \
      org.opencontainers.image.licenses="Apache-2.0"
ARG BLENDER=4.5.18
# the libraries are for Blender without a window and for MediaPipe (libegl1, libgles2, libglib2.0-0)
RUN apt-get update -q && apt-get install -qy --no-install-recommends ca-certificates curl xz-utils \
      libegl1 libgles2 libglib2.0-0 libgl1 libice6 libsm6 libxfixes3 libxi6 libxkbcommon0 libxrender1 libxxf86vm1 \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir /opt/blender && curl -fsSL "https://download.blender.org/release/Blender${BLENDER%.*}/blender-$BLENDER-linux-x64.tar.xz" \
       | tar -xJ -C /opt/blender --strip-components=1 \
    && ln -s /opt/blender/blender /usr/local/bin/blender
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
WORKDIR /app
COPY . .
ENV UV_PYTHON_INSTALL_DIR=/opt/python
RUN uv sync --frozen --no-dev --no-cache
# the downloaded models stay in the volume; photos and results are in the folder mounted at /work
ENV PATH=/app/.venv/bin:$PATH PHOTO2CHARACTER_HOME=/data
VOLUME /data
WORKDIR /work
ENTRYPOINT ["photo2character"]
CMD ["--help"]
