# Development/test fixture only. Build with the CI-generated runtime-requirements.txt.
FROM python:3.15-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp TMPDIR=/tmp
WORKDIR /app
COPY runtime-requirements.txt /app/runtime-requirements.txt
COPY pyproject.toml README.md LICENSE /app/
COPY src /app/src
COPY examples /app/examples
COPY scripts/container_smoke.py /app/scripts/container_smoke.py
RUN python -m pip install --no-cache-dir --no-deps -r runtime-requirements.txt \
    && python -m pip install --no-cache-dir --no-deps . \
    && python -m pip check
USER 65532:65532
CMD ["python", "/app/scripts/container_smoke.py"]
