# SPDX-License-Identifier: AGPL-3.0-only
# Build from the repository root:
#   docker build -f relay/Dockerfile -t swarmbly-relay .
# Run with the manifests and operator state writable (owner pushes replace
# their file; one-time codes live in state/) and the TLS material read-only:
#   docker run --rm -p 8765:8765 \
#     -v "$PWD/circles:/etc/swarmbly-relay/circles" \
#     -v "$PWD/state:/etc/swarmbly-relay/state" \
#     -v "$PWD/tls:/etc/swarmbly-relay/tls:ro" \
#     swarmbly-relay
# The process runs as UID 10001; make circles/ and state/ writable by that uid
# (or use named volumes) so a pushed version and a used code survive a restart.
# The health/status endpoint binds 127.0.0.1:8766 inside the container.

FROM python:3.12-slim

LABEL org.opencontainers.image.title="Swarmbly relay"
LABEL org.opencontainers.image.licenses="AGPL-3.0-only"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system --gid 10001 swarmbly \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /nonexistent --shell /usr/sbin/nologin swarmbly

WORKDIR /app
COPY LICENSE /app/LICENSE
COPY relay /app/relay
RUN python -m pip install --no-cache-dir "cryptography>=41"

USER 10001:10001
EXPOSE 8765

ENTRYPOINT ["python", "-m", "relay.server"]
CMD ["--manifest", "/etc/swarmbly-relay/circles", \
     "--state", "/etc/swarmbly-relay/state/operator-state.json", \
     "--cert", "/etc/swarmbly-relay/tls/fullchain.pem", \
     "--key", "/etc/swarmbly-relay/tls/key.pem", \
     "--host", "0.0.0.0", "--port", "8765", \
     "--status-host", "127.0.0.1", "--status-port", "8766"]
