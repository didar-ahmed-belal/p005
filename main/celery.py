import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')

app = Celery('main')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Configure periodic tasks
app.conf.beat_schedule = {
    'recalculate-flassdeals-every-5-minutes': {
        'task': 'flassdeals.tasks.recalculate_flassdeals',
        'schedule': crontab(minute='*/5'),  # Run every 5 minutes
    },
}
