from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.shortcuts import redirect
from django.http import HttpResponse
from django.conf import settings
import google.oauth2.id_token
import google.auth.transport.requests
import urllib.parse
import requests
import json, os
from .serializers import (
    RegisterSerializer, LoginSerializer, UserProfileSerializer,
    VerifyEmailOTPSerializer, GoogleOAuthSerializer,
    ForgotPasswordSerializer, ResetPasswordSerializer
)
from .models import User, OTPVerification
from .utils import send_otp_email


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        # Generate and send Verification OTP
        otp_obj = OTPVerification.create_otp(user, 'EMAIL_VERIFY')
        send_otp_email(user.email, otp_obj.otp)
        
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserProfileSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'detail': 'Registration successful. Verification OTP sent to your email.'
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        # Record IP
        ip = request.META.get('REMOTE_ADDR')
        User.objects.filter(pk=user.pk).update(last_login_ip=ip)
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserProfileSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        })


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data['refresh']
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'detail': 'Logged out.'})
        except Exception:
            return Response({'detail': 'Invalid token.'}, status=status.HTTP_400_BAD_REQUEST)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class VerifyEmailOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyEmailOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.validated_data['user']
        otp_code = serializer.validated_data['otp']
        
        otp_record = OTPVerification.objects.filter(
            user=user, 
            otp=otp_code, 
            purpose='EMAIL_VERIFY',
            is_used=False
        ).first()

        if otp_record and otp_record.is_valid():
            user.email_verified = True
            user.save()
            otp_record.is_used = True
            otp_record.save()
            return Response({'detail': 'Email verified successfully.'})
        
        return Response({'detail': 'Invalid or expired OTP.'}, status=status.HTTP_400_BAD_REQUEST)


class RequestEmailOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'detail': 'Email is required.'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            user = User.objects.get(email=email)
            if user.email_verified:
                return Response({'detail': 'Email is already verified.'})
            
            # Cooldown check (60 seconds)
            from django.utils import timezone
            last_otp = OTPVerification.objects.filter(user=user, purpose='EMAIL_VERIFY').order_by('-created_at').first()
            if last_otp and (timezone.now() - last_otp.created_at).total_seconds() < 60:
                return Response({'detail': 'Please wait 60 seconds before requesting another code.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)
            
            # Create and send new OTP
            otp_obj = OTPVerification.create_otp(user, 'EMAIL_VERIFY')
            send_otp_email(user.email, otp_obj.otp)
            return Response({'detail': 'Verification OTP sent to your email.'})
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        
        user = User.objects.get(email=email)

        # Cooldown check (60 seconds)
        from django.utils import timezone
        last_otp = OTPVerification.objects.filter(user=user, purpose='PASSWORD_RESET').order_by('-created_at').first()
        if last_otp and (timezone.now() - last_otp.created_at).total_seconds() < 60:
            return Response({'detail': 'Please wait 60 seconds before requesting another code.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        otp_obj = OTPVerification.create_otp(user, 'PASSWORD_RESET')
        send_otp_email(user.email, otp_obj.otp, purpose='reset')
        
        return Response({'detail': 'Password reset OTP sent to your email.'})


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.validated_data['user']
        otp_code = serializer.validated_data['otp']
        new_password = serializer.validated_data['new_password']
        
        otp_record = OTPVerification.objects.filter(
            user=user, 
            otp=otp_code, 
            purpose='PASSWORD_RESET',
            is_used=False
        ).first()

        if otp_record and otp_record.is_valid():
            user.set_password(new_password)
            user.save()
            otp_record.is_used = True
            otp_record.save()
            return Response({'detail': 'Password has been reset successfully.'})
        
        return Response({'detail': 'Invalid or expired OTP.'}, status=status.HTTP_400_BAD_REQUEST)


class GoogleOAuthView(APIView):
    """
    POST /api/accounts/google/
    Body: { "credential": "<Google ID token>" }
    Returns same JWT response shape as LoginView.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = GoogleOAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payload = serializer.validated_data['credential']
        email = payload['email']
        full_name = payload.get('name', '')
        picture = payload.get('picture', '')

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'full_name': full_name,
                'email_verified': True,
                'is_active': True,
            }
        )

        # On first sign-in: set name if Google provided it
        if created and full_name:
            user.full_name = full_name
            user.save(update_fields=['full_name'])

        # Always mark email as verified via OAuth
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=['email_verified'])

        # Record IP
        ip = request.META.get('REMOTE_ADDR')
        User.objects.filter(pk=user.pk).update(last_login_ip=ip)

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserProfileSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'created': created,
        })


# ── Server-side Google OAuth (redirect flow) ───────────────────────────────
_GOOGLE_SCOPES = [
    'openid',
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/userinfo.profile',
]

class GoogleOAuthStartView(APIView):
    """
    GET /api/auth/google/start/?next=driver|mechanic
    Redirects the browser to Google's consent page.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        next_page = request.GET.get('next', 'driver')
        redirect_uri = request.build_absolute_uri('/api/auth/google/callback/')
        
        params = {
            'response_type': 'code',
            'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
            'redirect_uri': redirect_uri,
            'scope': ' '.join(_GOOGLE_SCOPES),
            'state': next_page,
            'prompt': 'select_account',
            'access_type': 'offline',
        }
        auth_url = 'https://accounts.google.com/o/oauth2/auth?' + urllib.parse.urlencode(params)
        return redirect(auth_url)


class GoogleOAuthCallbackView(APIView):
    """
    GET /api/auth/google/callback/
    Google redirects here after consent. We exchange the code, create/get
    the user, issue JWT, then redirect to the correct dashboard via a tiny
    HTML page that saves tokens to localStorage.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        error = request.GET.get('error')
        if error:
            return HttpResponse(f'<p style="color:red">Google sign-in failed: {error}</p>', status=400)

        next_page = request.GET.get('state', 'driver')
        dashboard_url = '/mechanic-dashboard/' if next_page == 'mechanic' else '/sos-dashboard/'
        code = request.GET.get('code')
        redirect_uri = request.build_absolute_uri('/api/auth/google/callback/')

        # 1. Exchange authorization code for tokens
        token_res = requests.post(
            'https://oauth2.googleapis.com/token',
            data={
                'code': code,
                'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
                'client_secret': settings.GOOGLE_CLIENT_SECRET,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
            }
        )
        if not token_res.ok:
            return HttpResponse(f'<p style="color:red">Token error: {token_res.text}</p>', status=400)

        id_token_jwt = token_res.json().get('id_token')

        # 2. Verify the ID token
        try:
            id_info = google.oauth2.id_token.verify_oauth2_token(
                id_token_jwt,
                google.auth.transport.requests.Request(),
                settings.GOOGLE_OAUTH_CLIENT_ID,
            )
        except Exception as e:
            return HttpResponse(f'<p style="color:red">Verify error: {e}</p>', status=400)

        if not id_info.get('email_verified'):
            return HttpResponse('<p style="color:red">Google email not verified.</p>', status=400)

        email     = id_info['email']
        full_name = id_info.get('name', '')
        
        # If it's a new user, assign them the correct role based on where they signed up
        def_role = 'MECHANIC' if next_page == 'mechanic' else 'DRIVER'

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'full_name': full_name, 
                'email_verified': True, 
                'is_active': True,
                'role': def_role
            },
        )
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=['email_verified'])

        refresh = RefreshToken.for_user(user)
        access  = str(refresh.access_token)
        ref_tok = str(refresh)
        user_json = json.dumps(UserProfileSerializer(user).data)

        # Tiny HTML page: saves JWT to localStorage then redirects
        html = f"""
<!DOCTYPE html><html><head><title>Signing in…</title></head>
<body style="background:#0f172a;color:#e2e8f0;font-family:sans-serif;
             display:flex;align-items:center;justify-content:center;height:100vh;">
  <p>Signing you in…</p>
  <script>
    localStorage.setItem('rr_access',  {json.dumps(access)});
    localStorage.setItem('rr_refresh', {json.dumps(ref_tok)});
    localStorage.setItem('rr_user',    {json.dumps(user_json)});
    window.location.href = '{dashboard_url}';
  </script>
</body></html>"""
        return HttpResponse(html)
