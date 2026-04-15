from django.contrib import admin
from .models import SOSRequest, MechanicResponse, LiveLocation


class MechanicResponseInline(admin.TabularInline):
    model = MechanicResponse
    extra = 0
    readonly_fields = ('mechanic', 'decision', 'notified_at', 'responded_at')


@admin.register(SOSRequest)
class SOSRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'breakdown_type', 'vehicle_type', 'status',
                    'mechanic', 'is_highway', 'request_time')
    list_filter = ('status', 'breakdown_type', 'vehicle_type', 'is_highway', 'is_night_request')
    search_fields = ('user__email', 'mechanic__email', 'vehicle_number', 'address_text')
    readonly_fields = ('request_time', 'accepted_time', 'completed_time', 'notified_mechanic_ids')
    inlines = [MechanicResponseInline]
    ordering = ('-request_time',)


@admin.register(MechanicResponse)
class MechanicResponseAdmin(admin.ModelAdmin):
    list_display = ('sos_request', 'mechanic', 'decision', 'notified_at', 'responded_at')
    list_filter = ('decision',)


@admin.register(LiveLocation)
class LiveLocationAdmin(admin.ModelAdmin):
    list_display = ('sos_request', 'mechanic', 'latitude', 'longitude', 'recorded_at')
    ordering = ('-recorded_at',)
