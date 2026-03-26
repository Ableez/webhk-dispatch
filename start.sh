#!/usr/bin/env bash
set -euo pipefail

RED='\033[0;31m'
GRN='\033[0;32m'
YLW='\033[0;33m'
RST='\033[0m'

log()  { echo -e "${GRN}[webhk]${RST} $*"; }
warn() { echo -e "${YLW}[webhk]${RST} $*"; }
die()  { echo -e "${RED}[webhk]${RST} $*" >&2; exit 1; }

# --- preflight ---
command -v docker >/dev/null 2>&1 || die "docker not found, install it first"
docker compose version >/dev/null 2>&1 || die "docker compose plugin not found"

# --- build + run ---
log "building images..."
docker compose build --quiet

log "starting postgres + redis + api + worker..."
docker compose up -d

# --- wait for api to be ready ---
log "waiting for api on :8000..."
tries=0
until curl -sf http://localhost:8000/docs >/dev/null 2>&1; do
    tries=$((tries + 1))
    if [ "$tries" -ge 30 ]; then
        warn "api didnt come up in 30s, showing logs:"
        docker compose logs --tail=40
        die "gave up waiting"
    fi
    sleep 1
done

log "ready! api running at http://localhost:8000"
log ""
log "quick test:"
log "  curl -X POST http://localhost:8000/destinations -H 'Content-Type: application/json' -d '{\"url\": \"https://httpbin.org/post\"}'"
log ""
log "useful cmds:"
log "  docker compose logs -f        # tail all logs"
log "  docker compose logs -f api    # just the api"
log "  docker compose logs -f worker # just the worker"
log "  docker compose down           # stop everything"
log "  docker compose down -v        # stop + wipe db volume"
