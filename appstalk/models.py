import uuid
from datetime import timedelta

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

# ------------------------------------------------------------------------------
# Subscription
# ------------------------------------------------------------------------------

class Subscription(models.Model):
    PLAN_CHOICES = [
        ('free', 'Free'),
        ('pro', 'Pro'),
        ('agency', 'Agency'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES)
    activated_at = models.DateTimeField(auto_now_add=True)

    def is_active(self):
        if self.plan == 'free':
            return timezone.now() < self.activated_at + timedelta(days=30)
        return True

    def expires_at(self):
        if self.plan == 'free':
            return self.activated_at + timedelta(days=30)
        return None

    def __str__(self):
        return f"{self.user.username}: {self.plan}"


# ------------------------------------------------------------------------------
# Chat & Rooms
# ------------------------------------------------------------------------------

class ProjectRoom(models.Model):
    room_id = models.CharField(max_length=100, unique=True)
    freelancer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='freelancer_rooms'
    )
    client_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='client_rooms'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        client = self.client_user.username if self.client_user else "No client"
        return f"{self.room_id}: {self.freelancer.username} ↔ {client}"


class Message(models.Model):
    room = models.ForeignKey(
        ProjectRoom,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='sent_messages'
    )
    text = models.TextField(blank=True, null=True)  # Allow blank text for file-only messages
    attachment1 = models.FileField(
        upload_to='chat_attachments/',
        blank=True,
        null=True
    )
    attachment2 = models.FileField(
        upload_to='chat_attachments/',
        blank=True,
        null=True
    )
    attachment = models.FileField(upload_to='chat_attachments/', blank=True, null=True)
    file_name = models.CharField(max_length=255, blank=True, null=True)
    mime_type = models.CharField(max_length=100, blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        if self.text:
            return f'Text from {self.sender.username} in Room {self.room.room_id}'
        elif self.attachment:
            return f'File from {self.sender.username} in Room {self.room.room_id}'
        return 'Empty Message'

def __str__(self):
        if self.text:
            return f'Text from {self.sender.username} in Room {self.room.room_id}'
        elif self.attachment:
            return f'File from {self.sender.username} in Room {self.room.room_id}'
        return 'Empty Message'

# ------------------------------------------------------------------------------
# File & Task Models
# ------------------------------------------------------------------------------

class File(models.Model):
    room = models.ForeignKey(
        ProjectRoom,
        on_delete=models.CASCADE,
        related_name='files'
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='uploaded_files'
    )
    file = models.FileField(upload_to='shared_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.file.name} in {self.room.room_id}"


class Task(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('done', 'Done'),
    ]

    room = models.ForeignKey(
        ProjectRoom,
        on_delete=models.CASCADE,
        related_name='tasks'
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_tasks'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title}"


# ------------------------------------------------------------------------------
# Client Invitation Flow
# ------------------------------------------------------------------------------

class ClientInvitation(models.Model):
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    inviting_freelancer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='sent_invitations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by_client = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='accepted_invitations'
    )

    def is_valid(self):
        return self.expires_at > timezone.now() and self.accepted_at is None

    def save(self, *args, **kwargs):
        if not self.pk and not self.expires_at:
            self.expires_at = timezone.now() + timedelta(days=7)
        super().save(*args, **kwargs)

    def __str__(self):
        status = "Valid" if self.is_valid() else ("Accepted" if self.accepted_at else "Expired")
        return f"Invitation from {self.inviting_freelancer.username} ({status}) - {self.token}"

from django.contrib.auth.models import User

class IntegrationLabsConfig(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    api_key = models.CharField(max_length=255)

    def __str__(self):
        return f"{self.user.username}'s API Key"
