from django.core.management.base import BaseCommand
from django.utils import timezone
from flassdeals.models import FlassDeal

class Command(BaseCommand):
    help = 'Recalculate is_active for all FlassDeal rows based on start/end and stock_count'

    def handle(self, *args, **options):
        now = timezone.now()
        updated = 0
        for f in FlassDeal.objects.all():
            try:
                start = f.start_date
                end = f.end_date
                stock = f.stock_count or 0
                in_window = False
                if start and end:
                    # make aware if naive
                    try:
                        if timezone.is_naive(start):
                            start = timezone.make_aware(start, timezone.get_default_timezone())
                    except Exception:
                        pass
                    try:
                        if timezone.is_naive(end):
                            end = timezone.make_aware(end, timezone.get_default_timezone())
                    except Exception:
                        pass
                    in_window = (start <= now < end)

                should_be_active = (in_window and stock > 0) or (f.is_active and stock > 0 and (not start and not end))

                if f.is_active != should_be_active:
                    f.is_active = should_be_active
                    f.save(update_fields=['is_active'])
                    updated += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"Skipped {f.id}: {e}"))

        self.stdout.write(self.style.SUCCESS(f"Recalculated is_active for {updated} FlassDeal(s)"))
