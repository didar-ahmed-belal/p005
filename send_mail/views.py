# views.py
from rest_framework import viewsets, permissions
from send_mail.models import EmailRecord
from send_mail.serializers import EmailRecordSerializer

class EmailRecordViewSet(viewsets.ModelViewSet):
    queryset = EmailRecord.objects.all()
    serializer_class = EmailRecordSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        if self.request.user.is_anonymous:
            return EmailRecord.objects.none()
        
        if self.request.user.role == 'Admin':
            return EmailRecord.objects.all().order_by('-created_at')
     
    

