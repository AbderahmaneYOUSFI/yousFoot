#!/bin/sh
set -e

# Database readiness is guaranteed by the compose healthcheck (depends_on: service_healthy).
python manage.py migrate --noinput
python manage.py collectstatic --noinput

# Rebuild the search index from the database (source of truth).
if [ -n "$ELASTICSEARCH_URL" ]; then
    python manage.py search_index --rebuild -f
fi

exec "$@"
