#!/usr/bin/env bash
set -euo pipefail

python manage.py migrate --noinput

if [[ "${RUN_COLLECTSTATIC:-1}" == "1" ]]; then
  python manage.py collectstatic --noinput
fi

exec "$@"
