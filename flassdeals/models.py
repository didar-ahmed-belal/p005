from django.db import models
from django.utils import timezone
from products.models import Product
from users.models import BaseModel
from django.db.models import Sum

# Create your models here.


class FlassDeal(BaseModel):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='flass_deals')
    # deal_price = models.DecimalField(max_digits=10, decimal_places=2)
    offer_price = models.DecimalField(max_digits=10, decimal_places=2)
    upload_image = models.ImageField(upload_to='flassdeals/')
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    stock_count = models.PositiveIntegerField(default=0)
    sold_count = models.PositiveIntegerField(default=0)
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        # offer_price is used as the deal display price
        return f"FlassDeal: {self.product.name} at {self.offer_price}"

    def save(self, *args, **kwargs):
        # Ensure start_date/end_date are timezone-aware before comparing
        try:
            if self.start_date and timezone.is_naive(self.start_date):
                self.start_date = timezone.make_aware(self.start_date, timezone.get_default_timezone())
        except Exception:
            # If start_date missing or invalid, ignore
            pass

        try:
            if self.end_date and timezone.is_naive(self.end_date):
                self.end_date = timezone.make_aware(self.end_date, timezone.get_default_timezone())
        except Exception:
            pass
        # Compute is_active based on current time window and stock_count
        now = timezone.now()
        try:
            in_window = False
            if self.start_date and self.end_date:
                in_window = (self.start_date <= now < self.end_date)

            # Active when inside window and stock available; otherwise inactive
            if (in_window and (self.stock_count and self.stock_count > 0)):
                self.is_active = True
            else:
                # If end_date has passed or no stock, mark inactive
                if self.end_date and now >= self.end_date:
                    self.is_active = False
                if self.stock_count == 0:
                    self.is_active = False
        except Exception:
            # If anything goes wrong during computation, leave is_active as-is
            pass
        super().save(*args, **kwargs)

    @property
    def available_stock(self):
        return max(0, self.stock_count - self.sold_count)

    def update_sales(self, quantity_sold, sale_amount):

        self.sold_count += quantity_sold
        self.total_sales += sale_amount
        if self.sold_count >= self.stock_count:
            self.is_active = False
        self.save()