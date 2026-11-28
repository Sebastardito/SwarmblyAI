#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
#
# Prepare a beta relay host: data directories, a self-signed TLS certificate
# (created once, never overwritten), the SHA-256 pin an owner pastes into the
# App, and the operator state directory.  The script is idempotent.
#
#   sudo ./init.sh                  # data/ next to this file
#   sudo RELAY_DATA_DIR=/srv/relay RELAY_HOST=relay.example.org ./init.sh
#
# It needs OpenSSL.  Keep tls/key.pem off backups that leave the host; the
# certificate itself is public.
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA_DIR=${RELAY_DATA_DIR:-"$HERE/data"}
RELAY_HOST=${RELAY_HOST:-$(hostname -f 2>/dev/null || hostname)}
RELAY_PORT=${RELAY_PORT:-8765}
# The container image uses 10001; for a systemd install pass the service
# user's ids: RELAY_UID=$(id -u swarmbly-relay) RELAY_GID=$(id -g swarmbly-relay).
RELAY_UID=${RELAY_UID:-10001}
RELAY_GID=${RELAY_GID:-10001}
CIRCLES="$DATA_DIR/circles"
STATE="$DATA_DIR/state"
TLS="$DATA_DIR/tls"
CERT="$TLS/fullchain.pem"
KEY="$TLS/key.pem"

if ! command -v openssl >/dev/null 2>&1; then
    echo "error: openssl is required to create the relay certificate" >&2
    exit 1
fi

mkdir -p "$CIRCLES" "$STATE" "$TLS"
chmod 750 "$CIRCLES" "$STATE"
chmod 700 "$TLS"

if [ ! -s "$CERT" ] || [ ! -s "$KEY" ]; then
    echo "creating a self-signed relay certificate (valid 365 days)..."
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 \
        -keyout "$KEY" -out "$CERT" -days 365 -nodes \
        -subj "/CN=swarmbly-relay" >/dev/null 2>&1
    chmod 600 "$KEY"
    chmod 644 "$CERT"
else
    echo "keeping the existing relay certificate"
fi

PIN=$(openssl x509 -in "$CERT" -outform DER 2>/dev/null \
    | openssl dgst -sha256 -hex 2>/dev/null \
    | awk '{print $NF}')
if [ -z "$PIN" ]; then
    echo "error: could not compute the certificate SHA-256" >&2
    exit 1
fi

# The image runs as UID 10001.  A root operator can make the bind mounts
# writable for it; a non-root one can set RELAY_UID/RELAY_GID to their own ids.
if [ "$(id -u)" = "0" ]; then
    chown -R "$RELAY_UID:$RELAY_GID" "$CIRCLES" "$STATE" "$TLS"
    chmod 700 "$TLS"
    chmod 600 "$KEY"
fi

cat <<EOF

Swarmbly relay is ready.

  data directory : $DATA_DIR
  certificates   : $TLS (keep key.pem private)
  manifests      : $CIRCLES
  operator state : $STATE/operator-state.json

Address to paste into the App (owner):

  Host:         $RELAY_HOST
  Port:         $RELAY_PORT
  SHA-256 pin:  $PIN

One line:
  host=$RELAY_HOST port=$RELAY_PORT tls_cert_sha256=$PIN

JSON:
  {"host":"$RELAY_HOST","port":$RELAY_PORT,"tls_cert_sha256":"$PIN"}

Open only TCP $RELAY_PORT inbound; members connect outbound.

Issue the one-time code for the first circle:

  docker compose -f "$HERE/compose.yaml" run --rm relay \\
    python -m relay.admin --state /etc/swarmbly-relay/state/operator-state.json \\
    issue-code --label "Circle label" --ttl 72h --max-members 20

(or, without Docker, use the virtualenv that runs the relay and pass the same
--state path.)
EOF
