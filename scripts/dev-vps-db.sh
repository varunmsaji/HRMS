#!/usr/bin/env bash
# Run the API and web app on this machine against a TEST server's database. Never production:
# the script stops if the server's API uses the live database (hrms_prod).
#
# Usage (VPS_HOST is required; there is no default, so nobody reaches a server by accident):
#   VPS_HOST=<test-server> ./scripts/dev-vps-db.sh   # API + web
#   ./scripts/dev-vps-db.sh --api-only  # API only
#   ./scripts/dev-vps-db.sh --worker    # also a local Celery worker + beat. It works on the VPS
#                                       # database, so it sends real emails and runs scheduled jobs
#                                       # alongside the VPS's own worker.
#   VPS_HOST=<test-server> npm run dev:vps           # same as the first
#
# What it does:
#   1. Opens an SSH tunnel to the VPS: its HRMS Postgres container and its MinIO.
#   2. Reads the settings the API needs (database URLs, JWT secrets, PII key, storage and email
#      credentials) from the running VPS API container. They live only in this script's process
#      environment: nothing is written to disk or printed.
#   3. Starts the local API in `staging` mode and the local web app. Redis is the local Docker one.
#
# Why `staging` and not `development`: in development the API encrypts PII with a local dev key.
# It could not read the VPS data, and anything it saved would be unreadable to the VPS app.
# Staging uses the VPS's own PII key, so both sides read and write the same data.
#
# Every save in the local app changes the VPS database, and emails go out through the VPS's
# real email provider. It never runs migrations against the VPS: if your branch has migrations
# the VPS does not, it warns and stops.
#
# Settings below can be overridden from the environment, e.g. LOCAL_API_PORT=8010 ./scripts/...

set -euo pipefail

# HRMS_ROOT runs another checkout, e.g. a worktree at the commit the VPS runs.
ROOT="${HRMS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
API_DIR="$ROOT/apps/api"
WEB_DIR="$ROOT/apps/web"
DEV_LOG_DIR="$ROOT/.dev-logs"

VPS_HOST="${VPS_HOST:-}"
VPS_USER="${VPS_USER:-root}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/hostinger_hrms}"
VPS_PG_CONTAINER="${VPS_PG_CONTAINER:-hrms-prod-postgres-1}"
VPS_API_CONTAINER="${VPS_API_CONTAINER:-hrms-prod-api-1}"
# MinIO is published on the VPS's loopback only (docker-compose.vps.yml). On a VPS that does not
# publish it, set VPS_MINIO_HOST to the MinIO container's address and VPS_MINIO_PORT=9000.
VPS_MINIO_HOST="${VPS_MINIO_HOST:-127.0.0.1}"
VPS_MINIO_PORT="${VPS_MINIO_PORT:-9100}"

LOCAL_PG_PORT="${LOCAL_PG_PORT:-15432}"
LOCAL_MINIO_PORT="${LOCAL_MINIO_PORT:-19100}"
LOCAL_API_PORT="${LOCAL_API_PORT:-8000}"
LOCAL_WEB_PORT="${LOCAL_WEB_PORT:-3000}"
LOCAL_REDIS_URL="${LOCAL_REDIS_URL:-redis://localhost:6380/0}"

API_ONLY=false
WITH_WORKER=false
for arg in "$@"; do
  case "$arg" in
    --api-only) API_ONLY=true ;;
    --worker) WITH_WORKER=true ;;
    -h|--help) sed -n '2,28p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$arg" >&2; exit 2 ;;
  esac
done

# Settings copied from the VPS API container. Anything else comes from apps/api/.env or the
# overrides further down.
IMPORT_KEYS=(
  DATABASE_URL MIGRATIONS_DATABASE_URL
  JWT_ACCESS_SECRET JWT_REFRESH_SECRET JWT_ACCESS_TTL_MINUTES JWT_REFRESH_TTL_DAYS
  PII_MASTER_KEY
  AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_REGION S3_BUCKET_DOCUMENTS
  WEB_APP_BASE_URL APP_TIMEZONE_DEFAULT
  EMAIL_PROVIDER MAILTRAP_API_TOKEN HOSTINGER_MAIL_API_TOKEN HOSTINGER_MAIL_MAILBOX_ID
  SMTP_HOST SMTP_PORT SMTP_USERNAME SMTP_PASSWORD SMTP_FROM_EMAIL SMTP_FROM_NAME
  SMTP_USE_TLS SMTP_USE_SSL
)

PIDS=()
TUNNEL_PID=""

log() { printf '\n[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
require_cmd() { command -v "$1" >/dev/null 2>&1 || die "Missing required command: $1"; }

SSH_OPTS=(-i "$SSH_KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=30)
vps() { ssh "${SSH_OPTS[@]}" "$VPS_USER@$VPS_HOST" "$@"; }

cleanup() {
  log "Stopping local API/web and closing the tunnel..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  if [[ -n "$TUNNEL_PID" ]]; then
    kill "$TUNNEL_PID" 2>/dev/null || true
  fi
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

port_free() { ! (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

# Replaces the host:port of a postgres URL, keeping user, password, database and query.
retarget_db_url() {
  local url="$1" host_port="$2"
  local creds="${url%@*}"      # scheme://user:password
  local rest="${url##*@}"      # host:port/db?query
  printf '%s@%s/%s' "$creds" "$host_port" "${rest#*/}"
}

check_ports() {
  local p
  for p in "$LOCAL_PG_PORT" "$LOCAL_MINIO_PORT" "$LOCAL_API_PORT"; do
    port_free "$p" || die "Port $p is already in use on this machine. Stop what is using it (maybe npm run dev) or override the port."
  done
  if [[ "$API_ONLY" == false ]]; then
    port_free "$LOCAL_WEB_PORT" || die "Port $LOCAL_WEB_PORT is already in use on this machine."
  fi
}

# Runs before the tunnel opens and before any secret is read. Only the database name comes back.
# An unreadable name stops the script too.
refuse_production() {
  log "Checking that $VPS_HOST is not production..."
  local db
  db="$(vps "docker exec $VPS_API_CONTAINER sh -c 'u=\${DATABASE_URL##*/}; echo \"\${u%%\\?*}\"'")" \
    || die "Could not reach $VPS_HOST over SSH, or $VPS_API_CONTAINER is not running."
  [[ -n "$db" ]] || die "Could not tell which database $VPS_API_CONTAINER uses, so not continuing."
  [[ "$db" != "hrms_prod" ]] \
    || die "$VPS_HOST runs the live database (hrms_prod). Local development must not use it."
}

start_tunnel() {
  log "Finding the HRMS Postgres container on $VPS_HOST..."
  local pg_ip
  pg_ip="$(vps "docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' $VPS_PG_CONTAINER" | awk '{print $1}')" \
    || die "Could not reach the VPS over SSH, or $VPS_PG_CONTAINER is not running."
  [[ -n "$pg_ip" ]] || die "$VPS_PG_CONTAINER has no network address."

  log "Opening SSH tunnel: localhost:$LOCAL_PG_PORT -> Postgres, localhost:$LOCAL_MINIO_PORT -> MinIO"
  # Reconnects when the connection drops (a network blip otherwise leaves the API with no database).
  # Stopping this loop also stops its ssh.
  (
    child=""
    trap 'kill "$child" 2>/dev/null; exit 0' TERM INT
    while true; do
      ssh "${SSH_OPTS[@]}" -N -o ExitOnForwardFailure=yes -o ServerAliveCountMax=3 \
        -L "127.0.0.1:$LOCAL_PG_PORT:$pg_ip:5432" \
        -L "127.0.0.1:$LOCAL_MINIO_PORT:$VPS_MINIO_HOST:$VPS_MINIO_PORT" \
        "$VPS_USER@$VPS_HOST" &
      child=$!
      wait "$child" || true
      printf '\n[%s] SSH tunnel dropped; reconnecting in 2s...\n' "$(date +%H:%M:%S)" >&2
      sleep 2
    done
  ) &
  TUNNEL_PID=$!

  local i
  for i in $(seq 1 20); do
    port_free "$LOCAL_PG_PORT" || return 0
    kill -0 "$TUNNEL_PID" 2>/dev/null || die "The SSH tunnel exited."
    sleep 0.5
  done
  die "The SSH tunnel did not open within 10s."
}

load_vps_settings() {
  log "Reading API settings from $VPS_API_CONTAINER (not printed)..."
  local env_dump line key wanted
  env_dump="$(vps "docker exec $VPS_API_CONTAINER printenv")" \
    || die "Could not read settings from $VPS_API_CONTAINER."

  while IFS= read -r line; do
    key="${line%%=*}"
    for wanted in "${IMPORT_KEYS[@]}"; do
      if [[ "$key" == "$wanted" ]]; then
        export "$key=${line#*=}"
        break
      fi
    done
  done <<<"$env_dump"
  unset env_dump

  [[ -n "${DATABASE_URL:-}" ]] || die "The VPS API container has no DATABASE_URL."
  [[ -n "${PII_MASTER_KEY:-}" ]] || die "The VPS API container has no PII_MASTER_KEY."

  DATABASE_URL="$(retarget_db_url "$DATABASE_URL" "127.0.0.1:$LOCAL_PG_PORT")"
  if [[ -n "${MIGRATIONS_DATABASE_URL:-}" ]]; then
    MIGRATIONS_DATABASE_URL="$(retarget_db_url "$MIGRATIONS_DATABASE_URL" "127.0.0.1:$LOCAL_PG_PORT")"
  fi

  # Local overrides on top of the VPS settings.
  export ENVIRONMENT=staging
  export REDIS_URL="$LOCAL_REDIS_URL"
  export S3_ENDPOINT_URL="http://127.0.0.1:$LOCAL_MINIO_PORT"
  export S3_PUBLIC_ENDPOINT_URL="http://localhost:$LOCAL_MINIO_PORT"
  export CORS_ALLOWED_ORIGINS="http://localhost:$LOCAL_WEB_PORT"
  export TRUSTED_PROXY_HOSTS=""
  export LOG_DIR=logs
  export LOG_FILES_REQUIRED=false
  export FACE_VERIFICATION_PROVIDER=disabled
  export FACE_VERIFICATION_SHADOW_PROVIDER=disabled
  export FACE_PROVIDER_COMPARISON_ENABLED=false
  export FACE_LIVENESS_ENGINE=disabled
  export ATTENDANCE_DIGESTS_ENABLED=false
  export PORT="$LOCAL_API_PORT"
}

check_migrations() {
  if [[ -z "${MIGRATIONS_DATABASE_URL:-}" ]]; then
    log "Skipping the migration check: the VPS API has no MIGRATIONS_DATABASE_URL."
    return 0
  fi
  log "Comparing this branch's migrations with the VPS database..."
  cd "$API_DIR"
  local vps_rev local_heads
  # `|| true`: under pipefail a failing alembic would otherwise end the script with no message.
  vps_rev="$(uv run --quiet alembic current 2>/dev/null | grep -v '^INFO' | awk 'NF {print $1}' | sort | tr '\n' ' ' || true)"
  local_heads="$(uv run --quiet alembic heads 2>/dev/null | grep -v '^INFO' | awk 'NF {print $1}' | sort | tr '\n' ' ' || true)"
  if [[ -z "$vps_rev" ]]; then
    die "Could not read the VPS database's migration version. Run 'cd apps/api && uv run alembic heads' to check that alembic works here."
  fi
  if [[ "$vps_rev" != "$local_heads" ]]; then
    cat >&2 <<EOF

The VPS database is at migration:   $vps_rev
This branch's latest migration is:  $local_heads

They differ, so this branch's code may not match the VPS schema. This script never migrates the
VPS. Deploy the migration to the VPS, or check out the code the VPS runs, then try again.
Set SKIP_MIGRATION_CHECK=1 to start anyway.
EOF
    [[ "${SKIP_MIGRATION_CHECK:-}" == "1" ]] || exit 1
  fi
}

start_redis() {
  if port_free 6380; then
    log "Starting local Redis (docker compose)..."
    docker compose -f "$ROOT/docker-compose.yml" up -d redis
  fi
}

start_api() {
  log "Starting API on http://localhost:$LOCAL_API_PORT ..."
  mkdir -p "$DEV_LOG_DIR"
  cd "$API_DIR"
  uv sync --all-groups --quiet
  uv run uvicorn entrypoints.api:app --reload --host 127.0.0.1 --port "$LOCAL_API_PORT" \
    >"$DEV_LOG_DIR/api-vps.log" 2>&1 &
  PIDS+=("$!")
}

start_worker() {
  log "Starting Celery worker + beat (log: $DEV_LOG_DIR/worker-vps.log)..."
  cd "$API_DIR"
  uv run python -m celery -A entrypoints.worker worker -B --loglevel=info \
    --schedule="$DEV_LOG_DIR/celerybeat-schedule-vps" >"$DEV_LOG_DIR/worker-vps.log" 2>&1 &
  PIDS+=("$!")
}

start_web() {
  log "Starting web on http://localhost:$LOCAL_WEB_PORT ..."
  cd "$WEB_DIR"
  [[ -f .env.local ]] || cp .env.local.example .env.local
  [[ -d node_modules ]] || npm install
  # The web app must never see the API's secrets.
  env -i HOME="$HOME" PATH="$PATH" TERM="${TERM:-xterm}" \
    NEXT_PUBLIC_API_URL="http://localhost:$LOCAL_API_PORT" \
    npx next dev --port "$LOCAL_WEB_PORT" --webpack >"$DEV_LOG_DIR/web-vps.log" 2>&1 &
  PIDS+=("$!")
}

wait_for_url() {
  local url="$1" name="$2" i
  for i in $(seq 1 60); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      log "$name is up at $url"
      return 0
    fi
    sleep 1
  done
  log "Warning: $name is not answering at $url yet; see $DEV_LOG_DIR"
}

main() {
  require_cmd ssh
  require_cmd uv
  require_cmd curl
  require_cmd docker
  [[ "$API_ONLY" == true ]] || { require_cmd node; require_cmd npm; }
  [[ -n "$VPS_HOST" ]] || die "Set VPS_HOST to the test server, e.g. VPS_HOST=<address> npm run dev:vps"
  [[ -f "$SSH_KEY" ]] || die "SSH key not found: $SSH_KEY"

  check_ports
  refuse_production
  start_tunnel
  load_vps_settings
  check_migrations
  start_redis
  start_api
  [[ "$WITH_WORKER" == true ]] && start_worker
  [[ "$API_ONLY" == true ]] || start_web

  wait_for_url "http://localhost:$LOCAL_API_PORT/health" "API"
  [[ "$API_ONLY" == true ]] || wait_for_url "http://localhost:$LOCAL_WEB_PORT" "Web"

  cat <<EOF

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Local app running against the VPS database ($VPS_HOST)

  Frontend   http://localhost:$LOCAL_WEB_PORT
  API        http://localhost:$LOCAL_API_PORT   (no /docs page in staging mode)
  Logs       $DEV_LOG_DIR/api-vps.log
             $DEV_LOG_DIR/web-vps.log

  Saves change the VPS database. Emails are really sent.
  Press Ctrl+C to stop everything and close the tunnel.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

EOF
  wait "${PIDS[@]}"
}

main
