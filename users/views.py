from rest_framework import generics, permissions, status, filters, viewsets
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.parsers import MultiPartParser, FormParser
import random, string
from users.enums import UserRole
from users.serializers import (
    UserSignupSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
    UserLoginResponseSerializer,
    SellerApplicationSerializer,
    VendorListSerializer,
    CustomerListSerializer,
    CustomerDetailSerializer,
    UserLoginSerializer,
    OTPSerializer,
    VerifyOTPSerializer,
    ChangePasswordSerializer,
    SetNewPasswordSerializer, 
    BulkUserActionSerializer,
    BulkSellerAppActionSerializer,
)
from users.models import User, SellerApplication
from users.enums import SellerApplicationStatus
from .firebase_auth import authenticate_firebase_user
from drf_yasg.utils import swagger_auto_schema
from rest_framework.permissions import AllowAny
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.core.mail import send_mail
from datetime import timedelta
from django.conf import settings






class UserProfileView(generics.RetrieveAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user



class UserListView(viewsets.ModelViewSet):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = User.objects.all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'first_name', 'last_name']
    ordering_fields = ['email', 'first_name', 'last_name', 'role']

    def get_queryset(self):
        queryset = super().get_queryset()
        role = self.request.query_params.get('role')
        if role in ['vendor', 'customer', 'admin']:
            queryset = queryset.filter(role=role)
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page else queryset, many=True)
        return self.get_paginated_response({
            "total_users": queryset.count(),
            "users": serializer.data
        }) if page else Response({
            "total_users": queryset.count(),
            "users": serializer.data
        })






class UnifiedLoginView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    
    serializer_class = UserLoginSerializer  

    @swagger_auto_schema(
        request_body=UserLoginSerializer,
        responses={200: UserLoginResponseSerializer}
    )
    def post(self, request, *args, **kwargs):
        id_token = request.data.get("id_token")
        if id_token:
            user = authenticate_firebase_user(id_token)
            if not user:
                return Response({"detail": "Invalid Firebase token."}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            serializer = UserLoginSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            user = authenticate(
                request,
                email=serializer.validated_data['email'],
                password=serializer.validated_data['password']
            )
            if not user:
                return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_active:
            return Response({"detail": "User account is disabled."}, status=status.HTTP_403_FORBIDDEN)

        refresh = RefreshToken.for_user(user)

        response_data = {
            "user": user,  
            "access_token": str(refresh.access_token),
            "refresh_token": str(refresh),
        }

        return Response(UserLoginResponseSerializer(response_data).data)




class CustomerSignupView(generics.CreateAPIView):
    serializer_class = UserSignupSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        signup_serializer = self.get_serializer(data=request.data)
        signup_serializer.is_valid(raise_exception=True)
        user = signup_serializer.save(role="customer")
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'access_token': str(refresh.access_token),
            'refresh_token': str(refresh),
        }, status=status.HTTP_201_CREATED)



class SellerApplicationView(generics.CreateAPIView):
    serializer_class = SellerApplicationSerializer
    permission_classes = [AllowAny]  
    parser_classes = [MultiPartParser, FormParser]

    def create(self, request, *args, **kwargs):
        email = request.data.get('email')
        if not email:
            return Response({"detail": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        if request.user.is_authenticated:

            try:
                user_email = getattr(request.user, 'email', None)
            except Exception:
                user_email = None

            if request.user.role == UserRole.VENDOR.value and user_email and user_email.lower() == email.lower():
                return Response({"detail": "You are already a seller."}, status=status.HTTP_400_BAD_REQUEST)

            if SellerApplication.objects.filter(user=request.user, status=SellerApplicationStatus.PENDING.value).exists():
                return Response({"detail": "You already have a pending application."}, status=status.HTTP_400_BAD_REQUEST)

        if SellerApplication.objects.filter(email=email).exists():
            return Response({"detail": "An application already exists for this email."}, 
                          status=status.HTTP_400_BAD_REQUEST)

        try:
            existing_user = User.objects.get(email=email)
            if existing_user.role == UserRole.VENDOR.value:
                return Response({"detail": "This email already belongs to a vendor account."}, 
                              status=status.HTTP_400_BAD_REQUEST)
                
        except User.DoesNotExist:
            pass

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)





class SellerApplicationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SellerApplication.objects.all()
    serializer_class = SellerApplicationSerializer
    permission_classes = [permissions.IsAdminUser] 
    # Keep response shape same as paginated responses even when pagination is disabled
    pagination_class = None


    @action(detail=False, methods=['post'], url_path='bulk-update-status', permission_classes=[permissions.IsAdminUser])
    def bulk_update_status(self, request):
        serializer = BulkSellerAppActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        app_ids = serializer.validated_data['application_ids']
        new_status = serializer.validated_data['status']
        updated = SellerApplication.objects.filter(id__in=app_ids).update(status=new_status)
        return Response({'updated_count': updated, 'new_status': new_status}, status=status.HTTP_200_OK)


    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        application = self.get_object()

        if application.status == SellerApplicationStatus.APPROVED.value:
            return Response({"detail": "Application already approved."}, status=status.HTTP_400_BAD_REQUEST)

        application.status = SellerApplicationStatus.APPROVED.value
        application.verification_code = ''.join(
            random.choices(string.ascii_uppercase + string.digits, k=6)
        )
        application.user.role = "vendor"

        # Generate 8-digit password
        new_password = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
        application.user.set_password(new_password)
        application.user.save()
        application.save()

        # Send email with the new password
        email_subject = "Your Vendor Account Approved"
        email_body = f"""
        Hello {application.user.first_name} {application.user.last_name},

        Your seller application has been approved! Your account is now a vendor.

        Email: {application.user.email}
        Temporary Password: {new_password}

        Please log in and change your password after your first login for security purposes.

        Best regards,
        Admin Team
        """
        try:
            send_mail(
                subject=email_subject,
                message=email_body,
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[application.user.email],
                fail_silently=False,
            )
        except Exception as e:
            print(f"Error sending approval email: {str(e)}")

        return Response({
            "detail": "Application approved successfully.",
            "verification_code": application.verification_code,
            "user_role": application.user.role
        }, status=status.HTTP_200_OK)




    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        application = self.get_object()

        if application.status != SellerApplicationStatus.PENDING.value:
            return Response({"detail": "Only pending applications can be cancelled."}, status=status.HTTP_400_BAD_REQUEST)

        application.status = SellerApplicationStatus.REJECTED.value
        application.save()

        return Response({
            "detail": "Application cancelled successfully."
        }, status=status.HTTP_200_OK)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            "count": queryset.count(),
            "previous": None,
            "next": None,
            "results": serializer.data
        })






class UserProfileUpdateView(generics.UpdateAPIView):
    serializer_class = UserProfileUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user




class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'first_name', 'last_name']
    ordering_fields = ['email', 'first_name', 'last_name', 'role']
    ordering = ['email']
    lookup_field = 'id' 

    @action(detail=False, methods=['post'], url_path='bulk-delete', permission_classes=[permissions.IsAdminUser])
    def bulk_delete(self, request):
        serializer = BulkUserActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_ids = serializer.validated_data['user_ids']
        deleted, _ = User.objects.filter(id__in=user_ids).delete()
        return Response({'deleted_count': deleted}, status=status.HTTP_200_OK)




class CustomerListViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.filter(role=UserRole.CUSTOMER.value).order_by("-created_at")
    permission_classes = [permissions.IsAdminUser]
    # Keep response shape same as paginated responses even when pagination is disabled
    pagination_class = None
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["first_name", "last_name", "email"]
    filterset_fields = ["role"]
    ordering_fields = ["created_at", "last_login"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CustomerDetailSerializer
        return CustomerListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            "count": queryset.count(),
            "previous": None,
            "next": None,
            "results": serializer.data
        })




class VendorListViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.filter(role=UserRole.VENDOR.value).order_by("-created_at")
    serializer_class = VendorListSerializer
    permission_classes = [permissions.IsAdminUser]
    # Keep response shape same as paginated responses even when pagination is disabled
    pagination_class = None

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    ordering_fields = ['email', 'first_name', 'last_name', 'role',"created_at"]
    filterset_fields = ["role"]

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            "count": queryset.count(),
            "previous": None,
            "next": None,
            "results": serializer.data
        })





class SendPasswordResetOTPView(GenericAPIView):
    serializer_class = OTPSerializer
    permission_classes = [AllowAny]
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        try:
            user = User.objects.get(email=email)
            # if not user.is_verified:
            #     return Response({'error': 'User is not verified. Cannot send reset OTP.'}, status=400)
            now = timezone.now()
            if not user.otp_request_reset_time or now > user.otp_request_reset_time + timedelta(hours=1):
                user.otp_request_count = 0
                user.otp_request_reset_time = now
            if user.otp_request_count >= 5:
                return Response({'error': 'Too many OTP requests.', 'detail': 'Try again after 1 hour.'},
                                status=status.HTTP_429_TOO_MANY_REQUESTS)
            otp = str(random.randint(100000, 999999))
            user.otp = otp
            user.otp_created_at = now
            user.otp_request_count += 1
            user.reset_password = False  
            user.save(update_fields=['otp', 'otp_created_at', 'otp_request_count', 'otp_request_reset_time', 'reset_password'])
            send_mail(
                subject='Reset Your Password',
                message=f'Your OTP to reset your password is {otp}',
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[email],
                fail_silently=False
            )
            return Response({'message': 'Password reset OTP sent successfully', 'email': email}, status=200)
        except User.DoesNotExist:
            return Response({'error': 'User not found'}, status=404)




class VerifyPasswordResetOTPView(GenericAPIView):
    serializer_class = VerifyOTPSerializer
    permission_classes = [AllowAny]
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        otp = serializer.validated_data['otp']
        try:
            user = User.objects.get(email=email, otp=otp)
            # if not user.is_verified:
            #     return Response({'error': 'User is not verified'}, status=400)

            if not user.otp_created_at or timezone.now() > user.otp_created_at + timedelta(minutes=1):
                return Response({'error': 'OTP has expired'}, status=400)
            user.otp = ''
            user.otp_created_at = None
            user.reset_password = True
            user.save(update_fields=['otp', 'otp_created_at', 'reset_password'])
            return Response({'message': 'OTP verified. You can now reset your password.', 'email': email}, status=200)
        except User.DoesNotExist:
            return Response({'error': 'Invalid OTP or email'}, status=400)









class ChangePasswordView(GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={'request': request}) 
        serializer.is_valid(raise_exception=True)
        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']
        user = request.user

        if not user.check_password(old_password):
            return Response(
                {'error': 'Old password is incorrect', 'detail': 'The old password you provided does not match your current password.'},
                status=status.HTTP_400_BAD_REQUEST
            )
 
        user.set_password(new_password)
        user.save(update_fields=["password"])
        full_name = f"{user.first_name} {user.last_name}".strip()
        return Response(
            {'message': 'Password changed successfully', 'full_name': full_name},
            status=status.HTTP_200_OK
        )




class SetNewPasswordView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = SetNewPasswordSerializer
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        new_password = serializer.validated_data['new_password']
        try:
            user = User.objects.get(email=email)

            if not user.reset_password:
                return Response(
                    {'error': 'Forbidden', 'detail': 'OTP verification required before resetting password.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            user.set_password(new_password)
            user.reset_password = False
            user.save(update_fields=['password', 'reset_password'])
            return Response(
                {'message': 'Password reset successful.'},
                status=status.HTTP_200_OK
            )
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found', 'detail': 'No user registered with this email address.'},
                status=status.HTTP_404_NOT_FOUND
            )
        





class AdminCreateVendorCreateView(generics.CreateAPIView):
    serializer_class = SellerApplicationSerializer
    permission_classes = [permissions.IsAdminUser]
    parser_classes = (MultiPartParser, FormParser)

    def create(self, request, *args, **kwargs):
        try:
            # Get email from various possible sources
            email = (
                request.data.get('email') or 
                request.query_params.get('email') or 
                request.data.get('contact_email') or 
                request.data.get('business_email')
            )
            if not email:
                return Response({'detail': 'Email is required.'}, status=status.HTTP_400_BAD_REQUEST)

            # Get the files from request.FILES
            files_data = {}
            for field in ['nid_front', 'nid_back', 'taxpayer_doc', 'trade_register_doc']:
                if field in request.FILES:
                    files_data[field] = request.FILES[field]

            # Combine form data and files
            data = dict(request.data.dict() if hasattr(request.data, 'dict') else request.data)
            data.update(files_data)
            data['email'] = email

            # First validate the serializer to check for any validation errors
            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)

            # After validation passes, get or create the user
            first_name = request.data.get('first_name', '')
            last_name = request.data.get('last_name', '')

            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    'first_name': first_name,
                    'last_name': last_name,
                    'role': UserRole.VENDOR.value
                }
            )

            # Remove 'user' from validated_data if present
            validated_data = dict(serializer.validated_data)
            validated_data.pop('user', None)
            validated_data.pop('email', None)

            seller_app = SellerApplication.objects.create(
                user=user,
                email=email,
                status=SellerApplicationStatus.APPROVED.value,
                **validated_data
            )

            # Ensure user is set as vendor
            if user.role != UserRole.VENDOR.value:
                user.role = UserRole.VENDOR.value
                user.save(update_fields=['role'])

            # Generate 8-digit default password
            default_password = ''.join(random.choices(string.digits + string.ascii_letters, k=8))
            user.set_password(default_password)
            user.save(update_fields=['password'])

            # Send email with default password
            email_subject = "Your Vendor Account Password"
            email_body = f"""
            Hello {user.first_name} {user.last_name},

            Your vendor account has been created successfully. Please use the following credentials to log in:

            Email: {email}
            Default Password: {default_password}

            Please change your password after your first login for security purposes.

            Best regards,
            Admin Team
            """
            try:
                send_mail(
                    subject=email_subject,
                    message=email_body,
                    from_email=settings.EMAIL_HOST_USER,
                    recipient_list=[email],
                    fail_silently=False,
                )
            except Exception as e:
                print(f"Error sending email: {str(e)}")

            return Response({
                'seller_application': self.get_serializer(seller_app).data,
                'detail': 'Vendor account created successfully. Default password has been sent to the vendor\'s email.'
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                'detail': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        


