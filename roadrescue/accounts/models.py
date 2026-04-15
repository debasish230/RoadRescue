import random
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('role', 'ADMIN')
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('email_verified', True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ('DRIVER', 'Driver'),
        ('MECHANIC', 'Mechanic'),
        ('ADMIN', 'Admin'),
    ]
    VEHICLE_CHOICES = [
        ('CAR', 'Car'),
        ('MOTORCYCLE', 'Motorcycle'),
        ('TRUCK', 'Truck'),
        ('BUS', 'Bus'),
        ('AUTO', 'Auto'),
        ('OTHER', 'Other'),
    ]

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=10, blank=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='DRIVER')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)

    # Driver-specific
    vehicle_type = models.CharField(max_length=15, choices=VEHICLE_CHOICES, blank=True)
    vehicle_number = models.CharField(max_length=10, blank=True)
    vehicle_model = models.CharField(max_length=100, blank=True)
    emergency_contacts = models.JSONField(default=list, blank=True)

    email_verified = models.BooleanField(default=False)
    phone_verified = models.BooleanField(default=False)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    def __str__(self):
        return f'{self.email} ({self.role})'


class OTPVerification(models.Model):
    PURPOSE_CHOICES = [
        ('EMAIL_VERIFY', 'Email Verification'),
        ('PHONE_VERIFY', 'Phone Verification'),
        ('PASSWORD_RESET', 'Password Reset'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otps')
    otp = models.CharField(max_length=6)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_valid(self):
        return not self.is_used and self.expires_at > timezone.now()

    @classmethod
    def create_otp(cls, user, purpose, ttl_minutes=10):
        otp_code = str(random.randint(100000, 999999))
        expires_at = timezone.now() + timezone.timedelta(minutes=ttl_minutes)
        return cls.objects.create(
            user=user, otp=otp_code, purpose=purpose, expires_at=expires_at
        )

    def __str__(self):
        return f'OTP({self.user.email}, {self.purpose})'
