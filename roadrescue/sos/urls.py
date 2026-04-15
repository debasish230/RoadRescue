from django.urls import path
from .views import (
    SOSListCreateView, SOSDetailView,
    SOSAcceptView, SOSRejectView, SOSCompleteView, SOSCancelView,
    LiveLocationView,
)

urlpatterns = [
    path('sos/', SOSListCreateView.as_view(), name='sos-list'),
    path('sos/<int:pk>/', SOSDetailView.as_view(), name='sos-detail'),
    path('sos/<int:pk>/accept/', SOSAcceptView.as_view(), name='sos-accept'),
    path('sos/<int:pk>/reject/', SOSRejectView.as_view(), name='sos-reject'),
    path('sos/<int:pk>/complete/', SOSCompleteView.as_view(), name='sos-complete'),
    path('sos/<int:pk>/cancel/', SOSCancelView.as_view(), name='sos-cancel'),
    path('sos/<int:pk>/live-location/', LiveLocationView.as_view(), name='sos-live-location'),
]
