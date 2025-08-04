import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .models import Message, ProjectRoom
class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_id = self.scope['url_route']['kwargs']['room_id']
        self.room_group_name = f'chat_{self.room_id}'

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
    async def receive(self, text_data):
        data = json.loads(text_data)
        text = data.get('message')
        if text:
             # 1) Fetch the room instance
            room = await database_sync_to_async(
                ProjectRoom.objects.get
            )(room_id=self.room_id)

            # 2) Save the message in the DB
            msg = await database_sync_to_async(
                Message.objects.create
            )(room=room, sender=self.scope["user"], text=text)

            # 2) Broadcast to group
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "chat.message",
                    "message_data": {
                        "type":     "text_message",
                        "message":  msg.text,
                        "username": msg.sender.username,
                        "timestamp": msg.timestamp.isoformat(),
                    },
                },
            )
    # This is called by group_send(type="chat.message", ...)
    async def chat_message(self, event):
        # event['message_data'] is exactly what your view built
        message_data = event['message_data']

        # (Optional) inspect in your console:
        # print("WS → sending to client:", message_data)

        # forward the entire structure to the JS client
        await self.send(text_data=json.dumps(message_data))
    
    async def chat_cleared(self, event):
        # unchanged
        await self.send(text_data=json.dumps({
            'type': 'clear_chat_signal',
            'cleared_by': event['cleared_by']
        }))

# consumers.py
import base64
from channels.generic.websocket import AsyncJsonWebsocketConsumer

class FileConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.room_id    = self.scope['url_route']['kwargs']['room_id']
        self.group_name = f"chat_{self.room_id}_files"
        # Join the “files” group
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        # Leave the group
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content):
        """
        Expect incoming content of the form:
          { type:'file', filename, mimeType, data: <Base64 string> }
        """
        # Simply broadcast it to everyone in the files-group
        await self.channel_layer.group_send(
            self.group_name,
            {
                'type':     'file_message',   # will call self.file_message
                'username': self.scope["user"].username,
                'filename': content['filename'],
                'mimeType': content['mimeType'],
                'data':     content['data'],  # Base64 payload
                'timestamp': content.get('timestamp'),
            }
        )

    async def file_message(self, event):
        """
        This is invoked when group_send(..., {'type':'file_message', ...})
        """
        # Send the JSON payload straight back to each WebSocket
        await self.send_json(event)
