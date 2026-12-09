#!/usr/bin/env bash
# Starts Survey Hub with Docker and opens it in your browser. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n%s\n' "$*"; }
fail() { say "ERROR: $*"; [ -t 0 ] && read -r -p "Press Enter to close." _; exit 1; }

dry_run=${SURVEY_HUB_DRY_RUN:-}  # 1 = only prepare .env (used by tests)

[ "$dry_run" = "1" ] || command -v docker >/dev/null 2>&1 \
  || fail "Docker is not installed. Install Docker Desktop from https://www.docker.com/products/docker-desktop/ and run this again."
[ "$dry_run" = "1" ] || docker info >/dev/null 2>&1 \
  || fail "Docker is installed but not running. Open Docker Desktop, wait until it says it is running, then run this again."
[ "$dry_run" = "1" ] || docker compose version >/dev/null 2>&1 \
  || fail "Docker Compose is missing. Update Docker Desktop and run this again."

random() { (LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom || true) | head -c "$1"; }

if [ ! -f .env ]; then
  say "First run: creating .env with new random passwords."
  db_pass=$(random 24)
  secret=$(random 40)
  sed -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=${db_pass}/" \
      -e "s#^DATABASE_URL=\(postgresql+psycopg://[^:]*:\)[^@]*@#DATABASE_URL=\1${db_pass}@#" \
      -e "s/^SECRET_KEY=.*/SECRET_KEY=${secret}/" \
      .env.example > .env
  chmod 600 .env
  say "Add your Anthropic API key to .env (ANTHROPIC_API_KEY=...) if you want translations."
fi

[ "$dry_run" = "1" ] && { say "Dry run: stopping before Docker."; exit 0; }

say "Building and starting Survey Hub. The first time takes several minutes."
docker compose up -d --build || fail "Docker could not start the app. See the messages above."

url="http://localhost:3000"
say "Waiting for $url ..."
for _ in $(seq 1 90); do
  if curl -fsS -o /dev/null "$url" 2>/dev/null; then
    say "Survey Hub is running at $url"
    if command -v open >/dev/null 2>&1; then open "$url"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$url" >/dev/null 2>&1 || true
    fi
    say "To stop it, run the Stop script. Your data stays until you delete it in Settings."
    exit 0
  fi
  sleep 2
done
fail "The app did not answer within 3 minutes. Check 'docker compose logs' for details."
