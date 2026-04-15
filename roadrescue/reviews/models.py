from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from sos.models import SOSRequest
from mechanics.models import MechanicProfile


class Review(models.Model):
    sos_request = models.OneToOneField(SOSRequest, on_delete=models.CASCADE, related_name='review')
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='reviews_given'
    )
    mechanic_profile = models.ForeignKey(
        MechanicProfile, on_delete=models.CASCADE,
        related_name='reviews'
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._update_mechanic_stats()

    def _update_mechanic_stats(self):
        from django.db.models import Avg, Count
        agg = Review.objects.filter(mechanic_profile=self.mechanic_profile).aggregate(
            avg=Avg('rating'), total=Count('id')
        )
        MechanicProfile.objects.filter(pk=self.mechanic_profile_id).update(
            avg_rating=round(agg['avg'] or 0, 2),
            total_reviews=agg['total'],
        )

    def __str__(self):
        return f'Review by {self.driver.email} → {self.mechanic_profile.shop_name} ({self.rating}★)'
