from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView


from django.views.generic import TemplateView


urlpatterns = [
    path('', TemplateView.as_view(template_name='landing_page.html'), name='home'),
    path('admin/', admin.site.urls),

    # Auth
    path('api/auth/', include('accounts.urls')),

    # Mechanics
    path('api/', include('mechanics.urls')),

    # SOS
    path('api/', include('sos.urls')),

    # Reviews
    path('api/', include('reviews.urls')),

    # Frontend pages
    path('sos-dashboard/', include('sos.frontend_urls')),
    path('mechanic-dashboard/', include('mechanics.frontend_urls')),

    # API Docs
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
