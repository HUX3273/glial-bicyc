#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/HUX3273/glial-bicyc"
RUNNER_NAME="${RUNNER_NAME:-$(hostname)-fsccl}"
RUNNER_DIR="${RUNNER_DIR:-$HOME/actions-runner}"
RUNNER_LABELS="${RUNNER_LABELS:-fsccl-gpu}"
: "${RUNNER_TOKEN:?Create a temporary token in GitHub Settings -> Actions -> Runners -> New self-hosted runner, then export RUNNER_TOKEN locally}"

[[ "$(uname -s)" == "Linux" ]] || { echo "Linux only" >&2; exit 1; }
[[ ! -e "$RUNNER_DIR/.runner" ]] || { echo "Runner already configured at $RUNNER_DIR; refusing overwrite" >&2; exit 1; }
command -v curl >/dev/null && command -v tar >/dev/null && command -v python3 >/dev/null || { echo "Install curl, tar, python3 first" >&2; exit 1; }
command -v sudo >/dev/null || { echo "sudo is required to install the service" >&2; exit 1; }

case "$(uname -m)" in
  x86_64|amd64) ARCH=x64 ;;
  aarch64|arm64) ARCH=arm64 ;;
  *) echo "Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
esac
VERSION="${RUNNER_VERSION:-$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"].lstrip("v"))')}"
mkdir -p "$RUNNER_DIR"
cd "$RUNNER_DIR"
ARCHIVE="actions-runner-linux-${ARCH}-${VERSION}.tar.gz"
URL="https://github.com/actions/runner/releases/download/v${VERSION}/${ARCHIVE}"
echo "Downloading official GitHub Actions runner ${VERSION} (${ARCH})..."
curl -fL "$URL" -o "$ARCHIVE"
tar xzf "$ARCHIVE"
rm -f "$ARCHIVE"
sudo ./bin/installdependencies.sh

./config.sh --url "$REPO_URL" --token "$RUNER_TOKEN" --name "$RUNNER_NAME" --labels "$RUNNER_LABELS" --work _work --unattended --replace
unset RUNNER_TOKEN
sudo ./svc.sh install "$(id -un)"
sudo ./svc.sh start

echo "Runner registered. Verify Online at ${REPO_URL}/settings/actions/runners"
