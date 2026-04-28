from .models import FilterByType, FilterOption
from rest_framework import serializers
from common.models import Category

class BasicCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'parent', 'slug', 'image']


class FilterOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = FilterOption
        fields = ['id', 'filter_by_type', 'value', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']



class FilterByTypeSerializer(serializers.ModelSerializer):
    categories = BasicCategorySerializer(many=True, read_only=True)
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.all(),
        source='categories',
        write_only=True,
        required=False
    )
    options = FilterOptionSerializer(many=True, read_only=True)

    class Meta:
        model = FilterByType
        fields = ['id', 'name', 'filter_type', 'categories', 'category_ids', 'options', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']