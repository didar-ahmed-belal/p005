from .models import FlassDeal
from django.utils import timezone
from .serializers import FlassDealSerializer
from rest_framework import generics
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from users.enums import UserRole
from rest_framework.permissions import BasePermission

# Create your views here.

class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            (getattr(request.user, "role", None) == UserRole.ADMIN.value or request.user.is_staff)
        )
    


class FlassDealListCreateView(generics.CreateAPIView):
    permission_classes = [IsAdmin]
    queryset = FlassDeal.objects.all()
    serializer_class = FlassDealSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if FlassDeal.objects.filter(product=serializer.validated_data.get('product')).exists():
            return Response(
                {"detail": "Flass deal already exists for this product."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)



class FlassDealRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = FlassDeal.objects.all()
    serializer_class = FlassDealSerializer



class FlassDealsByProductView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = FlassDealSerializer

    def get_queryset(self):
        now = timezone.now()
        return FlassDeal.objects.filter(
            start_date__lte=now,
            end_date__gt=now,
            is_active=True,
            stock_count__gt=0
        )




