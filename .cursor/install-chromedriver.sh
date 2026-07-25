#!/usr/bin/env bash
# Idempotent ChromeDriver installer matching the installed Google Chrome version.
set -euo pipefail

if ! command -v google-chrome >/dev/null 2>&1; then
  echo "google-chrome not found; skipping chromedriver install"
  exit 0
fi

CHROME_VERSION="$(google-chrome --version | awk '{print $3}')"
NEED_INSTALL=0

if ! command -v chromedriver >/dev/null 2>&1; then
  NEED_INSTALL=1
else
  DRIVER_VERSION="$(chromedriver --version | awk '{print $2}')"
  if [[ "$DRIVER_VERSION" != "$CHROME_VERSION" ]]; then
    NEED_INSTALL=1
  fi
fi

if [[ "$NEED_INSTALL" -eq 0 ]]; then
  echo "chromedriver already matches Chrome ${CHROME_VERSION}"
  exit 0
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

URL="https://storage.googleapis.com/chrome-for-testing-public/${CHROME_VERSION}/linux64/chromedriver-linux64.zip"
echo "Installing chromedriver ${CHROME_VERSION} from ${URL}"
curl -fsSL -o "${TMP_DIR}/chromedriver.zip" "$URL"
unzip -q "${TMP_DIR}/chromedriver.zip" -d "$TMP_DIR"

if command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
  sudo mv "${TMP_DIR}/chromedriver-linux64/chromedriver" /usr/local/bin/chromedriver
  sudo chmod +x /usr/local/bin/chromedriver
else
  mkdir -p "${HOME}/.local/bin"
  mv "${TMP_DIR}/chromedriver-linux64/chromedriver" "${HOME}/.local/bin/chromedriver"
  chmod +x "${HOME}/.local/bin/chromedriver"
  export PATH="${HOME}/.local/bin:${PATH}"
fi

chromedriver --version
