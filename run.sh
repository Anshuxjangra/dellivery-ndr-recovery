#!/bin/sh
set -eu
set -a
. ./.env
set +a
.venv/bin/alembic upgrade head
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8010 --no-access-log --timeout-keep-alive 5
