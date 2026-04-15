from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    RegisterView, LoginView, LogoutView, ProfileView,
    VerifyEmailOTPView, RequestEmailOTPView, GoogleOAuthView,
    GoogleOAuthStartView, GoogleOAuthCallbackView,
    ForgotPasswordView, ResetPasswordView
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('verify-email/', VerifyEmailOTPView.as_view(), name='verify-email'),
    path('request-email-otp/', RequestEmailOTPView.as_view(), name='request-email-otp'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),
    path('google/', GoogleOAuthView.as_view(), name='google-oauth'),
    path('google/start/', GoogleOAuthStartView.as_view(), name='google-oauth-start'),
    path('google/callback/', GoogleOAuthCallbackView.as_view(), name='google-oauth-callback'),
]
