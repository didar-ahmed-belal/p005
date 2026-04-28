from decouple import config
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASES = {
    'default': {
        'ENGINE': config('DB_ENGINE', default='django.db.backends.sqlite3'),
        'NAME': config('DB_NAME', default=os.path.join(BASE_DIR, 'db.sqlite3')),
        'USER': config('DB_USER', default=''),
        'PASSWORD': config('DB_PASSWORD', default=''),
        'HOST': config('DB_HOST', default=''),
        'PORT': config('DB_PORT', default=''),
    }
}

CHANNEL_LAYERS_DEFAULT_HOST = config('CHANNEL_LAYERS_DEFAULT_HOST', default='redis')
CHANNEL_LAYERS_DEFAULT_PORT = config('CHANNEL_LAYERS_DEFAULT_PORT', default=6379)

CELERY_BROKER_URL = f"redis://{CHANNEL_LAYERS_DEFAULT_HOST}:{CHANNEL_LAYERS_DEFAULT_PORT}/0"
