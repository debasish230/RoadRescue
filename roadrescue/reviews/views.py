from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Avg, Count
from .models import Review
from .serializers import ReviewSerializer
from sos.models import SOSRequest
from mechanics.models import MechanicProfile
from accounts.models import User


class ReviewListCreateView(generics.ListCreateAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Review.objects.select_related('driver', 'mechanic_profile')
        mechanic_id = self.request.query_params.get('mechanic')
        if mechanic_id:
            qs = qs.filter(mechanic_profile_id=mechanic_id)
        return qs.order_by('-created_at')


class AdminAnalyticsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        data = {
            'total_users': User.objects.count(),
            'total_drivers': User.objects.filter(role='DRIVER').count(),
            'total_mechanics': User.objects.filter(role='MECHANIC').count(),
            'approved_mechanics': MechanicProfile.objects.filter(approval_status='APPROVED').count(),
            'pending_mechanics': MechanicProfile.objects.filter(approval_status='PENDING').count(),
            'total_sos': SOSRequest.objects.count(),
            'pending_sos': SOSRequest.objects.filter(status='PENDING').count(),
            'accepted_sos': SOSRequest.objects.filter(status='ACCEPTED').count(),
            'completed_sos': SOSRequest.objects.filter(status='COMPLETED').count(),
            'cancelled_sos': SOSRequest.objects.filter(status='CANCELLED').count(),
            'expired_sos': SOSRequest.objects.filter(status='EXPIRED').count(),
            'total_reviews': Review.objects.count(),
            'avg_platform_rating': Review.objects.aggregate(avg=Avg('rating'))['avg'],
            'breakdown_types': dict(
                SOSRequest.objects.values_list('breakdown_type').annotate(c=Count('id'))
            ),
        }
        return Response(data)
