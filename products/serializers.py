from rest_framework import serializers
from products.models import Product, ProductImage, Promotion, ReturnProduct, ProductSpecifications
from common.models import Category, Tag, SEO, ImageUpload
from products.enums import DiscountType
from django.db.models import Q
from users.enums import UserRole
from orders.models import OrderItem
from orders.enums import OrderStatus
from review.models import Review
from filtersbytype.models import FilterByType, FilterOption
from flassdeals.models import FlassDeal
from filtersbytype.serializers import FilterByTypeSerializer, FilterOptionSerializer




class PromotionSerializer(serializers.ModelSerializer):
    products = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all(), many=True)
    status = serializers.SerializerMethodField()

    class Meta:
        model = Promotion
        fields = [
            "id", "name", "discount_type", "discount_value", "products",
            "start_datetime", "end_datetime", "description",
            "is_active", "status",
        ]

    def get_status(self, obj):
        return obj.status

    def validate(self, attrs):
        if attrs["discount_type"] == DiscountType.PERCENTAGE.value:
            if attrs["discount_value"] < 0 or attrs["discount_value"] > 100:
                raise serializers.ValidationError(
                    {"discount_value": "Percentage discount must be between 0 and 100."}
                )
        if attrs["end_datetime"] <= attrs["start_datetime"]:
            raise serializers.ValidationError(
                {"end_datetime": "End date must be after start date."}
            )
        return attrs






class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "created_at"]













class ProductSpecificationsSerializer(serializers.ModelSerializer):
    # Use a permissive field for assembly_required so we accept any incoming
    # shape (string, bool, single-item list) and store a string in the model.
    class AnyToStringField(serializers.Field):
        def to_internal_value(self, data):
            # Accept list/tuple by taking the first element, accept bools,
            # numbers, strings and None.
            if data is None:
                return ""
            if isinstance(data, (list, tuple)):
                return "" if len(data) == 0 else str(data[0])
            if isinstance(data, bool):
                return "true" if data else "false"
            return str(data)

        def to_representation(self, value):
            # Represent as-is (string stored in DB)
            return value

    assembly_required = AnyToStringField(required=False)

    class Meta:
        model = ProductSpecifications
        fields = [
            "dimensions",
            "material",
            "color",
            "weight",
            "assembly_required",
            "warranty",
            "care_instructions",
            "country_of_origin",
        ]



class ProductReviewInlineSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "rating", "comment", "user", "created_at"]

    def get_user(self, obj):
        first_name = getattr(obj.user, "first_name", "")
        last_name = getattr(obj.user, "last_name", "")
        full_name = (first_name + " " + last_name).strip()
        if full_name:
            name = full_name
        else:
            name = getattr(obj.user, "username", "Unknown")
        return {
            "id": obj.user.id,
            "name": name
        }







class ProductSerializer(serializers.ModelSerializer):
    prod_id = serializers.CharField(read_only=True)
    vendor = serializers.HiddenField(default=serializers.CurrentUserDefault())
    vendor_id = serializers.IntegerField(source="vendor.id", read_only=True)
    vendor_details = serializers.SerializerMethodField()
    categories = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Category.objects.all(), required=False
    )

    product_filter = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True,
        write_only=False
    )

    def to_internal_value(self, data):
        # Print incoming data for debugging
        print("Incoming data:", data)
        if 'product_filter' in data:
            print("Product filter data:", data['product_filter'])
            if isinstance(data['product_filter'], dict):
                # Convert dict to list
                data = data.copy()
                data['product_filter'] = [
                    int(v) for v in data['product_filter'].values()
                    if str(v).isdigit()
                ]
        return super().to_internal_value(data)

    def validate_product_filter(self, value):
        print("Validating product_filter:", value)
        if not value:
            return []
        
        # If we get a string that looks like JSON array, try to parse it
        if isinstance(value, str):
            try:
                import json
                value = json.loads(value)
            except json.JSONDecodeError:
                pass
                
        # If we got a dict, extract the values
        if isinstance(value, dict):
            value = list(value.values())
            
        # Ensure we have integers
        try:
            value = [int(v) for v in value if v and str(v).strip()]
        except (TypeError, ValueError) as e:
            print(f"Error converting to integers: {e}")
            raise serializers.ValidationError("All values must be valid integers")
            
        # Remove any duplicates and sort
        value = sorted(list(set(value)))
        print(f"Final value after processing: {value}")
            
        filter_options = FilterOption.objects.filter(id__in=value)
        if len(filter_options) != len(value):
            raise serializers.ValidationError("Some filter options do not exist")
        return filter_options
    tags = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Tag.objects.all(), required=False
    )
    seo = serializers.PrimaryKeyRelatedField(
        queryset=SEO.objects.all(), required=False, allow_null=True
    )
    images = ProductImageSerializer(many=True, read_only=True)
    uploaded_images = serializers.ListField(
        child=serializers.ImageField(),
        write_only=True,
        required=False
    )
    reviews = ProductReviewInlineSerializer(many=True, read_only=True)
    
    average_rating = serializers.SerializerMethodField()

    specifications = serializers.JSONField(required=False, allow_null=True)


    promotion_discount_type = serializers.SerializerMethodField()
    promotion_discount_value = serializers.SerializerMethodField()
    old_price = serializers.SerializerMethodField()
    new_price = serializers.SerializerMethodField()
    flassdeal_offer_price = serializers.SerializerMethodField()
    flassdeal_id = serializers.SerializerMethodField()
    flassdeal_is_active = serializers.SerializerMethodField()
    flassdeal_start_date = serializers.SerializerMethodField()
    flassdeal_end_date = serializers.SerializerMethodField()
    flassdeal_available_stock = serializers.SerializerMethodField()
    flassdeal_image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "prod_id", "vendor", "vendor_id", "vendor_details",
            "categories", "tags", "seo",
            "name", "slug", "sku",
            "short_description", "full_description",
            "price1", "price2", "price3",
            "option1", "option2", "option3", "option4",
            "is_stock", "stock_quantity",
            "home_delivery", "pickup", "partner_delivery", "estimated_delivery_days",
            "status", "featured", "is_active", "is_feature",
            "images", "uploaded_images",
            "created_at", "updated_at", "is_approve",
            "specifications", "average_rating", "reviews",
            "promotion_discount_type", "promotion_discount_value", "old_price", "new_price",
            "flassdeal_offer_price",
            "flassdeal_id", "flassdeal_is_active", "flassdeal_start_date", "flassdeal_end_date", "flassdeal_available_stock", "flassdeal_image",
            "product_filter"
        ]
        read_only_fields = [
            "id", "average_rating", "vendor", "vendor_id", "slug", "status", "featured",
            "created_at", "updated_at", "is_active", "is_approve",
        ]
        ref_name = "ProductsProductSerializer"


    def get_average_rating(self, obj):
        reviews = obj.reviews.all()
        if not reviews.exists():
            return 0
        total = sum([r.rating for r in reviews])
        return round(total / reviews.count(), 2)  


    def get_vendor_details(self, obj):
        from users.serializers import UserSerializer
        return UserSerializer(obj.vendor).data


    def get_active_promotion(self, obj):
        promotion = obj.promotions.filter(is_active=True).order_by('-start_datetime').first()
        return promotion
    
    def get_promotion_discount_type(self, obj):
        promotion = self.get_active_promotion(obj)
        if promotion:
            return promotion.discount_type
        return None

    def get_promotion_discount_value(self, obj):
        promotion = self.get_active_promotion(obj)
        if promotion:
            return promotion.discount_value
        return None

    def get_old_price(self, obj):
        # Assuming price1 is the main price
        return obj.price1

    def get_new_price(self, obj):
        promotion = self.get_active_promotion(obj)
        price = obj.price1
        if promotion:
            if promotion.discount_type == DiscountType.PERCENTAGE.value:
                discount = price * (promotion.discount_value / 100)
                return round(price - discount, 2)
            elif promotion.discount_type == DiscountType.FLAT.value:
                return round(price - promotion.discount_value, 2)
        return price

    def get_flassdeal_offer_price(self, obj):
        try:
            # pick the most recent active flassdeal for this product
            flass = FlassDeal.objects.filter(product=obj, is_active=True).order_by('-start_date').first()
            if not flass:
                return None
            # ensure there's available stock
            if getattr(flass, 'available_stock', None) is not None and flass.available_stock <= 0:
                return None
            return flass.offer_price
        except Exception:
            return None

    def _get_active_flass(self, obj):
        try:
            return FlassDeal.objects.filter(product=obj, is_active=True).order_by('-start_date').first()
        except Exception:
            return None

    def get_flassdeal_id(self, obj):
        flass = self._get_active_flass(obj)
        return flass.id if flass else None

    def get_flassdeal_is_active(self, obj):
        flass = self._get_active_flass(obj)
        return bool(flass and flass.is_active)

    def get_flassdeal_start_date(self, obj):
        flass = self._get_active_flass(obj)
        if not flass:
            return None
        return flass.start_date

    def get_flassdeal_end_date(self, obj):
        flass = self._get_active_flass(obj)
        if not flass:
            return None
        return flass.end_date

    def get_flassdeal_available_stock(self, obj):
        flass = self._get_active_flass(obj)
        if not flass:
            return None
        try:
            return flass.available_stock
        except Exception:
            return None

    def get_flassdeal_image(self, obj):
        flass = self._get_active_flass(obj)
        if not flass:
            return None
        image_field = getattr(flass, 'upload_image', None)
        if not image_field:
            return None
        try:
            url = image_field.url
        except Exception:
            return None
        request = self.context.get('request')
        if request:
            return request.build_absolute_uri(url)
        return url


    def to_representation(self, instance):
        ret = super().to_representation(instance)
        try:
            specs_obj = getattr(instance, "specifications", None)
            if specs_obj is not None:
                ret["specifications"] = ProductSpecificationsSerializer(specs_obj).data
            else:
                ret["specifications"] = None
        except Exception:
            ret["specifications"] = None

        try:
            # import locally to avoid circular imports
            from filtersbytype.models import FilterOption
            option_ids = list(FilterOption.objects.filter(products=instance).values_list('id', flat=True))
            ret['product_filter'] = option_ids
        except Exception:
            ret['product_filter'] = []
        return ret

    def create(self, validated_data):
        categories = validated_data.pop("categories", [])
        tags = validated_data.pop("tags", [])
        uploaded_images = validated_data.pop("uploaded_images", [])
        specs_data = validated_data.pop("specifications", None)
        product_filter = validated_data.pop("product_filter", [])

        product = super().create(validated_data)

        if categories:
            product.categories.set(categories)
        if tags:
            product.tags.set(tags)
        if product_filter:
            for option in product_filter:
                option.products.add(product)

        if uploaded_images:
            if len(uploaded_images) > 5:
                raise serializers.ValidationError({"uploaded_images": "Maximum 5 images allowed per product."})
            for image in uploaded_images:
                ProductImage.objects.create(product=product, image=image)

        if specs_data:
            if not isinstance(specs_data, dict):
                raise serializers.ValidationError({"specifications": "Invalid format."})
            spec_ser = ProductSpecificationsSerializer(data=specs_data)
            spec_ser.is_valid(raise_exception=True)
            spec_ser.save(product=product)

        return product



    def update(self, instance, validated_data):
        categories = validated_data.pop("categories", None)
        tags = validated_data.pop("tags", None)
        uploaded_images = validated_data.pop("uploaded_images", [])
        specs_data = validated_data.pop("specifications", None)
        product_filter = validated_data.pop("product_filter", None)

        product = super().update(instance, validated_data)

        if categories is not None:
            product.categories.set(categories)
        if tags is not None:
            product.tags.set(tags)
        if product_filter is not None:
            existing_qs = FilterOption.objects.filter(products=product)
            for opt in existing_qs:
                opt.products.remove(product)
            for option in product_filter:
                option.products.add(product)

        if uploaded_images:
            if product.images.count() + len(uploaded_images) > 5:
                raise serializers.ValidationError({"uploaded_images": "Maximum 5 images allowed per product."})
            for image in uploaded_images:
                ProductImage.objects.create(product=product, image=image)

        if specs_data is not None:
            if not isinstance(specs_data, dict):
                raise serializers.ValidationError({"specifications": "Invalid format."})
            spec_ser = ProductSpecificationsSerializer(data=specs_data)
            spec_ser.is_valid(raise_exception=True)
            ProductSpecifications.objects.update_or_create(product=product, defaults=spec_ser.validated_data)

        return product
















class VendorProductSerializer(serializers.ModelSerializer):
    prod_id = serializers.CharField(read_only=True)
    image = serializers.SerializerMethodField()
    categories = serializers.StringRelatedField(many=True, read_only=True)
    price = serializers.DecimalField(source='active_price', max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Product
        fields = [
            'prod_id',
            'name',
            'image',
            'categories',
            'price',
            'stock_quantity',
            'status',
        ]
        read_only_fields = ['prod_id', 'name', 'image', 'categories', 'price', 'stock_quantity', 'status']

    def get_image(self, obj):
        primary_img = obj.images.filter(is_primary=True).first()
        if primary_img:
            return primary_img.image.url
        return None







class ReturnProductSerializer(serializers.ModelSerializer):
    requested_by = serializers.HiddenField(default=serializers.CurrentUserDefault())
    uploaded_images = serializers.ListField(
        child=serializers.ImageField(),
        required=False,
        write_only=True
    )
    uploaded_images_list = serializers.SerializerMethodField(read_only=True)

    status = serializers.CharField(read_only=True)
    order_item = serializers.PrimaryKeyRelatedField(
        queryset=OrderItem.objects.all(),
        required=True,
    )
    description = serializers.CharField(required=True)
    vendor_details = serializers.SerializerMethodField()
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        write_only=True,
        required=False
    )


    class Meta:
        model = ReturnProduct
        fields = [
            "id", "order_item", "product", "uploaded_images", "uploaded_images_list", "description", "requested_by", "status",
            "created_at", "updated_at", "vendor_details"
        ]
        read_only_fields = ["id", "created_at", "updated_at", "status", "requested_by", "vendor_details"]

    def get_vendor_details(self, obj):
        vendor = getattr(obj.product, "vendor", None)
        if vendor:
            return {
                "id": vendor.id,
                "email": getattr(vendor, "email", ""),
                "first_name": getattr(vendor, "first_name", ""),
                "last_name": getattr(vendor, "last_name", ""),
                "role": getattr(vendor, "role", ""),
            }
        return None


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            user = request.user
            if getattr(user, "role", None) == UserRole.CUSTOMER.value:
                # Only allow selecting order items that belong to orders
                # which are already PAID and that are not yet delivered. The
                # frontend should show paid-but-not-delivered items for return.
                self.fields["order_item"].queryset = (
                    OrderItem.objects.filter(order__customer=user, order__order_status=OrderStatus.PAID.value)
                    .exclude(status=OrderStatus.DELIVERED.value)
                )


    def create(self, validated_data):
        order_item = validated_data.get("order_item")
        if not order_item:
            raise serializers.ValidationError({"order_item": "Order item is required."})

        if not order_item.product:
            raise serializers.ValidationError({"order_item": "Order item has no product attached."})

        validated_data["product"] = order_item.product

        uploaded_images = validated_data.pop("uploaded_images", [])
        instance = super().create(validated_data)

        for image_file in uploaded_images:
            img_obj = ImageUpload.objects.create(image=image_file, uploaded_by=instance.requested_by)
            instance.uploaded_images.add(img_obj)

        return instance


    def get_uploaded_images_list(self, obj):
        return [
            {
                "id": img.id,
                "image": img.image.url,
                "alt_text": img.alt_text,
                "uploaded_at": img.uploaded_at
            }
            for img in obj.uploaded_images.all()
        ]

    def validate(self, data):
        user = self.context["request"].user
        order_item = data.get("order_item")

        if order_item:
            if order_item.order.customer != user:
                raise serializers.ValidationError("You can only return products from your own orders.")
            # Accept return requests if either the item or its parent order
            # is in a PAID or DELIVERED state. This covers cases where
            # payment is recorded at order level but items keep 'paid'
            # status differently.
            item_ok = order_item.status in (OrderStatus.PAID.value, OrderStatus.DELIVERED.value)
            order_ok = order_item.order.order_status in (OrderStatus.PAID.value, OrderStatus.DELIVERED.value)
            if not (item_ok or order_ok):
                raise serializers.ValidationError(
                    {"order_item": "You can only return products from paid or delivered orders/items."}
                )

        if getattr(user, "role", None) != UserRole.CUSTOMER.value:
            raise serializers.ValidationError("Only customers can request product returns.")

        images = data.get("uploaded_images", [])
        if len(images) > 5:
            raise serializers.ValidationError({"uploaded_images": "Maximum 5 images allowed."})

        return data