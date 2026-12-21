#!/bin/sh
# Runs on every backend container start.
set -e

echo "Applying database migrations..."
python manage.py migrate --noinput

# Idempotent: safe on every start. Set SEED_DEMO_DATA=0 in .env to skip.
if [ "${SEED_DEMO_DATA:-1}" = "1" ]; then
  echo "Seeding demo data..."
  python manage.py seed_demo
fi

echo "Starting Django on 0.0.0.0:8000..."
exec python manage.py runserver 0.0.0.0:8000
