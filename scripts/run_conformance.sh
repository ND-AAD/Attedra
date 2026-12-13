#!/usr/bin/env bash
# Runs the conformance suite against a disposable PostgreSQL container.
set -euo pipefail
cd "$(dirname "$0")/.."
IMAGE="postgres@sha256:74935e72241653ca55e0414067e6d8763aceb8a810eb51b452253ec3dcfc4336"  # postgres:18 (18.6)
NAME="attedra-conformance-$$"
PORT="${ATTEDRA_PG_PORT:-55432}"
docker run --rm -d --name "$NAME" -e POSTGRES_PASSWORD=attedra -e POSTGRES_DB=attedra -p "127.0.0.1:$PORT:5432" "$IMAGE" >/dev/null
trap 'docker stop "$NAME" >/dev/null 2>&1 || true' EXIT
ready=0
for _ in $(seq 1 60); do
  if docker exec "$NAME" pg_isready -h 127.0.0.1 -U postgres -d attedra >/dev/null 2>&1; then ready=1; break; fi
  sleep 1
done
if [[ ${ready:-0} != 1 ]]; then echo "PostgreSQL did not become ready" >&2; exit 1; fi
export ATTEDRA_DSN="postgresql://postgres:attedra@127.0.0.1:${PORT}/attedra"
export ATTEDRA_IMAGE="$IMAGE"
export PYTHONPATH="$PWD/reference${PYTHONPATH:+:$PYTHONPATH}"
if [[ "${1:-}" == "--review" ]]; then
  shift
  uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python -B conformance/review/run_review.py "$@"
  exit
fi
if [[ "${1:-}" == "--measure-incremental" ]]; then
  shift
  uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python scripts/measure_incremental.py "$@"
  exit
fi
if [[ "${1:-}" == "--measure-native" ]]; then
  shift
  uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python scripts/measure_native.py "$@"
  exit
fi
if [[ "${1:-}" == "--native" ]]; then
  export PYTHONPATH="$PWD/conformance:$PWD/examples:$PYTHONPATH"
  uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python -m unittest -v test_native test_maintenance_invariants test_indexing
  exit
fi
uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python -m unittest discover -s conformance
if [[ $# == 0 && -z "${ATTEDRA_FIXTURES_DIR:-}" ]]; then
  # Keep the historical review matrix immutable. Replace the current
  # independent report only after the entire suite succeeds.
  review_tmp=$(mktemp conformance/.review.XXXXXXXX)
  trap 'rm -f "$review_tmp"; docker stop "$NAME" >/dev/null 2>&1 || true' EXIT
  uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python -B conformance/review/run_review.py --json > "$review_tmp"
  mv "$review_tmp" conformance/review.results.json
fi
uv run --no-project --python 3.12 --with "psycopg[binary]==3.3.6" python conformance/run.py "$@"
