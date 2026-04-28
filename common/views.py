# common/views.py
from rest_framework import viewsets, permissions, filters, status
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError as DRFValidationError
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny


from common.models import Category, Tag, SEO, SavedProduct,SubscibeUser
from common.serializers import (
    CategorySerializer, TagSerializer, SEOSerializer,
    SavedProductSerializer, SubscibeUserSerializer
)

from orders.models import Order

from common.serializers import OrderListSerializer
from rest_framework.permissions import BasePermission
from users.enums import UserRole
from rest_framework import viewsets, permissions, filters
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.pagination import PageNumberPagination
import logging
from common.models import Banner, Wishlist
from common.serializers import BannerSerializer, WishlistSerializer
from common.permissions import IsAdminOrReadOnly
from django.conf import settings
import os
from rest_framework import generics
from django.db.models import Count

logger = logging.getLogger(__name__)


class IsVendor(BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == UserRole.VENDOR.value



# -------------------
# Permissions
# -------------------
class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)


class IsVendorOrAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        return user and user.is_authenticated and (user.is_staff or getattr(user, "role", None) == "vendor")


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(obj, 'vendor', None) == request.user or getattr(obj, 'user', None) == request.user


# -------------------
# Category
# -------------------

from django.utils.text import slugify
import uuid

class IsAdminOrVendor(permissions.BasePermission):

    def has_permission(self, request, view):
        # Read-only actions are allowed for everyone
        if view.action in ['list', 'retrieve']:
            return True
        # Only staff/admin or vendor can create/update/delete
        user = request.user
        return user.is_authenticated and (user.is_staff or getattr(user, 'role', None) in ['vendor', 'admin'])





class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrVendor]  
    pagination_class = None  
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['name']

    def get_queryset(self):
        if self.action in ['retrieve', 'update', 'partial_update', 'destroy']:
            pk = self.kwargs.get('pk')
            return Category.objects.filter(pk=pk)
        show_all = self.request.query_params.get('show_all', 'false').lower() == 'true'
        if show_all:
            return Category.objects.all()
        return Category.objects.filter(parent__isnull=True)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        count = queryset.count()
        return Response({
            "count": count,
            "previous": None,
            "results": serializer.data
        })

    def perform_create(self, serializer):
        serializer.save()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context









# -------------------
# Tag
# -------------------
class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [IsVendorOrAdminOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['name']

    def create(self, request, *args, **kwargs):
        """
        If tag with same name exists (case-insensitive), reuse it.
        Else create new.
        """
        name = (request.data.get('name') or "").strip()
        if not name:
            raise DRFValidationError({"name": "This field is required."})

        tag = Tag.objects.filter(name__iexact=name).first()
        if tag:
            serializer = self.get_serializer(tag)
            return Response(serializer.data, status=status.HTTP_200_OK)

        serializer = self.get_serializer(data={"name": name})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


# -------------------
# SEO
# -------------------
class SEOViewSet(viewsets.ModelViewSet):
    queryset = SEO.objects.all()
    serializer_class = SEOSerializer
    permission_classes = [IsVendorOrAdminOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'meta_description']
    ordering_fields = ['id']

    def create(self, request, *args, **kwargs):

        title = (request.data.get('title') or "").strip()
        if not title:
            raise DRFValidationError({"title": "This field is required."})

        seo = SEO.objects.filter(title__iexact=title).first()
        if seo:
            serializer = self.get_serializer(seo)
            return Response(serializer.data, status=status.HTTP_200_OK)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)



class SavedProductViewSet(viewsets.ModelViewSet):
    serializer_class = SavedProductSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return SavedProduct.objects.none()
        return SavedProduct.objects.filter(vendor=self.request.user)

    def perform_create(self, serializer):
        if getattr(self.request.user, "role", None) != "vendor":
            raise PermissionDenied("Only vendors can save products.")
        serializer.save(vendor=self.request.user)

    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)





class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100



class OrderManagementViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderListSerializer
    # Disable DRF pagination but keep the paginated-style response structure
    pagination_class = None

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = [
        'order_id',
        'customer__first_name',
        'customer__last_name',
        'vendor__first_name',
        'vendor__last_name'
    ]
    filterset_fields = ['payment_status', 'order_status']

    def get_queryset(self):
        user = self.request.user
        if getattr(self, 'swagger_fake_view', False) or not user.is_authenticated:
            return Order.objects.none()

        print("role", getattr(user, "role", None))

        # Admin sees all orders
        if getattr(user, 'role', None) == UserRole.ADMIN.value or getattr(user, 'is_staff', False):
            queryset = Order.objects.all()
        # Vendor sees only orders containing their products
        elif getattr(user, 'role', None) == UserRole.VENDOR.value:
            queryset = Order.objects.filter(items__product__vendor=user).distinct()
        # Customer sees only their own orders
        elif getattr(user, 'role', None) == UserRole.CUSTOMER.value:
            queryset = Order.objects.filter(customer=user)
        else:
            return Order.objects.none()

        # Date range filter
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            queryset = queryset.filter(order_date__date__range=[start_date, end_date])

        # Payment status filter
        payment_status = self.request.query_params.get('payment_status')
        if payment_status:
            if payment_status.lower() == 'none':
                queryset = queryset.filter(payment_status__isnull=True)
            elif payment_status.lower() != 'all':
                queryset = queryset.filter(payment_status__iexact=payment_status)

        return queryset.order_by('-order_date')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            "count": queryset.count(),
            "previous": None,
            "next": None,
            "results": serializer.data
        })




# views.py
class BannerViewSet(viewsets.ModelViewSet):
    queryset = Banner.objects.all()
    serializer_class = BannerSerializer
    permission_classes = [IsAdminOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'subtitle', 'alt_text', 'description']
    ordering_fields = ['created_at', 'updated_at', 'position']
    ordering = ['-created_at']

    def get_queryset(self):
        queryset = super().get_queryset()
        is_active = self.request.query_params.get('is_active')

        if is_active is not None:
            # Convert string to bool safely
            if is_active.lower() in ["true", "1", "yes"]:
                queryset = queryset.filter(is_active=True)
            elif is_active.lower() in ["false", "0", "no"]:
                queryset = queryset.filter(is_active=False)

        return queryset

    def perform_create(self, serializer):
        # Ensure uploads directory exists and is writable before saving
        media_root = getattr(settings, 'MEDIA_ROOT', None)
        if media_root:
            uploads_dir = os.path.join(media_root, 'uploads')
            try:
                os.makedirs(uploads_dir, exist_ok=True)
            except PermissionError as e:
                logger.exception("Cannot create uploads directory %s", uploads_dir)
                # Provide a clear API error informing the operator to fix filesystem permissions
                raise DRFValidationError({
                    "detail": f"Server cannot create uploads directory '{uploads_dir}'. Please ensure the process has write permission or create the directory and set correct ownership/permissions."
                })

        try:
            serializer.save()
        except PermissionError as e:
            logger.exception("Permission denied while saving banner image: %s", e)
            raise DRFValidationError({
                "detail": "Permission denied while saving uploaded file. Please check media directory permissions on the server."
            })

    def perform_update(self, serializer):
        # same safety as create
        media_root = getattr(settings, 'MEDIA_ROOT', None)
        if media_root:
            uploads_dir = os.path.join(media_root, 'uploads')
            try:
                os.makedirs(uploads_dir, exist_ok=True)
            except PermissionError as e:
                logger.exception("Cannot create uploads directory %s", uploads_dir)
                raise DRFValidationError({
                    "detail": f"Server cannot create uploads directory '{uploads_dir}'. Please ensure the process has write permission or create the directory and set correct ownership/permissions."
                })

        try:
            serializer.save()
        except PermissionError as e:
            logger.exception("Permission denied while updating banner image: %s", e)
            raise DRFValidationError({
                "detail": "Permission denied while saving uploaded file. Please check media directory permissions on the server."
            })





class WishlistViewSet(viewsets.ModelViewSet):
    serializer_class = WishlistSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return Wishlist.objects.none()
        return Wishlist.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        if getattr(self.request.user, "role", None) != "customer":
            raise PermissionDenied("Only customers can add to wishlist.")
        serializer.save(user=self.request.user)




class PerentCategoryViewSet(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return Category.objects.filter(parent__isnull=True)



class SubCategoryViewSet(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        parent_id = self.request.query_params.get('parent_id')
        if parent_id:
            return Category.objects.filter(parent__id=parent_id)
        return Category.objects.filter(parent__isnull=False)



class ChildCategoryViewSet(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        last_level_categories = Category.objects.annotate(children_count=Count('children')).filter(children_count=0)
        parent_ids = last_level_categories.values_list('parent_id', flat=True)
        return Category.objects.filter(id__in=parent_ids)





class SubscibeUserViewSet(generics.CreateAPIView):
    queryset = SubscibeUser.objects.all()
    serializer_class = SubscibeUserSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response({
            "message": "Subscription successful.",
            "data": serializer.data
        }, status=status.HTTP_201_CREATED)
    





# class CategorySpecificationViewSet(generics.ListAPIView):
