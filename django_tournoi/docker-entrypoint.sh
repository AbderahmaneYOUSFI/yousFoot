#!/bin/sh
set -e

# Database readiness is guaranteed by the compose healthcheck (depends_on: service_healthy).
python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
