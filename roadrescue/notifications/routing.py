from django.urls import re_path
from .consumers import SOSConsumer

websocket_urlpatterns = [
    re_path(r'^ws/sos/$', SOSConsumer.as_asgi()),
]
