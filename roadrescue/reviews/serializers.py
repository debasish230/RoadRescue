from rest_framework import serializers
from .models import Review
from accounts.serializers import UserProfileSerializer


class ReviewSerializer(serializers.ModelSerializer):
    driver = UserProfileSerializer(read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'sos_request', 'driver', 'mechanic_profile', 'rating', 'comment', 'created_at']
        read_only_fields = ['driver', 'created_at']

    def validate(self, data):
        request = self.context['request']
        sos = data['sos_request']
        if sos.user != request.user:
            raise serializers.ValidationError('You can only review your own SOS requests.')
        if sos.status != 'COMPLETED':
            raise serializers.ValidationError('SOS must be COMPLETED before review.')
        if hasattr(sos, 'review'):
            raise serializers.ValidationError('This SOS request has already been reviewed.')
        return data

    def create(self, validated_data):
        validated_data['driver'] = self.context['request'].user
        return super().create(validated_data)
