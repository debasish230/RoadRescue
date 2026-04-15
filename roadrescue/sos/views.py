import logging
from django.utils import timezone
from django.conf import settings
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import UserRateThrottle

from .models import SOSRequest, MechanicResponse, LiveLocation
from .serializers import SOSRequestSerializer, SOSRequestCreateSerializer, LiveLocationSerializer
from notifications.utils import notify_user

logger = logging.getLogger(__name__)


class SOSRateThrottle(UserRateThrottle):
    rate = '10/min'
    scope = 'sos'


class SOSListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [SOSRateThrottle]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return SOSRequestCreateSerializer
        return SOSRequestSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'ADMIN':
            return SOSRequest.objects.all().select_related('user', 'mechanic').order_by('-request_time')
        if user.role == 'MECHANIC':
            return SOSRequest.objects.filter(mechanic=user).select_related('user', 'mechanic').order_by('-request_time')
        return SOSRequest.objects.filter(user=user).select_related('user', 'mechanic').order_by('-request_time')

    def perform_create(self, serializer):
        if self.request.user.role != 'DRIVER':
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Only DRIVER accounts can fire SOS requests.')
        sos = serializer.save(user=self.request.user)
        logger.info('SOS #%s created by %s', sos.pk, self.request.user.email)
        # Trigger matching (import here to avoid circular imports)
        from .tasks import broadcast_sos_to_mechanics
        broadcast_sos_to_mechanics(sos.pk)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        # Return full serialized data
        instance = SOSRequest.objects.select_related('user', 'mechanic').get(pk=serializer.instance.pk)
        return Response(SOSRequestSerializer(instance).data, status=status.HTTP_201_CREATED)


class SOSDetailView(generics.RetrieveAPIView):
    serializer_class = SOSRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'ADMIN':
            return SOSRequest.objects.all()
        if user.role == 'MECHANIC':
            return SOSRequest.objects.filter(mechanic=user)
        return SOSRequest.objects.filter(user=user)


class SOSAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'MECHANIC':
            return Response({'detail': 'Only mechanics can accept SOS.'}, status=status.HTTP_403_FORBIDDEN)
        try:
            sos = SOSRequest.objects.get(pk=pk, status='PENDING')
        except SOSRequest.DoesNotExist:
            return Response({'detail': 'SOS not found or already handled.'}, status=status.HTTP_404_NOT_FOUND)

        sos.status = 'ACCEPTED'
        sos.mechanic = request.user
        sos.accepted_time = timezone.now()
        sos.save(update_fields=['status', 'mechanic', 'accepted_time'])

        MechanicResponse.objects.update_or_create(
            sos_request=sos, mechanic=request.user,
            defaults={'decision': 'ACCEPTED', 'responded_at': timezone.now()}
        )

        notify_user(sos.user_id, {
            'type': 'SOS_STATUS',
            'status': 'ACCEPTED',
            'mechanic_name': request.user.full_name,
            'mechanic_phone': request.user.phone,
            'sos_id': sos.pk,
        })
        logger.info('SOS #%s accepted by mechanic %s', sos.pk, request.user.email)
        return Response(SOSRequestSerializer(sos).data)


class SOSRejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'MECHANIC':
            return Response({'detail': 'Only mechanics can reject SOS.'}, status=status.HTTP_403_FORBIDDEN)
        try:
            sos = SOSRequest.objects.get(pk=pk, status='PENDING')
        except SOSRequest.DoesNotExist:
            return Response({'detail': 'SOS not found or already handled.'}, status=status.HTTP_404_NOT_FOUND)

        MechanicResponse.objects.update_or_create(
            sos_request=sos, mechanic=request.user,
            defaults={'decision': 'REJECTED', 'responded_at': timezone.now()}
        )
        sos.rejection_count += 1
        if request.user.pk not in sos.notified_mechanic_ids:
            sos.notified_mechanic_ids.append(request.user.pk)
        sos.save(update_fields=['rejection_count', 'notified_mechanic_ids'])

        logger.info('SOS #%s rejected by mechanic %s', sos.pk, request.user.email)
        # Try next mechanic
        from .tasks import broadcast_sos_to_mechanics
        broadcast_sos_to_mechanics(sos.pk)
        return Response({'detail': 'Rejected. Finding another mechanic.'})


class SOSCompleteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'MECHANIC':
            return Response({'detail': 'Only mechanics can complete SOS.'}, status=status.HTTP_403_FORBIDDEN)
        try:
            sos = SOSRequest.objects.get(pk=pk, mechanic=request.user, status='ACCEPTED')
        except SOSRequest.DoesNotExist:
            return Response({'detail': 'SOS not found.'}, status=status.HTTP_404_NOT_FOUND)

        final_cost = request.data.get('final_cost')
        sos.status = 'COMPLETED'
        sos.completed_time = timezone.now()
        if final_cost:
            sos.final_cost = final_cost
        sos.save(update_fields=['status', 'completed_time', 'final_cost'])

        # Update mechanic total_jobs
        from mechanics.models import MechanicProfile
        MechanicProfile.objects.filter(user=request.user).update(
            total_jobs=MechanicProfile.objects.get(user=request.user).total_jobs + 1
        )

        notify_user(sos.user_id, {
            'type': 'SOS_STATUS',
            'status': 'COMPLETED',
            'sos_id': sos.pk,
            'final_cost': str(final_cost) if final_cost else None,
        })
        logger.info('SOS #%s completed by mechanic %s', sos.pk, request.user.email)
        return Response(SOSRequestSerializer(sos).data)


class SOSCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'DRIVER':
            return Response({'detail': 'Only drivers can cancel SOS.'}, status=status.HTTP_403_FORBIDDEN)
        try:
            sos = SOSRequest.objects.get(pk=pk, user=request.user, status__in=['PENDING', 'ACCEPTED'])
        except SOSRequest.DoesNotExist:
            return Response({'detail': 'SOS not found or cannot be cancelled.'}, status=status.HTTP_404_NOT_FOUND)

        sos.status = 'CANCELLED'
        sos.save(update_fields=['status'])
        if sos.mechanic:
            notify_user(sos.mechanic_id, {
                'type': 'SOS_STATUS',
                'status': 'CANCELLED',
                'sos_id': sos.pk,
            })
        logger.info('SOS #%s cancelled by driver %s', sos.pk, request.user.email)
        return Response({'detail': 'SOS cancelled.'})


class LiveLocationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        """Get the latest mechanic GPS ping for an SOS."""
        try:
            sos = SOSRequest.objects.get(pk=pk)
        except SOSRequest.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        location = sos.live_locations.first()
        if not location:
            return Response({'detail': 'No location available yet.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(LiveLocationSerializer(location).data)

    def post(self, request, pk):
        """Mechanic posts a GPS ping."""
        if request.user.role != 'MECHANIC':
            return Response({'detail': 'Only mechanics can update location.'}, status=status.HTTP_403_FORBIDDEN)
        try:
            sos = SOSRequest.objects.get(pk=pk, mechanic=request.user, status='ACCEPTED')
        except SOSRequest.DoesNotExist:
            return Response({'detail': 'SOS not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = LiveLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loc = serializer.save(sos_request=sos, mechanic=request.user)

        notify_user(sos.user_id, {
            'type': 'MECHANIC_LOCATION',
            'sos_id': sos.pk,
            'latitude': str(loc.latitude),
            'longitude': str(loc.longitude),
        })
        return Response(serializer.data, status=status.HTTP_201_CREATED)
