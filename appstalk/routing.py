from django.urls import re_path
from .consumers import ChatConsumer, FileConsumer

websocket_urlpatterns = [
    # ws://<host>/ws/chat/<room_id>/
    re_path(r'ws/chat/(?P<room_id>\w{8})/$', ChatConsumer.as_asgi()),
    re_path(r'ws/chat/(?P<room_id>\w+)/file/$', FileConsumer.as_asgi()),
]
