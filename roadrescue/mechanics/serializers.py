from rest_framework import serializers
from .models import MechanicProfile, Service, MechanicDocument
from accounts.serializers import UserProfileSerializer


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ['id', 'name', 'description', 'price', 'duration_estimate', 'is_emergency']


class MechanicDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = MechanicDocument
        fields = ['id', 'doc_type', 'file', 'is_verified', 'uploaded_at']
        read_only_fields = ['is_verified', 'uploaded_at']


class MechanicProfileSerializer(serializers.ModelSerializer):
    user = UserProfileSerializer(read_only=True)
    services = ServiceSerializer(many=True, read_only=True)
    documents = MechanicDocumentSerializer(many=True, read_only=True)

    class Meta:
        model = MechanicProfile
        fields = '__all__'
        read_only_fields = [
            'user', 'approval_status', 'rejection_reason',
            'avg_rating', 'total_reviews', 'total_jobs',
            'created_at', 'updated_at',
        ]

    def validate_phone(self, value):
        if value and (not value.isdigit() or len(value) != 10):
            raise serializers.ValidationError('Phone number must be exactly 10 digits.')
        return value


class MechanicProfileWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = MechanicProfile
        exclude = [
            'user', 'approval_status', 'rejection_reason',
            'avg_rating', 'total_reviews', 'total_jobs',
            'created_at', 'updated_at',
        ]

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)

    def validate_phone(self, value):
        if value and (not value.isdigit() or len(value) != 10):
            raise serializers.ValidationError('Phone number must be exactly 10 digits.')
        return value


class NearbyMechanicSerializer(serializers.ModelSerializer):
    distance_km = serializers.FloatField(read_only=True)
    user_name = serializers.CharField(source='user.full_name', read_only=True)

    class Meta:
        model = MechanicProfile
        fields = [
            'id', 'shop_name', 'user_name', 'phone', 'city',
            'latitude', 'longitude', 'is_mobile_mechanic',
            'is_highway_support', 'avg_rating', 'total_reviews',
            'total_jobs', 'distance_km',
        ]
