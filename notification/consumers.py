import json
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from users.models import User
from users.enums import UserRole
from .models import Notification
from .serializers import NotificationSerializer

class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        """Handle the WebSocket connection for notifications"""
        await self.accept()
        user = self.scope.get("user")

        if not isinstance(user, User) or not user.is_authenticated:
            await self.send_json({"error": "Unauthorized"})
            await self.close()
            return

        self.user = user
        self.room_group_name = self.get_group_name(user)

        # Join the user to their notification group
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)

        # Send a status message to the client with userId
        await self.send_json({
            "type": "status",
            "status": "connected",
            "userId": self.user.id
        })

    async def disconnect(self, close_code):
        """Remove the user from the group on disconnect"""
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        """Handle incoming notifications"""
        message_type = content.get("type")
        if message_type == "send_notification":
            notification_data = content.get("notification")
            if not notification_data:
                await self.send_json({"error": "No notification data provided"})
                return

            # Save the notification and serialize it
            notification_data = await self.save_and_serialize_notification(notification_data)

            # Broadcast the notification to the group
            group_name = self.get_group_name(self.user)
            await self.channel_layer.group_send(
                group_name,
                {
                    "type": "send_notification",
                    "notification": notification_data,
                }
            )

    async def send_notification(self, event):
        """Send a notification to the WebSocket client"""
        notification_data = event.get("notification", {})

        # Build the display name with role label
        name = f"{self.user.first_name} {self.user.last_name}".strip() or self.user.email
        role_label = getattr(self.user, "role", "").lower()

        if role_label == UserRole.VENDOR.value:
            notification_data["full_name"] = f"Vendor: {name}"
        elif role_label == UserRole.CUSTOMER.value:
            notification_data["full_name"] = f"Customer: {name}"
        elif role_label == UserRole.ADMIN.value or self.user.is_staff:
            notification_data["full_name"] = f"Admin: {name}"
        else:
            notification_data["full_name"] = name

        await self.send_json({
            "type": "notification",
            "data": notification_data,
        })

    def get_group_name(self, user: User) -> str:
        """Determine the group name based on user role"""
        role = getattr(user, "role", "").lower()
        if role == UserRole.ADMIN.value or user.is_staff:
            return "notifications_admins"
        elif role == UserRole.VENDOR.value:
            return f"notifications_vendor_{user.id}"
        return f"notifications_user_{user.id}"

    @database_sync_to_async
    def save_and_serialize_notification(self, data: dict) -> dict:
        """Save and serialize the notification"""
        message = data.get("message", "")
        notification = Notification.objects.create(
            user=self.user,
            message=message,
            seen=data.get("seen", False),
        )
        notification = Notification.objects.select_related("user").get(id=notification.id)
        return NotificationSerializer(notification).data
