# AAMS Open-Source Robotlab — WireViz Docker Image
# Generates color-coded industrial wiring harness diagrams (SVG/PNG/PDF/BOM) from YAML
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    graphviz \
    fonts-dejavu-core \
    librsvg2-bin \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir wireviz==0.4.1

WORKDIR /work
ENTRYPOINT ["wireviz"]
