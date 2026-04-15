import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async

logger = logging.getLogger(__name__)


class SOSConsumer(AsyncWebsocketConsumer):
    """
    Single WebSocket consumer for drivers and mechanics.

    Groups joined:
      - user_{id}          → personal messages (both roles)
      - mechanics_{city}   → broadcast new SOS alerts to mechanics in a city
    """

    async def connect(self):
        user = self.scope.get('user')
        if user is None or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.user = user
        self.personal_group = f'user_{user.pk}'
        await self.channel_layer.group_add(self.personal_group, self.channel_name)

        # If mechanic, also join city group
        if user.role == 'MECHANIC':
            city = await self._get_mechanic_city()
            if city:
                self.city_group = f'mechanics_{city.lower().replace(" ", "_")}'
                await self.channel_layer.group_add(self.city_group, self.channel_name)

        await self.accept()
        await self.send(text_data=json.dumps({
            'type': 'CONNECTED',
            'message': 'WebSocket connected.',
            'user_id': user.pk,
            'role': user.role,
        }))
        logger.info('WS connected: user %s (%s)', user.pk, user.role)

    async def disconnect(self, code):
        if hasattr(self, 'personal_group'):
            await self.channel_layer.group_discard(self.personal_group, self.channel_name)
        if hasattr(self, 'city_group'):
            await self.channel_layer.group_discard(self.city_group, self.channel_name)
        user_pk = getattr(getattr(self, 'user', None), 'pk', '?')
        logger.info('WS disconnected: user %s', user_pk)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or '{}')
        except json.JSONDecodeError:
            return

        msg_type = data.get('type')
        if msg_type == 'LOCATION_UPDATE':
            await self._handle_location_update(data)
        else:
            logger.debug('WS unhandled message type: %s', msg_type)

    # ─── Inbound handlers ────────────────────────────────────────────────────

    async def _handle_location_update(self, data):
        """Mechanic sends their GPS; forward to driver and persist."""
        sos_id = data.get('sos_id')
        lat = data.get('latitude')
        lng = data.get('longitude')
        if not all([sos_id, lat, lng]):
            return

        driver_id = await self._get_sos_driver_id(sos_id)
        if driver_id:
            await self.channel_layer.group_send(
                f'user_{driver_id}',
                {
                    'type': 'mechanic_location',
                    'sos_id': sos_id,
                    'latitude': lat,
                    'longitude': lng,
                }
            )
        # Persist
        await self._save_live_location(sos_id, lat, lng)

    # ─── Group event handlers (called by channel layer) ───────────────────────

    async def sos_status(self, event):
        await self.send(text_data=json.dumps({
            'type': 'SOS_STATUS',
            'data': event.get('data', {}),
        }))

    async def new_sos(self, event):
        await self.send(text_data=json.dumps({
            'type': 'NEW_SOS',
            'data': event.get('data', {}),
        }))

    async def mechanic_location(self, event):
        await self.send(text_data=json.dumps({
            'type': 'MECHANIC_LOCATION',
            'sos_id': event['sos_id'],
            'latitude': event['latitude'],
            'longitude': event['longitude'],
        }))

    # ─── DB helpers ──────────────────────────────────────────────────────────

    @database_sync_to_async
    def _get_mechanic_city(self):
        try:
            return self.user.mechanic_profile.city
        except Exception:
            return None

    @database_sync_to_async
    def _get_sos_driver_id(self, sos_id):
        from sos.models import SOSRequest
        try:
            return SOSRequest.objects.get(pk=sos_id).user_id
        except SOSRequest.DoesNotExist:
            return None

    @database_sync_to_async
    def _save_live_location(self, sos_id, lat, lng):
        from sos.models import SOSRequest, LiveLocation
        try:
            sos = SOSRequest.objects.get(pk=sos_id)
            LiveLocation.objects.create(
                sos_request=sos,
                mechanic=self.user,
                latitude=lat,
                longitude=lng,
            )
        except Exception as e:
            logger.error('Failed to save LiveLocation: %s', e)
