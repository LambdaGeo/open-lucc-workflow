# The Python chain of the Open LUCC workflow with every piece of software fixed: the base images by digest and
# the packages by version and SHA-256 (container/requirements.txt). GDAL, GEOS, PROJ and libtiff come inside the
# wheels of rasterio, pyogrio, shapely and pyproj, so the same hashes fix them too. Nothing is installed with apt.
#
#   make docker-build          build the image
#   make docker-small          the synthetic case, no network
#   make docker-reproduce-10k  the 10.56 km run, compared with the reported run
#
# The TerraME/LuccME references have an image of their own (terrame-docker), which this one does not need.
ARG BASE_IMAGE=python:3.12.3-slim-bookworm@sha256:afc139a0a640942491ec481ad8dda10f2c5b753f5c969393b12480155fe15a63

# only `make` is taken from the full image of the same release
FROM python:3.12.3-bookworm@sha256:25dee7f137aa44c4962d21346385737eb81954b6f06f519fcc348b67f6483d3c AS tools

FROM ${BASE_IMAGE}
COPY --from=tools /usr/bin/make /usr/bin/make

WORKDIR /work
COPY container/requirements.txt container/requirements.txt
RUN pip install --no-cache-dir --no-compile --no-deps --only-binary=:all: --require-hashes -r container/requirements.txt \
    && pip check

COPY . .
# any user can write the outputs; `make docker-*` mounts these folders from container-output/
RUN mkdir -p data build runs results /cache && chmod 777 data build runs results /cache

ENV PY=python3 \
    DISSCUBE=disscube \
    HOME=/tmp \
    XDG_CACHE_HOME=/cache \
    MPLCONFIGDIR=/tmp/matplotlib \
    PYTHONDONTWRITEBYTECODE=1

ENTRYPOINT ["make"]
CMD ["small"]
