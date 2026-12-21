#!/bin/sh
# Runs on every backend container start.
set -e

echo "Applying database migrations..."
python manage.py migrate --noinput

echo "Starting Django on 0.0.0.0:8000..."
exec python manage.py runserver 0.0.0.0:8000
