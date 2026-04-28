#!/usr/bin/env bash
set -e

# Collect static files
echo "📦 Collecting static files..."
mkdir -p staticfiles
python manage.py collectstatic --no-input

# Apply migrations
echo "🚀 Applying migrations..."
python manage.py migrate

# Create default superuser if not exists
echo "👑 Creating default superuser..."
python manage.py shell -c "
from django.contrib.auth import get_user_model;
User = get_user_model();
if not User.objects.filter(email='admin@gmail.com').exists():
    User.objects.create_superuser(email='admin@gmail.com', password='123')
"

# Start server or celery based on container
if [[ "$1" == "celery_worker" ]]; then
    echo "🔥 Starting Celery Worker..."
    exec celery -A main worker --loglevel=info
elif [[ "$1" == "celery_beat" ]]; then
    echo "🔥 Starting Celery Beat..."
    exec celery -A main beat --loglevel=info
else
    # Start Gunicorn with Uvicorn workers ONLY for the web container (wiroko_web)
    echo "🔥 Starting Gunicorn with Uvicorn workers..."
    exec gunicorn main.asgi:application \
        --workers 4 \
        --worker-class uvicorn.workers.UvicornWorker \
        --bind 0.0.0.0:8000 \
        --access-logfile -
fi