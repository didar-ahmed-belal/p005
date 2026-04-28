# orders/serializers.py
from rest_framework import serializers
from decimal import Decimal
from products.models import Product
from products.serializers import ProductSerializer
from .models import Order, OrderItem, ShippingAddress, CartItem
from flassdeals.models import FlassDeal
from orders.enums import DeliveryType
from products.enums import ProductStatus




# -------- Shipping Address Serializers --------
class ShippingAddressInlineSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingAddress
        fields = [
            "full_name",
            "phone_number",
            "email",
            "street_address",
            "landmark",
            "apartment_name",
            "floor_number",
            "flat_number",
            "city",
            "zip_code",
            "billing_same_as_shipping",
        ]
        extra_kwargs = {
            "full_name": {"required": False, "allow_blank": True},
            "phone_number": {"required": False, "allow_blank": True},
            "street_address": {"required": False, "allow_blank": True},
            "city": {"required": False, "allow_blank": True},
            "zip_code": {"required": False, "allow_blank": True},
            "landmark": {"required": False, "allow_blank": True},
            "apartment_name": {"required": False, "allow_blank": True},
            "floor_number": {"required": False, "allow_blank": True},
            "flat_number": {"required": False, "allow_blank": True},
        }


class ShippingAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingAddress
        fields = [
            "id",
            "user",
            "full_name",
            "phone_number",
            "email",
            "street_address",
            "landmark",
            "apartment_name",
            "floor_number",
            "flat_number",
            "city",
            "zip_code",
            "billing_same_as_shipping",
        ]
        read_only_fields = ["id", "user"]


class ShippingAddressAttachSerializer(ShippingAddressInlineSerializer):
    order_id = serializers.IntegerField(write_only=True, required=True)

    class Meta(ShippingAddressInlineSerializer.Meta):
        fields = ["order_id"] + ShippingAddressInlineSerializer.Meta.fields


# -------- Order Items --------
class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    
    class Meta:
        model = OrderItem
        fields = ["id", "product", "quantity", "price"]




# -------- Order Serializer --------
class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    selected_shipping_address = ShippingAddressInlineSerializer(read_only=True)
    selected_shipping_address_id = serializers.PrimaryKeyRelatedField(
        source="selected_shipping_address",
        queryset=ShippingAddress.objects.none(),
        write_only=True,
        required=False
    )

    order_status_display = serializers.CharField(source="get_order_status_display", read_only=True)
    payment_status_display = serializers.CharField(source="get_payment_status_display", read_only=True)
    delivery_type_display = serializers.CharField(source="get_delivery_type_display", read_only=True)

    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        source="items",  # Will be used to create the OrderItem
        write_only=True,
        required=False
    )

    product_image = serializers.SerializerMethodField()
    class Meta:
        model = Order
        fields = [
            "id", "order_id",
            "customer", "vendor",
            "subtotal", "discount_amount", "promo_code",
            "tax_amount", "delivery_fee", "total_amount",
            "delivery_type", "delivery_type_display",
            "delivery_instructions", "estimated_delivery", "delivery_date",
            "selected_shipping_address", "selected_shipping_address_id",
            "payment_method", "payment_status", "payment_status_display",
            "product_image",
            "order_status", "order_status_display",
            "order_date", "item_count", "notes",
            "items",
            "product_id",  
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "order_id", "order_date", "items",
            "subtotal", "tax_amount", "delivery_fee", "total_amount",
            "item_count", "order_status", "payment_status",
            "created_at", "updated_at",
        ]

    def get_product_image(self, obj):
        request = self.context.get("request")
        first_item = obj.items.first()
        if not first_item or not getattr(first_item, "product", None):
            return None
        image_field = getattr(first_item.product, "image", None)
        if not image_field:
            return None
        try:
            url = image_field.url
        except Exception:
            return None
        if request:
            return request.build_absolute_uri(url)
        return url

    def validate_selected_shipping_address(self, value):
        user = self.context["request"].user
        if value and value.user != user:
            raise serializers.ValidationError("This shipping address does not belong to you.")
        return value

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Avoid circular import by local import
        from users.serializers import UserSerializer
        self.fields["customer"] = UserSerializer(read_only=True)
        self.fields["vendor"] = UserSerializer(read_only=True)

        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["selected_shipping_address_id"].queryset = ShippingAddress.objects.filter(
                user=request.user
            )







# -------- Cart --------
class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(status=ProductStatus.APPROVED.value, is_active=True),
        write_only=True,
        source="product"
    )

    flassdeal_id = serializers.PrimaryKeyRelatedField(
        queryset=FlassDeal.objects.filter(is_active=True),
        write_only=True,
        source="flassdeal",
        required=False,
    )

    flassdeal = serializers.PrimaryKeyRelatedField(read_only=True)
    class Meta:
        model = CartItem
        fields = ["id", "product", "product_id", "flassdeal", "flassdeal_id", "quantity", "price_snapshot"]
        read_only_fields = ["id", "price_snapshot"]

    def create(self, validated_data):
        user = self.context["request"].user

        flassdeal = validated_data.pop("flassdeal", None)
        product = validated_data.get("product")
        quantity = validated_data.get("quantity", 1)

        if flassdeal:
            product = flassdeal.product
            price_snapshot = getattr(flassdeal, "offer_price", None) or getattr(product, "price1", Decimal("0.00"))
        else:
            if not product:
                raise serializers.ValidationError("Product is required to add to cart.")
            price_snapshot = getattr(product, "price1", Decimal("0.00"))

        defaults = {"quantity": quantity, "price_snapshot": price_snapshot}
        if flassdeal:
            defaults["flassdeal"] = flassdeal

        cart_item, created = CartItem.objects.update_or_create(
            user=user, product=product,
            defaults=defaults
        )
        return cart_item

    def update(self, instance, validated_data):
        instance.quantity = validated_data.get("quantity", instance.quantity)
        instance.save(update_fields=["quantity"])
        return instance








class ReceiptOrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_image = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()
    discount_price = serializers.SerializerMethodField()
    offer_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            "product_name", "product_image", "quantity",
            "price", "line_total", "discount_price", "offer_price",
        ]

    def get_product_image(self, obj):
        request = self.context.get("request")
        product = getattr(obj, "product", None)
        if not product:
            return None
        image_field = getattr(product, "image", None)
        if not image_field:
            return None
        try:
            url = image_field.url
        except Exception:
            return None
        if request:
            return request.build_absolute_uri(url)
        return url

    def get_price(self, obj):
        # Return the original product price (price1)
        try:
            product = getattr(obj, "product", None)
            if not product:
                return Decimal("0.00")
            return Decimal(getattr(product, 'price1', Decimal('0.00'))).quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')

    def get_applied_price(self, obj):
        try:
            product = getattr(obj, "product", None)
            if not product:
                price_snapshot = getattr(obj, "price", None)
                return Decimal(price_snapshot or Decimal('0.00')).quantize(Decimal('0.01'))

            try:
                flass = product.flass_deals.filter(is_active=True).order_by('-start_date').first()
                if flass and getattr(flass, 'available_stock', None) is not None and flass.available_stock <= 0:
                    flass = None
                if flass:
                    return Decimal(getattr(flass, 'offer_price')).quantize(Decimal('0.01'))
            except Exception:
                pass

            try:
                promo = product.promotions.filter(is_active=True).order_by('-start_datetime').first()
                if promo:
                    base = Decimal(getattr(product, 'price1', Decimal('0.00')))
                    if getattr(promo, 'discount_type', None) == 'percentage':
                        disc = Decimal(promo.discount_value)
                        discounted = (base * (Decimal('100') - disc) / Decimal('100')).quantize(Decimal('0.01'))
                        return discounted
                    else:
                        discounted = (base - Decimal(promo.discount_value)).quantize(Decimal('0.01'))
                        return max(discounted, Decimal('0.00'))
            except Exception:
                pass

            price_snapshot = getattr(obj, "price", None)
            if price_snapshot not in (None, ""):
                return Decimal(price_snapshot).quantize(Decimal('0.01'))

            # 4. fallback to base price
            return Decimal(getattr(product, 'price1', Decimal('0.00'))).quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')


    def get_line_total(self, obj):
        try:
            price = self.get_applied_price(obj)
            qty = getattr(obj, 'quantity', 1) or 1
            return (Decimal(price) * Decimal(qty)).quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')

    def get_discount_price(self, obj):
        try:
            product = getattr(obj, 'product', None)
            if not product:
                return None
            promo = product.promotions.filter(is_active=True).order_by('-start_datetime').first()
            if not promo:
                return None
            base = Decimal(getattr(product, 'price1', Decimal('0.00')))
            if getattr(promo, 'discount_type', None) == 'percentage':
                disc = Decimal(promo.discount_value)
                discounted = (base * (Decimal('100') - disc) / Decimal('100')).quantize(Decimal('0.01'))
                return discounted
            else:
                discounted = (base - Decimal(promo.discount_value)).quantize(Decimal('0.01'))
                return max(discounted, Decimal('0.00'))
        except Exception:
            return None

    def get_offer_price(self, obj):
        try:
            product = getattr(obj, 'product', None)
            if not product:
                return None
            flass = product.flass_deals.filter(is_active=True).order_by('-start_date').first()
            if not flass:
                return None
            if getattr(flass, 'available_stock', None) is not None and flass.available_stock <= 0:
                return None
            return Decimal(getattr(flass, 'offer_price')).quantize(Decimal('0.01'))
        except Exception:
            return None


class OrderReceiptSerializer(serializers.ModelSerializer):
    items = ReceiptOrderItemSerializer(many=True, read_only=True)
    shipping_address = ShippingAddressInlineSerializer(source="selected_shipping_address", read_only=True)

    customer_name = serializers.CharField(source="customer.get_full_name", read_only=True)
    vendor_name = serializers.CharField(source="vendor.get_full_name", read_only=True)

    order_status_display = serializers.CharField(source="get_order_status_display", read_only=True)
    payment_status_display = serializers.CharField(source="get_payment_status_display", read_only=True)
    delivery_type_display = serializers.CharField(source="get_delivery_type_display", read_only=True)

    subtotal = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()
    total_discount_amount = serializers.SerializerMethodField()

    class Meta:
        model = Order

        fields = [
            "order_id", "order_date", "estimated_delivery",
            "customer_name", "vendor_name",
            "items", "subtotal", "discount_amount", "total_amount",
            "total_discount_amount",
            "delivery_type_display", "order_status_display", "payment_status_display",
            "payment_method", "shipping_address",
        ]

    def get_subtotal(self, obj):
        try:
            subtotal = Decimal("0.00")
            for item in obj.items.all():
                s = ReceiptOrderItemSerializer(item, context=self.context)
                line = s.get_line_total(item)
                subtotal += Decimal(line)
            return subtotal.quantize(Decimal("0.01"))
        except Exception:
            return getattr(obj, "subtotal", Decimal("0.00"))

    def get_total_amount(self, obj):
        try:
            subtotal = Decimal(self.get_subtotal(obj))
            discount = Decimal(getattr(obj, "discount_amount", Decimal("0.00")) or Decimal("0.00"))
            total = (subtotal - discount).quantize(Decimal("0.01"))
            return total
        except Exception:
            return getattr(obj, "total_amount", Decimal("0.00"))

    def get_total_discount_amount(self, obj):
        """Sum of (original_price - applied_price) * quantity across items."""
        try:
            total_disc = Decimal('0.00')
            for item in obj.items.all():
                # original/base price
                product = getattr(item, 'product', None)
                base = Decimal(getattr(product, 'price1', Decimal('0.00')) if product else getattr(item, 'price', Decimal('0.00')))
                applied = self.fields['items'].child.get_applied_price(item) if hasattr(self.fields['items'].child, 'get_applied_price') else Decimal(getattr(item, 'price', Decimal('0.00')))
                qty = getattr(item, 'quantity', 1) or 1
                disc = (Decimal(base) - Decimal(applied)) * Decimal(qty)
                if disc > 0:
                    total_disc += disc
            return total_disc.quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')