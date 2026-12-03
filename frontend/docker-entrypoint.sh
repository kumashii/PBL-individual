#!/bin/sh
set -eu

if [ ! -e node_modules/next/package.json ]; then
  echo "Installing frontend dependencies..."
  npm ci
fi

exec "$@"
