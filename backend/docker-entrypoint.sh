#!/bin/sh
set -eu

cd /app
echo "Applying database migrations..."
alembic upgrade head

exec "$@"
