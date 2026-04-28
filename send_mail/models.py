# models.py
from django.db import models
from users.models import BaseModel

class EmailRecord(BaseModel):
    name = models.CharField(max_length=100, null=True, blank=True)
    email = models.EmailField()
    subject = models.CharField(max_length=255)
    body = models.TextField()
    cell = models.CharField(max_length=20, null=True, blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)
    degination = models.CharField(max_length=255, null=True, blank=True) 

    def __str__(self):
        return f"Support Email from {self.email} - {self.subject}"
