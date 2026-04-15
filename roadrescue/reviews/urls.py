from django.urls import path
from .views import ReviewListCreateView, AdminAnalyticsView

urlpatterns = [
    path('reviews/', ReviewListCreateView.as_view(), name='review-list'),
    path('admin/analytics/', AdminAnalyticsView.as_view(), name='admin-analytics'),
]
