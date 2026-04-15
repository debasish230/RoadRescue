from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    MechanicProfileListCreateView,
    MechanicProfileDetailView,
    ToggleAvailabilityView,
    NearbyMechanicsView,
    ServiceViewSet,
    AdminMechanicApprovalView,
)

router = DefaultRouter()
router.register('services', ServiceViewSet, basename='service')

urlpatterns = [
    path('mechanics/', MechanicProfileListCreateView.as_view(), name='mechanic-list'),
    path('mechanics/nearby/', NearbyMechanicsView.as_view(), name='mechanic-nearby'),
    path('mechanics/<int:pk>/', MechanicProfileDetailView.as_view(), name='mechanic-detail'),
    path('mechanics/<int:pk>/toggle-availability/', ToggleAvailabilityView.as_view(), name='mechanic-toggle'),
    path('admin/mechanics/<int:pk>/<str:action_type>/', AdminMechanicApprovalView.as_view(), name='mechanic-admin'),
    path('', include(router.urls)),
]
