from django.db import models
from django.conf import settings


class MechanicProfile(models.Model):
    APPROVAL_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='mechanic_profile',
        limit_choices_to={'role': 'MECHANIC'},
    )

    # Business info
    shop_name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    phone = models.CharField(max_length=10)
    alternate_phone = models.CharField(max_length=20, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    shop_photo = models.ImageField(upload_to='mechanic_shops/', blank=True, null=True)

    # Location
    address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)
    landmark = models.CharField(max_length=200, blank=True)
    latitude = models.DecimalField(max_digits=22, decimal_places=16, null=True, blank=True)
    longitude = models.DecimalField(max_digits=22, decimal_places=16, null=True, blank=True)
    live_latitude = models.DecimalField(max_digits=22, decimal_places=16, null=True, blank=True)
    live_longitude = models.DecimalField(max_digits=22, decimal_places=16, null=True, blank=True)

    # Vehicle capabilities
    supports_cars = models.BooleanField(default=True)
    supports_bikes = models.BooleanField(default=False)
    supports_trucks = models.BooleanField(default=False)
    supports_buses = models.BooleanField(default=False)
    supports_autos = models.BooleanField(default=False)

    # Service scope
    is_mobile_mechanic = models.BooleanField(default=False)
    mobile_range_km = models.PositiveIntegerField(default=0)
    is_available_24x7 = models.BooleanField(default=False)
    is_highway_support = models.BooleanField(default=False)
    working_hours = models.JSONField(default=dict, blank=True)

    # Status
    approval_status = models.CharField(max_length=10, choices=APPROVAL_CHOICES, default='PENDING')
    rejection_reason = models.TextField(blank=True)
    is_currently_available = models.BooleanField(default=False)

    # Aggregated stats
    avg_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    total_reviews = models.PositiveIntegerField(default=0)
    total_jobs = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.shop_name} ({self.user.email})'

    def supports_vehicle(self, vehicle_type):
        mapping = {
            'CAR': self.supports_cars,
            'MOTORCYCLE': self.supports_bikes,
            'TRUCK': self.supports_trucks,
            'BUS': self.supports_buses,
            'AUTO': self.supports_autos,
            'OTHER': True,
        }
        return mapping.get(vehicle_type, True)


class Service(models.Model):
    mechanic = models.ForeignKey(MechanicProfile, on_delete=models.CASCADE, related_name='services')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    duration_estimate = models.CharField(max_length=100, blank=True)
    is_emergency = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.name} – {self.mechanic.shop_name}'


class MechanicDocument(models.Model):
    DOC_TYPE_CHOICES = [
        ('AADHAAR', 'Aadhaar Card'),
        ('PAN', 'PAN Card'),
        ('SHOP_LICENSE', 'Shop License'),
        ('CERTIFICATE', 'Certificate'),
    ]

    mechanic = models.ForeignKey(MechanicProfile, on_delete=models.CASCADE, related_name='documents')
    doc_type = models.CharField(max_length=20, choices=DOC_TYPE_CHOICES)
    file = models.FileField(upload_to='mechanic_docs/')
    is_verified = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.doc_type} – {self.mechanic.shop_name}'
