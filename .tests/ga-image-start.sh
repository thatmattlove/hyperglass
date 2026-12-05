#!/usr/bin/env bash
# Start the Docker image with the UI enabled and a one-device configuration.
# Fail unless GET /api/health reports the UI as built and GET / serves it.
#
# Usage: .tests/ga-image-start.sh <image>

set -euo pipefail

IMAGE=${1:?usage: $0 <image>}
CACHE_IMAGE=${HYPERGLASS_TEST_CACHE_IMAGE:-valkey/valkey:9-alpine}
PORT=${HYPERGLASS_TEST_PORT:-8001}
# The UI is built on first start, before the server listens.
STARTUP_TIMEOUT=${HYPERGLASS_STARTUP_TIMEOUT:-600}
NAME="hyperglass-image-start-$$"
URL="http://127.0.0.1:${PORT}"

cleanup() {
    docker rm -f "$NAME" "$NAME-redis" >/dev/null 2>&1 || true
    docker network rm "$NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
    echo "[ERROR] $1"
    docker logs "$NAME" 2>&1 | tail -n 200 || true
    exit 1
}

docker network create "$NAME" >/dev/null
docker run -d --name "$NAME-redis" --network "$NAME" --network-alias redis "$CACHE_IMAGE" >/dev/null

# The image defaults apply: HYPERGLASS_DISABLE_UI=false and
# HYPERGLASS_APP_PATH=/etc/hyperglass, which the runtime user owns.
docker create --name "$NAME" --network "$NAME" -p "127.0.0.1:${PORT}:8001" "$IMAGE" >/dev/null
docker cp .tests/devices.yaml "$NAME:/etc/hyperglass/devices.yaml"
docker cp .tests/directives.yaml "$NAME:/etc/hyperglass/directives.yaml"
docker start "$NAME" >/dev/null

echo "[INFO] Waiting for the UI build and ${URL}/api/health..."
START_TIME=$SECONDS
while true; do
    if [[ "$(docker inspect --format '{{.State.Running}}' "$NAME")" != "true" ]]; then
        fail "The container exited with status $(docker inspect --format '{{.State.ExitCode}}' "$NAME") before it was healthy."
    fi

    HEALTH=$(curl -s --max-time 10 "${URL}/api/health" || true)
    if jq -e '.status == "ok" and .checks.ui == "ok"' >/dev/null 2>&1 <<<"$HEALTH"; then
        break
    fi

    if ((SECONDS - START_TIME >= STARTUP_TIMEOUT)); then
        fail "The container was not healthy within ${STARTUP_TIMEOUT}s (last response: ${HEALTH:-none})."
    fi

    sleep 5
done
echo "[SUCCESS] ${HEALTH} after $((SECONDS - START_TIME))s."

# Not a pipe into `grep -q`: grep exits at the first match and curl then fails.
INDEX=$(curl -fsS --max-time 10 "${URL}/" || true)
if ! grep -q '<meta name="hyperglass-version"' <<<"$INDEX"; then
    fail "GET / did not serve the built UI."
fi
echo "[SUCCESS] GET / served the built UI."
