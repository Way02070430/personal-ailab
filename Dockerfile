ARG PYTHON_IMAGE=public.ecr.aws/docker/library/python@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b
FROM ${PYTHON_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1
WORKDIR /app
COPY backend/requirements-runtime.lock.txt /app/backend/requirements-runtime.lock.txt
RUN --network=none --mount=type=bind,source=.cache/ecs-transfer/wheelhouse,target=/wheelhouse,ro \
    pip install --no-index --find-links=/wheelhouse --no-cache-dir -r /app/backend/requirements-runtime.lock.txt && pip check
COPY backend/*.py /app/backend/
COPY configs/qwen3.5-9b.json /app/configs/qwen3.5-9b.json
COPY frontend/dist/ /app/frontend/dist/
COPY scripts/manage-accounts.py scripts/configure-cloud-key.py /app/scripts/
USER 10001:10001
ENV PERSONAL_QWEN_DATA_DIR=/data
CMD ["python", "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "18011", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"]
