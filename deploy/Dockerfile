# Built from the repository root. Targets: engine, agent (the same program image) and sim (the simulated ranch).
# Both base images are multi-arch, so the same file is meant to build on a server (amd64) and a Pi (arm64).
FROM python:3.14-slim AS python
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /src
COPY pyproject.toml ./
COPY tools/opcodec tools/opcodec
COPY sim/opsim sim/opsim
COPY server/engine server/engine
COPY base/agent base/agent
RUN pip install . && useradd --system --uid 10001 --home-dir /data op && install -d -o op -g op /data
WORKDIR /data

FROM python AS engine
COPY app/web /srv/app
ENV OP_APP_DIR=/srv/app OP_HOST=0.0.0.0 OP_PORT=8000
USER op
CMD ["op-engine"]
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"

FROM python AS agent
ENV OP_AGENT_DB=/data/agent.db
USER op
CMD ["op-base-agent"]

FROM python:3.14-slim AS firmware
RUN apt-get update && apt-get install -y --no-install-recommends g++ cmake ninja-build && rm -rf /var/lib/apt/lists/*
COPY firmware /firmware
RUN cmake -S /firmware -B /build -G Ninja && ninja -C /build op_tests opsim && /build/op_tests

FROM python AS sim
COPY --from=firmware /build/sim/libopsim.so /usr/local/lib/libopsim.so
USER op
CMD ["opsim", "--help"]
