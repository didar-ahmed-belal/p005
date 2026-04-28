# serializers.py
from rest_framework import serializers
from django.core.mail import send_mail
from django.conf import settings
from send_mail.models import EmailRecord
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage



class EmailRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailRecord
        fields = ("id", "name", "email", "cell", "subject", "body", "degination", "sent_at")
        read_only_fields = ("id", "sent_at")

    def create(self, validated_data):
        name = validated_data.get("name", "N/A")
        user_email = validated_data["email"]
        cell = validated_data.get("cell", "N/A")
        subject = validated_data["subject"]
        body = validated_data["body"]
        degination = validated_data.get("degination", "N/A")

        # Compose message
        full_message = (
            f"Support request received:\n\n"
            f"Name: {name}\n"
            f"Email: {user_email}\n"
            f"Phone/Cell: {cell}\n"
            f"Subject: {subject}\n"
            f"Message:\n{body}"
            f"\n\nDegination: {degination}"
        )

        try:
            email = EmailMessage(
                subject=subject,
                body=full_message,
                from_email=settings.EMAIL_HOST_USER,
                to=[settings.EMAIL_HOST_USER],
                reply_to=[user_email],  
            )
            email.send(fail_silently=False)
        except Exception as e:
            raise ValidationError(f"Failed to send email: {str(e)}")

        return EmailRecord.objects.create(**validated_data)
