from rest_framework import serializers
from decimal import Decimal
from products.serializers import ProductSerializer
from products.models import Product
from products.enums import ProductStatus
from .models import FlassDeal


class FlassDealSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(status=ProductStatus.APPROVED.value, is_active=True),
        source='product', write_only=True, required=False
    )
    quantity = serializers.IntegerField(required=False, default=1)
    price_snapshot = serializers.SerializerMethodField(read_only=True)
    upload_image = serializers.ImageField(required=False, allow_null=True)
    off_amount = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = FlassDeal
        fields = [
            'id', 'product', 'product_id', 'product_id', 'offer_price',
            'price_snapshot', 'off_amount', 'quantity', 'upload_image', 'start_date', 'end_date',
            'is_active', 'stock_count', 'sold_count', 'total_sales', 'available_stock',
            'created_at', 'updated_at'
        ]
    read_only_fields = ['id', 'created_at', 'updated_at', 'sold_count',
                'total_sales', 'available_stock', 'price_snapshot', 'off_amount']

    def validate_upload_image(self, value):
        if self.context['request'].method in ['PATCH', 'PUT']:
            if not value and not self.instance.upload_image:
                raise serializers.ValidationError("An image is required.")
        elif self.context['request'].method == 'POST' and not value:
            raise serializers.ValidationError("An image is required for new flash deals.")
        return value

    def validate(self, attrs):
        start = attrs.get('start_date') if 'start_date' in attrs else getattr(self.instance, 'start_date', None)
        end = attrs.get('end_date') if 'end_date' in attrs else getattr(self.instance, 'end_date', None)

        if start and end:
            if start >= end:
                raise serializers.ValidationError({
                    'start_date': 'start_date must be before end_date',
                    'end_date': 'end_date must be after start_date'
                })

        return attrs

    def get_price_snapshot(self, obj):
        try:
            return obj.offer_price
        except Exception:
            return None

    def get_off_amount(self, obj):
        """Return the absolute amount discounted (product.price1 - offer_price) if available."""
        try:
            product = getattr(obj, 'product', None)
            offer = getattr(obj, 'offer_price', None)
            if product is None or offer in (None, ''):
                return None
            base = Decimal(getattr(product, 'price1', Decimal('0.00')))
            off = (base - Decimal(offer)).quantize(Decimal('0.01'))
            # don't return negative values
            return off if off >= Decimal('0.00') else Decimal('0.00')
        except Exception:
            return None

    def create(self, validated_data):
        quantity = validated_data.pop('quantity', None)
        return FlassDeal.objects.create(**validated_data)

    def update(self, instance, validated_data):
        # remove non-model fields
        validated_data.pop('quantity', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance