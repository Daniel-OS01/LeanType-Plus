#!/usr/bin/env bash
# One-time setup of fork-release.yml: signing key, deploy key, and the issues used for notifications.
# Run on your own computer (Linux, macOS, or Git Bash on Windows) with gh logged in as an admin of the fork.
# Safe to run again: existing keys are reused, never replaced. No secret is printed.
set -euo pipefail

REPO=${1:-Daniel-OS01/LeanType-Plus}
DIR=${2:-$HOME/.secrets/leantype-fork}
KEY_TITLE="fork-release workflow"

umask 077
mkdir -p "$DIR"
cd "$DIR" # relative paths below: Git Bash does not translate paths for every program

test "$(gh api "repos/$REPO" --jq .permissions.admin)" = true || { echo "gh is not logged in as an admin of $REPO"; exit 1; }

if [ ! -f fork.p12 ]; then
  SECRETS=$(gh secret list -R "$REPO") # on its own line, so that a failed request stops the script
  if grep -qw FORK_KEYSTORE <<< "$SECRETS"; then
    echo "$REPO already has a signing key, but $DIR/fork.p12 is missing. Restore that file: a new key would make"
    echo "Android refuse every update. To start over with a new key anyway, delete the secret FORK_KEYSTORE first."
    exit 1
  fi
  openssl rand -hex 24 | tr -d '\r\n' > password.txt
  MSYS_NO_PATHCONV=1 openssl req -x509 -newkey rsa:4096 -sha256 -days 36500 -nodes \
    -subj "/CN=LeanType Dean" -keyout key.tmp -out cert.pem 2> /dev/null
  openssl pkcs12 -export -name leantype-dean -inkey key.tmp -in cert.pem -out fork.tmp -passout file:password.txt
  rm key.tmp
  mv fork.tmp fork.p12
fi
openssl pkcs12 -in fork.p12 -passin file:password.txt -noout # stops here when the password does not fit the key

[ -f deploy_key ] || ssh-keygen -q -t ed25519 -N "" -C "$KEY_TITLE" -f deploy_key
REGISTERED=$(gh repo deploy-key list -R "$REPO" --json key --jq '.[].key')
if ! grep -qF "$(cut -d ' ' -f 2 deploy_key.pub)" <<< "$REGISTERED"; then
  gh repo deploy-key add deploy_key.pub -R "$REPO" --allow-write --title "$KEY_TITLE"
fi

gh repo edit "$REPO" --enable-issues
# upstream's own release workflow: without upstream's key it only makes unsigned APKs, which Android refuses to install
gh workflow disable build-release-apk.yml -R "$REPO" || true
gh secret set FORK_KEYSTORE_PASSWORD -R "$REPO" < password.txt
gh secret set FORK_DEPLOY_KEY -R "$REPO" < deploy_key
openssl base64 -A -in fork.p12 | gh secret set FORK_KEYSTORE -R "$REPO"

echo
gh secret list -R "$REPO"
echo "Certificate: $(openssl x509 -in cert.pem -noout -fingerprint -sha256)"
echo "Keep a backup of $DIR. Without fork.p12 and password.txt no update can be installed over the app."
