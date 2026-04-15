from rest_framework import serializers
from .models import SOSRequest, MechanicResponse, LiveLocation
from accounts.serializers import UserProfileSerializer


class SOSRequestSerializer(serializers.ModelSerializer):
    user = UserProfileSerializer(read_only=True)
    mechanic = UserProfileSerializer(read_only=True)

    class Meta:
        model = SOSRequest
        fields = '__all__'
        read_only_fields = [
            'user', 'mechanic', 'status', 'rejection_count',
            'is_night_request', 'notified_mechanic_ids',
            'request_time', 'accepted_time', 'completed_time',
        ]


class SOSRequestCreateSerializer(serializers.ModelSerializer):
    latitude = serializers.DecimalField(max_digits=22, decimal_places=16)
    longitude = serializers.DecimalField(max_digits=22, decimal_places=16)

    class Meta:
        model = SOSRequest
        fields = [
            'breakdown_type', 'vehicle_type', 'vehicle_number',
            'description', 'latitude', 'longitude', 'address_text',
            'is_highway', 'highway_name', 'estimated_cost',
        ]


class MechanicResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = MechanicResponse
        fields = '__all__'


class LiveLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = LiveLocation
        fields = ['id', 'latitude', 'longitude', 'speed_kmh', 'recorded_at']
        read_only_fields = ['recorded_at']
