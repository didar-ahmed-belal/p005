from celery import shared_task
from django.core.management import call_command

@shared_task
def recalculate_flassdeals():
    call_command('recalc_flassdeals')