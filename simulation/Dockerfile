FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir \
    mujoco==3.2.7 \
    numpy==2.1.3 \
    fastapi==0.115.6 \
    uvicorn[standard]==0.32.1

WORKDIR /app
COPY . /app

EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
