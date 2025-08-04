import os

# 1) Point at your settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'saas.settings')

# 2) Import and initialize Django (loads INSTALLED_APPS, models, etc.)
from django.core.asgi import get_asgi_application
django_asgi_app = get_asgi_application()

# 3) Now it’s safe to import Channels pieces
from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter

import appstalk.routing  # <-- your routing.py can now import django without errors

# 4) Expose the ASGI application
application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AuthMiddlewareStack(
        URLRouter(appstalk.routing.websocket_urlpatterns)
    ),
})
