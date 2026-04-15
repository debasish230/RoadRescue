"""
Mechanic matching algorithm + SOS lifecycle tasks.
Runs synchronously (CELERY_TASK_ALWAYS_EAGER=True) in the prototype.
"""
import logging
from django.conf import settings
from django.utils import timezone
from geopy.distance import geodesic

logger = logging.getLogger(__name__)


def broadcast_sos_to_mechanics(sos_id: int):
    """
    Core matching algorithm.
    Score = 0.50×proximity + 0.30×rating + 0.10×experience + 0.10×highway_bonus
    Notifies top-5 candidates.
    """
    # Import models here to avoid app-registry issues
    from sos.models import SOSRequest, MechanicResponse
    from mechanics.models import MechanicProfile
    from notifications.utils import notify_mechanic_sos

    try:
        sos = SOSRequest.objects.select_related('user').get(pk=sos_id)
    except SOSRequest.DoesNotExist:
        logger.warning('broadcast_sos_to_mechanics: SOS #%s not found.', sos_id)
        return

    if sos.status != 'PENDING':
        logger.info('SOS #%s is no longer PENDING, skipping matching.', sos_id)
        return

    radius = settings.SOS_NOTIFICATION_RADIUS_KM
    sos_coords = (float(sos.latitude), float(sos.longitude))
    already_notified = set(sos.notified_mechanic_ids)

    from django.db.models import Q
    candidates = MechanicProfile.objects.filter(
        approval_status='APPROVED',
        is_currently_available=True,
    ).filter(
        # Accept mechanic IF they have a live location OR a static shop location
        Q(live_latitude__isnull=False) | Q(latitude__isnull=False)
    ).select_related('user').exclude(user_id__in=already_notified)

    scored = []

    for profile in candidates:
        # Vehicle type filter
        if not profile.supports_vehicle(sos.vehicle_type):
            continue
        # Highway filter
        if sos.is_highway and not profile.is_highway_support:
            continue

        # ── LIVE GPS ONLY ──────────────────────────────────────────────────
        # We NEVER use the static shop location for SOS matching.
        # live_latitude is always set when a mechanic properly goes Online
        # (toggleAvailability captures GPS before the toggle fires).
        # If it's missing for any reason, skip this mechanic entirely.
        if profile.live_latitude is None or profile.live_longitude is None:
            logger.debug('Mechanic %s skipped: no live GPS fix.', profile.user_id)
            continue

        mechanic_coords = (float(profile.live_latitude), float(profile.live_longitude))
        distance_km = geodesic(sos_coords, mechanic_coords).km

        if distance_km > radius:
            continue

        # Composite score
        proximity_score = 1 - (distance_km / radius)
        rating_score = float(profile.avg_rating) / 5.0
        experience_score = min(profile.total_jobs / 100, 1.0)
        highway_bonus = 0.10 if (sos.is_highway and profile.is_highway_support) else 0.0

        score = (0.50 * proximity_score
                 + 0.30 * rating_score
                 + 0.10 * experience_score
                 + 0.10 * highway_bonus)

        scored.append((score, distance_km, profile))

    if not scored:
        logger.warning('SOS #%s: No mechanics found within %s km.', sos_id, radius)
        _schedule_expand_retry(sos_id)
        return

    scored.sort(key=lambda x: x[0], reverse=True)
    top5 = scored[:5]

    notified_ids = list(already_notified)
    for score, distance_km, profile in top5:
        MechanicResponse.objects.get_or_create(
            sos_request=sos, mechanic=profile.user,
            defaults={'decision': 'PENDING'}
        )
        notify_mechanic_sos(profile, sos, distance_km)
        notified_ids.append(profile.user_id)
        logger.info('SOS #%s: Notified mechanic %s (score=%.3f, dist=%.1fkm)',
                    sos_id, profile.user.email, score, distance_km)

    sos.notified_mechanic_ids = notified_ids
    sos.save(update_fields=['notified_mechanic_ids'])
    _schedule_acceptance_check(sos_id)


def check_sos_acceptance(sos_id: int):
    """Called after SOS_ACCEPT_TIMEOUT_SECONDS. If still PENDING, try next batch."""
    from sos.models import SOSRequest
    try:
        sos = SOSRequest.objects.get(pk=sos_id)
    except SOSRequest.DoesNotExist:
        return

    if sos.status == 'PENDING':
        logger.info('SOS #%s still PENDING after timeout, retrying matching.', sos_id)
        broadcast_sos_to_mechanics(sos_id)


def auto_expire_sos():
    """Mark old PENDING SOS requests as EXPIRED. Run via management command or cron."""
    from sos.models import SOSRequest
    cutoff = timezone.now() - timezone.timedelta(minutes=settings.SOS_AUTO_EXPIRE_MINUTES)
    expired_qs = SOSRequest.objects.filter(status='PENDING', request_time__lt=cutoff)
    count = expired_qs.count()
    expired_qs.update(status='EXPIRED')
    if count:
        logger.info('Auto-expired %s SOS requests.', count)


def _schedule_acceptance_check(sos_id: int):
    """Synchronous stub – in production this would be a delayed Celery task."""
    # With CELERY_TASK_ALWAYS_EAGER the delay is effectively 0.
    # In production: check_sos_acceptance.apply_async((sos_id,), countdown=SOS_ACCEPT_TIMEOUT_SECONDS)
    pass


def _schedule_expand_retry(sos_id: int):
    """Synchronous stub – in production this would retry with expanded radius."""
    pass
