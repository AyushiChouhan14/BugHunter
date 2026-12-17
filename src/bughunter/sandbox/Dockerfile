# Sandbox image for a target repo's pytest.
# Build from the Bug Hunter repo:
#   docker build -t bughunter-sandbox -f src/bughunter/sandbox/Dockerfile src/bughunter/sandbox
# The container is started with --network none, so this image must already
# contain pytest and the repo's third-party dependencies.

FROM python:3.11-slim

RUN pip install --no-cache-dir pytest

WORKDIR /repo

CMD ["python", "-m", "pytest", "-q"]
