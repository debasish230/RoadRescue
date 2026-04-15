import logging
from django.conf import settings
from geopy.distance import geodesic
from rest_framework import generics, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import MechanicProfile, Service, MechanicDocument
from .serializers import (
    MechanicProfileSerializer, MechanicProfileWriteSerializer,
    NearbyMechanicSerializer, ServiceSerializer, MechanicDocumentSerializer,
)

logger = logging.getLogger(__name__)


class IsMechanic(IsAuthenticated):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == 'MECHANIC'


class MechanicProfileListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Admins see all, Users see only APPROVED, but Mechanics see their OWN even if PENDING
        user = self.request.user
        if user.is_staff:
            return MechanicProfile.objects.all().select_related('user')
        
        # Base: show all APPROVED
        qs = MechanicProfile.objects.filter(approval_status='APPROVED')
        
        # Plus: if the user is a mechanic, show their own profile regardless of status
        if user.role == 'MECHANIC':
            from django.db.models import Q
            qs = MechanicProfile.objects.filter(Q(approval_status='APPROVED') | Q(user=user))
            
        return qs.select_related('user')

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MechanicProfileWriteSerializer
        return MechanicProfileSerializer

    def perform_create(self, serializer):
        if self.request.user.role != 'MECHANIC':
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Only MECHANIC accounts can create a profile.')
        serializer.save(user=self.request.user)


class MechanicProfileDetailView(generics.RetrieveUpdateAPIView):
    queryset = MechanicProfile.objects.select_related('user')
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method in ('PUT', 'PATCH'):
            return MechanicProfileWriteSerializer
        return MechanicProfileSerializer

    def get_object(self):
        obj = super().get_object()
        if self.request.method in ('PUT', 'PATCH'):
            if obj.user != self.request.user and not self.request.user.is_staff:
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied('You do not own this profile.')
        return obj


class ToggleAvailabilityView(APIView):
    permission_classes = [IsMechanic]

    def patch(self, request, pk):
        try:
            profile = MechanicProfile.objects.get(pk=pk, user=request.user)
        except MechanicProfile.DoesNotExist:
            return Response({'detail': 'Profile not found.'}, status=status.HTTP_404_NOT_FOUND)
        profile.is_currently_available = not profile.is_currently_available
        profile.save(update_fields=['is_currently_available'])
        return Response({'is_currently_available': profile.is_currently_available})


class NearbyMechanicsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            lat = float(request.query_params.get('lat', ''))
            lng = float(request.query_params.get('lng', ''))
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Provide valid lat and lng query params.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        radius = min(
            float(request.query_params.get('radius', settings.DEFAULT_SEARCH_RADIUS_KM)),
            settings.MAX_MECHANIC_SEARCH_RADIUS_KM,
        )
        sort_by = request.query_params.get('sort', 'distance')

        mechanics = MechanicProfile.objects.filter(
            approval_status='APPROVED',
            is_currently_available=True,
            latitude__isnull=False,
            longitude__isnull=False,
        ).select_related('user')

        results = []
        for m in mechanics:
            m_lat = m.live_latitude if m.live_latitude is not None else m.latitude
            m_lng = m.live_longitude if m.live_longitude is not None else m.longitude
            dist = geodesic((lat, lng), (float(m_lat), float(m_lng))).km
            if dist <= radius:
                m.distance_km = round(dist, 2)
                results.append(m)

        if sort_by == 'rating':
            results.sort(key=lambda x: x.avg_rating, reverse=True)
        else:
            results.sort(key=lambda x: x.distance_km)

        serializer = NearbyMechanicSerializer(results, many=True)
        return Response(serializer.data)


class ServiceViewSet(ModelViewSet):
    serializer_class = ServiceSerializer
    permission_classes = [IsMechanic]

    def get_queryset(self):
        return Service.objects.filter(mechanic__user=self.request.user)

    def perform_create(self, serializer):
        profile = MechanicProfile.objects.get(user=self.request.user)
        serializer.save(mechanic=profile)


# ─── Admin Views ─────────────────────────────────────────────────────────────

class AdminMechanicApprovalView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, pk, action_type):
        try:
            profile = MechanicProfile.objects.get(pk=pk)
        except MechanicProfile.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)

        if action_type == 'approve':
            profile.approval_status = 'APPROVED'
            profile.rejection_reason = ''
            profile.save(update_fields=['approval_status', 'rejection_reason'])
            logger.info('Mechanic %s approved.', profile.pk)
            return Response({'detail': 'Approved.'})
        elif action_type == 'reject':
            reason = request.data.get('reason', '')
            profile.approval_status = 'REJECTED'
            profile.rejection_reason = reason
            profile.save(update_fields=['approval_status', 'rejection_reason'])
            logger.info('Mechanic %s rejected.', profile.pk)
            return Response({'detail': 'Rejected.'})
        else:
            return Response({'detail': 'Invalid action.'}, status=status.HTTP_400_BAD_REQUEST)
