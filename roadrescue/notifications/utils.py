"""
Helper functions to push messages to WebSocket groups via the channel layer.
These are synchronous wrappers (safe to call from Django views/tasks).
"""
import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def _send_group(group_name: str, message: dict):
    try:
        layer = get_channel_layer()
        async_to_sync(layer.group_send)(group_name, message)
    except Exception as e:
        logger.error('WS group_send failed [%s]: %s', group_name, e)


def notify_user(user_id: int, payload: dict):
    """Send a message to a specific user's personal group."""
    _send_group(f'user_{user_id}', {
        'type': 'sos_status',
        'data': payload,
    })


def notify_mechanic_sos(mechanic_profile, sos, distance_km: float):
    """Broadcast a NEW_SOS alert to a specific mechanic's personal group."""
    payload = {
        'sos_id': sos.pk,
        'breakdown_type': sos.breakdown_type,
        'vehicle_type': sos.vehicle_type,
        'latitude': str(sos.latitude),
        'longitude': str(sos.longitude),
        'address_text': sos.address_text,
        'distance_km': round(distance_km, 2),
        'is_highway': sos.is_highway,
        'highway_name': sos.highway_name,
        'user_name': sos.user.full_name,
        'user_phone': sos.user.phone,
        'description': sos.description,
    }
    _send_group(f'user_{mechanic_profile.user_id}', {
        'type': 'new_sos',
        'data': payload,
    })
    logger.info('Notified mechanic %s about SOS #%s', mechanic_profile.user_id, sos.pk)


def broadcast_sos_to_city(city: str, sos, distance_km: float = 0):
    """Broadcast a NEW_SOS alert to all mechanics in a city group."""
    city_group = f'mechanics_{city.lower().replace(" ", "_")}'
    payload = {
        'sos_id': sos.pk,
        'breakdown_type': sos.breakdown_type,
        'vehicle_type': sos.vehicle_type,
        'address_text': sos.address_text,
        'distance_km': distance_km,
        'is_highway': sos.is_highway,
    }
    _send_group(city_group, {
        'type': 'new_sos',
        'data': payload,
    })
