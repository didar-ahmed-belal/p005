
from rest_framework import serializers
from common.models import Category, Tag, SEO, SavedProduct
from products.models import Product
from users.serializers import UserPublicSerializer
from orders.models import Order, OrderItem, ShippingAddress
from common.models import ImageUpload
from common.models import Banner, Wishlist, SubscibeUser
from rest_framework.exceptions import ValidationError
from filtersbytype.models import FilterByType, FilterOption
from users.models import User
class BasicProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ['id', 'name', 'slug', 'price1', 'is_stock', 'stock_quantity', 
                 'status', 'is_active', 'is_approve']


class ImageUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImageUpload
        fields = ["id", "image", "alt_text", "uploaded_at"]


    


class CategorySerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()
    filter_data = serializers.SerializerMethodField()
    filter_by_types = serializers.ListField(child=serializers.DictField(), write_only=True, required=False)

    class Meta:
        model = Category
        fields = ['id', 'name', 'parent', 'slug', 'image', 'children', 'filter_data', 'filter_by_types', 'created_at', 'updated_at']
        read_only_fields = ['id', 'slug', 'created_at', 'updated_at']

    def get_children(self, obj):
        children = obj.children.all()
        if children:
            return CategorySerializer(children, many=True).data
        return []

    def get_filter_data(self, obj):
        from filtersbytype.serializers import FilterByTypeSerializer, FilterOptionSerializer
        children = obj.children.all()
        result = []
        for child in children:
            filter_by_types = FilterByType.objects.filter(categories=child)
            for fbt in filter_by_types:
                filter_options = FilterOption.objects.filter(filter_by_type=fbt)
                result.append({
                    'category_id': child.id,
                    'category_name': child.name,
                    'filter_by_type': FilterByTypeSerializer(fbt).data,
                    'filter_options': FilterOptionSerializer(filter_options, many=True).data
                })
        return result

    def validate(self, data):
        name = data.get('name')
        parent = data.get('parent')

        if not name:
            raise serializers.ValidationError({"name": "This field is required."})

        if self.instance and parent and self.instance.pk == parent.pk:
            raise serializers.ValidationError({"parent": "A category cannot be its own parent."})

        return data

    def validate_name(self, value):
        if value: 
            qs = Category.objects.filter(name__iexact=value)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("Category with this name already exists.")
        return value

    def _apply_filter_by_types(self, category_instance, filter_by_types_data):

        from filtersbytype.serializers import FilterByTypeNestedSerializer
        from filtersbytype.models import FilterByType

        for item in filter_by_types_data:
            # validate via nested serializer
            # if id provided, try update
            fbt_id = item.get('id')
            if fbt_id:
                try:
                    fbt = FilterByType.objects.get(pk=fbt_id)
                    serializer = FilterByTypeNestedSerializer(fbt, data=item, context={'category': category_instance})
                    serializer.is_valid(raise_exception=True)
                    serializer.save()
                except FilterByType.DoesNotExist:
                    serializer = FilterByTypeNestedSerializer(data=item, context={'category': category_instance})
                    serializer.is_valid(raise_exception=True)
                    serializer.save()
            else:
                # Try to find an existing FilterByType matching by name and filter_type
                # that is already associated with this category to avoid creating duplicates.
                name = item.get('name')
                ftype = item.get('filter_type')
                existing = None
                if name:
                    qs = FilterByType.objects.filter(name__iexact=name)
                    if ftype:
                        qs = qs.filter(filter_type=ftype)
                    # prefer ones already linked to the category
                    qs = qs.filter(categories=category_instance)
                    existing = qs.first()

                if existing:
                    serializer = FilterByTypeNestedSerializer(existing, data=item, context={'category': category_instance})
                    serializer.is_valid(raise_exception=True)
                    serializer.save()
                else:
                    serializer = FilterByTypeNestedSerializer(data=item, context={'category': category_instance})
                    serializer.is_valid(raise_exception=True)
                    serializer.save()

    def create(self, validated_data):
        filter_by_types_data = validated_data.pop('filter_by_types', None)
        instance = super().create(validated_data)
        if filter_by_types_data:
            self._apply_filter_by_types(instance, filter_by_types_data)
        return instance

    def update(self, instance, validated_data):
        filter_by_types_data = validated_data.pop('filter_by_types', None)
        instance = super().update(instance, validated_data)
        if filter_by_types_data is not None:
            # sync provided filter_by_types
            self._apply_filter_by_types(instance, filter_by_types_data)
        return instance









# -------------------
# Tag
# -------------------
class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['id', 'name', 'slug', 'created_at', 'updated_at']
        read_only_fields = ['id', 'slug', 'created_at', 'updated_at']

    def validate_name(self, value):
        qs = Tag.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Tag with this name already exists.")
        return value




# -------------------
# SEO
# -------------------
class SEOSerializer(serializers.ModelSerializer):
    class Meta:
        model = SEO
        fields = ['id', 'title', 'meta_description']


# -------------------
# SavedProduct
# -------------------
class SavedProductSerializer(serializers.ModelSerializer):
    vendor = UserPublicSerializer(read_only=True)

    class Meta:
        model = SavedProduct
        fields = [
            'id', 'vendor', 'name', 'data', 'status',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'vendor', 'created_at', 'updated_at']
        ref_name = "SavedProductsSerializer"


    def create(self, validated_data):
        validated_data['vendor'] = self.context['request'].user
        return super().create(validated_data)




class OrderListSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()
    vendor_name = serializers.SerializerMethodField()
    total = serializers.DecimalField(source='total_amount', max_digits=10, decimal_places=2, read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    order_status_display = serializers.CharField(source='get_order_status_display', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id',
            'order_id',
            'order_date',
            'total',
            'payment_method_display',
            'order_status_display',
            'customer_name',
            'vendor_name',
        ]

    def get_customer_name(self, obj):
        user = obj.customer
        if user:
            full_name = getattr(user, 'get_full_name', None)
            if callable(full_name):
                name = full_name()
                if name:
                    return name
            name = (user.first_name + " " + user.last_name).strip()
            if name:
                return name
            return getattr(user, 'email', 'Unknown Customer')
        return None

    def get_vendor_name(self, obj):
        user = obj.vendor
        if user:
            full_name = getattr(user, 'get_full_name', None)
            if callable(full_name):
                name = full_name()
                if name:
                    return name
            name = (user.first_name + " " + user.last_name).strip()
            if name:
                return name
            return getattr(user, 'email', 'Unknown Vendor')
        return None



class BannerSerializer(serializers.ModelSerializer):
    start_datetime = serializers.DateTimeField(required=False, allow_null=True)
    end_datetime = serializers.DateTimeField(required=False, allow_null=True)
    class Meta:
        model = Banner
        fields = [
            'id', 'is_active', 'image', 'title', 'subtitle', 'start_datetime', 'end_datetime',
            'position', 'alt_text', 'link', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        ref_name = "BannerSerializer"


    def validate_image(self, value):
        if not value:
            raise serializers.ValidationError("Image is required.")
        return value






class WishlistSerializer(serializers.ModelSerializer):
    user = UserPublicSerializer(read_only=True)
    product = BasicProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(), source='product', write_only=True
    )

    class Meta:
        model = Wishlist
        fields = ['id', 'user', 'product', 'product_id', 'added_at']
        read_only_fields = ['id', 'user', 'product', 'added_at']
        ref_name = "WishlistSerializer"

    def create(self, validated_data):
        user = self.context['request'].user
        product = validated_data['product']
        if Wishlist.objects.filter(user=user, product=product).exists():
            raise ValidationError("This product is already in your wishlist.")
        validated_data['user'] = user
        return super().create(validated_data)




class SubscibeUserSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True)
    user_email = serializers.SerializerMethodField(read_only=True)
    user_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SubscibeUser
        fields = ['id', 'email', 'user_email', 'user_name', 'created_at']
        read_only_fields = ['id', 'created_at', 'user_email', 'user_name']

    def get_user_email(self, obj):
        return getattr(obj.user, 'email', None)

    def get_user_name(self, obj):
        return getattr(obj.user, 'full_name', None)

    def create(self, validated_data):
        email = validated_data.pop('email')
        user, _ = User.objects.get_or_create(email=email)
        subscription = SubscibeUser.objects.create(user=user, **validated_data)
        return subscription
