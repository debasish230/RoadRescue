from django.urls import path
from django.views.generic import TemplateView

urlpatterns = [
    path('', TemplateView.as_view(template_name='sos_dashboard.html'), name='sos-dashboard'),
]
