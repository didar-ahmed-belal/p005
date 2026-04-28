import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.cache import cache
from django.utils import timezone
from django.contrib.auth import get_user_model
from .models import Message, Chat
from notification.utils import create_chat_notification

User = get_user_model()

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        self.room_group_name = None

        if not self.user or not self.user.is_authenticated:
            print("User not authenticated, closing WebSocket")
            await self.close()
            return

        self.room_group_name = f"chat_{self.user.id}"

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)

        cache.set(f"user_active_{self.user.id}", True, timeout=None)
        await self.set_user_online(self.user.id, True)

        await self.accept()

        await self.send(text_data=json.dumps({
            "type": "status",
            "status": "connected",
            "userId": self.user.id
        }))

    async def disconnect(self, close_code):
        if self.room_group_name:
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

        if hasattr(self, "user") and self.user and self.user.is_authenticated:
            cache.set(f"user_active_{self.user.id}", False, timeout=None)
            await self.set_user_online(self.user.id, False)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError as e:
            await self.send(text_data=json.dumps({"error": f"Invalid JSON: {str(e)}"}))
            print("Invalid JSON received:", text_data)
            return

        receiver_id = data.get("user_id")
        message = data.get("message")
        reply_to_id = data.get("reply_to")

        if not receiver_id or not message:
            await self.send(text_data=json.dumps({"error": "user_id and message required"}))
            print("Missing user_id or message in:", data)
            return

        try:
            msg = await self.save_message(self.user.id, receiver_id, message, reply_to_id)
        except Exception as e:
            await self.send(text_data=json.dumps({"error": f"Failed to save message: {str(e)}"}))
            print(f"Error saving message: {str(e)}")
            return

        await self.send(text_data=json.dumps({
            "status": "sent",
            "message_id": msg.id,
            "sender": self.user.id,
            "receiver": receiver_id,
            "message": msg.message,
            "timestamp": str(msg.timestamp),
        }))

        await self.channel_layer.group_send(
            f"chat_{receiver_id}",
            {
                "type": "chat_message",
                "message_id": msg.id,
                "sender": self.user.id,
                "receiver": receiver_id,
                "message": msg.message,
                "timestamp": str(msg.timestamp),
            }
        )

        # Create a notification for the receiver
        try:
            receiver = await self.get_user(receiver_id)
            await create_chat_notification(receiver, msg)
        except Exception as e:
            print("Error creating notification:", e)

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            "status": "received",
            **event
        }))


    @database_sync_to_async
    def save_message(self, sender_id, receiver_id, message, reply_to_id=None):
        """Save the message to the database"""
        try:
            sender = User.objects.get(id=sender_id)
            receiver = User.objects.get(id=receiver_id)
            
            print(f"Sender retrieved: {sender.id}, Receiver retrieved: {receiver.id}")
            
        except User.DoesNotExist as e:
            print(f"Error fetching sender or receiver: {str(e)}")
            raise Exception("Sender or receiver does not exist")

        reply_to = None
        if reply_to_id:
            reply_to = Message.objects.filter(id=reply_to_id).first()
            if reply_to:
                print(f"Replying to message ID: {reply_to_id}")
            else:
                print(f"Reply message ID {reply_to_id} does not exist.")
        
        try:
            msg = Message.objects.create(
                sender=sender,
                receiver=receiver,
                message=message,
                reply_to=reply_to,
            )

            print(f"Message created with ID: {msg.id}, Message content: {msg.message}")
            
            chat1, created1 = Chat.objects.get_or_create(sender=sender, receiver=receiver)
            chat2, created2 = Chat.objects.get_or_create(sender=receiver, receiver=sender)
            
            print(f"Chat1 (sender: {sender.id}, receiver: {receiver.id}) created: {created1}")
            print(f"Chat2 (sender: {receiver.id}, receiver: {sender.id}) created: {created2}")

            return msg
        
        except Exception as e:
            print(f"Error saving message or creating chat: {str(e)}")
            raise Exception(f"Error saving message: {str(e)}")


    @database_sync_to_async
    def set_user_online(self, user_id, status: bool):
        User.objects.filter(id=user_id).update(is_online=status)

    @database_sync_to_async
    def get_user(self, user_id):
        return User.objects.get(id=user_id)