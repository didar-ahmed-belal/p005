from django.shortcuts import render
from .models import FilterByType, FilterOption
from rest_framework import generics
from rest_framework import filters as drf_filters
from django_filters.rest_framework import DjangoFilterBackend
from .serializers import FilterByTypeSerializer, FilterOptionSerializer
from flassdeals.views import IsAdmin
from rest_framework.response import Response
from rest_framework import status

# Create your views here.


class FilterByTypeListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdmin]
    queryset = FilterByType.objects.all()
    serializer_class = FilterByTypeSerializer
    filter_backends = [DjangoFilterBackend, drf_filters.SearchFilter, drf_filters.OrderingFilter]
    ordering_fields = ['name', 'filter_type']
    search_fields = ['name']
    filterset_fields = ['filter_type']

    def get_queryset(self):
        qs = super().get_queryset()
        cat_param = self.request.query_params.get('categories') or self.request.query_params.get('category')
        if not cat_param:
            return qs

        try:
            ids = [int(x) for x in cat_param.split(',') if x.strip()]
        except ValueError:
            return qs.none()

        return qs.filter(categories__in=ids).distinct()

    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)


class FilterByTypeListView(generics.ListAPIView):
    queryset = FilterByType.objects.all()
    serializer_class = FilterByTypeSerializer
    filter_backends = [DjangoFilterBackend, drf_filters.SearchFilter, drf_filters.OrderingFilter]
    ordering_fields = ['name', 'filter_type']
    search_fields = ['name']
    filterset_fields = ['filter_type']

    def get_queryset(self):
        qs = super().get_queryset()
        cat_param = self.request.query_params.get('categories') or self.request.query_params.get('category')
        if not cat_param:
            return qs

        try:
            ids = [int(x) for x in cat_param.split(',') if x.strip()]
        except ValueError:
            return qs.none()

        return qs.filter(categories__in=ids).distinct()

class FilterOptionRetrieveUpdateView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAdmin]
    queryset = FilterOption.objects.all()
    serializer_class = FilterOptionSerializer
    lookup_field = 'pk'



class FilterByDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = FilterByType.objects.all()
    serializer_class = FilterByTypeSerializer
    lookup_field = 'pk'












class FilterOptionListCreateView(generics.ListCreateAPIView):
    def create(self, request, *args, **kwargs):
        filter_by_type = request.data.get('filter_by_type')
        value = request.data.get('value')
        existing = self.get_queryset().filter(filter_by_type=filter_by_type, value=value).first()
        if existing:
            serializer = self.get_serializer(existing)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return super().create(request, *args, **kwargs)
    permission_classes = [IsAdmin]
    queryset = FilterOption.objects.all()
    serializer_class = FilterOptionSerializer
    filter_backends = [DjangoFilterBackend, drf_filters.SearchFilter, drf_filters.OrderingFilter]
    ordering_fields = ['value']
    search_fields = ['value']
    filterset_fields = ['filter_by_type']



class FilterOptionListView(generics.ListAPIView):
    queryset = FilterOption.objects.all()
    serializer_class = FilterOptionSerializer
    filter_backends = [DjangoFilterBackend, drf_filters.SearchFilter, drf_filters.OrderingFilter]
    ordering_fields = ['value']
    search_fields = ['value']
    filterset_fields = ['filter_by_type']



class FilterByTypeRetrieveUpdateView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAdmin]
    queryset = FilterByType.objects.all()
    serializer_class = FilterByTypeSerializer
    lookup_field = 'pk'

class FilterOptionDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = FilterOption.objects.all()
    serializer_class = FilterOptionSerializer
    lookup_field = 'pk'
