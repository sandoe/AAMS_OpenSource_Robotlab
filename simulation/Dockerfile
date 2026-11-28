FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    liboctomap-dev \
    libfcl-dev \
    && rm -rf /var/lib/apt/lists/* || true

RUN pip install --no-cache-dir \
    mujoco==3.2.7 \
    numpy==2.1.3 \
    scipy==1.14.1 \
    trimesh==4.5.3 \
    python-fcl==0.7.0.8 \
    fastapi==0.115.6 \
    uvicorn[standard]==0.32.1

WORKDIR /app
COPY . /app

EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
