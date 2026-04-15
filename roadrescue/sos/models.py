from django.db import models
from django.conf import settings
from django.utils import timezone


class SOSRequest(models.Model):
    BREAKDOWN_CHOICES = [
        ('TYRE_PUNCTURE', 'Tyre Puncture'),
        ('ENGINE_FAILURE', 'Engine Failure'),
        ('BATTERY_DEAD', 'Battery Dead'),
        ('FUEL_EMPTY', 'Fuel Empty'),
        ('ACCIDENT', 'Accident'),
        ('OVERHEATING', 'Overheating'),
        ('BRAKE_FAILURE', 'Brake Failure'),
        ('OTHER', 'Other'),
    ]
    VEHICLE_CHOICES = [
        ('CAR', 'Car'),
        ('MOTORCYCLE', 'Motorcycle'),
        ('TRUCK', 'Truck'),
        ('BUS', 'Bus'),
        ('AUTO', 'Auto'),
        ('OTHER', 'Other'),
    ]
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACCEPTED', 'Accepted'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
        ('EXPIRED', 'Expired'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='sos_requests', limit_choices_to={'role': 'DRIVER'}
    )
    mechanic = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='assigned_sos'
    )

    breakdown_type = models.CharField(max_length=20, choices=BREAKDOWN_CHOICES)
    vehicle_type = models.CharField(max_length=15, choices=VEHICLE_CHOICES, default='CAR')
    vehicle_number = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)

    latitude = models.DecimalField(max_digits=22, decimal_places=16)
    longitude = models.DecimalField(max_digits=22, decimal_places=16)
    address_text = models.CharField(max_length=500, blank=True)

    is_highway = models.BooleanField(default=False)
    highway_name = models.CharField(max_length=200, blank=True)

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    rejection_count = models.PositiveIntegerField(default=0)
    is_night_request = models.BooleanField(default=False)
    notified_mechanic_ids = models.JSONField(default=list)

    estimated_cost = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    final_cost = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    request_time = models.DateTimeField(auto_now_add=True)
    accepted_time = models.DateTimeField(null=True, blank=True)
    completed_time = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        hour = timezone.localtime(timezone.now()).hour
        self.is_night_request = hour < 6 or hour >= 22
        super().save(*args, **kwargs)

    def __str__(self):
        return f'SOS#{self.pk} {self.breakdown_type} by {self.user.email} [{self.status}]'


class MechanicResponse(models.Model):
    DECISION_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected'),
        ('TIMEOUT', 'Timeout'),
    ]

    sos_request = models.ForeignKey(SOSRequest, on_delete=models.CASCADE, related_name='responses')
    mechanic = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sos_responses'
    )
    decision = models.CharField(max_length=10, choices=DECISION_CHOICES, default='PENDING')
    notified_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('sos_request', 'mechanic')

    def __str__(self):
        return f'Response: {self.mechanic.email} → SOS#{self.sos_request_id} [{self.decision}]'


class LiveLocation(models.Model):
    sos_request = models.ForeignKey(SOSRequest, on_delete=models.CASCADE, related_name='live_locations')
    mechanic = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='live_locations'
    )
    latitude = models.DecimalField(max_digits=22, decimal_places=16)
    longitude = models.DecimalField(max_digits=22, decimal_places=16)
    speed_kmh = models.FloatField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f'Location for SOS#{self.sos_request_id} at {self.recorded_at}'
