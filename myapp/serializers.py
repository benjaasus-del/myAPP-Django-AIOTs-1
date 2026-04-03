from rest_framework import serializers
from .models import Board, TelemetryLog, RelayCommand


class BoardSerializer(serializers.ModelSerializer):
    latest_telemetry = serializers.SerializerMethodField()

    class Meta:
        model = Board
        fields = [
            'id',
            'board_id',
            'name',
            'firmware',
            'ip_address',
            'is_online',
            'last_seen',
            'uptime',
            'created_at',
            'updated_at',
            'latest_telemetry',
        ]
        read_only_fields = [
            'id',
            'is_online',
            'last_seen',
            'uptime',
            'created_at',
            'updated_at',
        ]

    def get_latest_telemetry(self, obj):
        latest = obj.latest_log
        if latest:
            return TelemetryLogSerializer(latest).data
        return None


class TelemetryLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = TelemetryLog
        fields = [
            'id',
            'board',
            'received_at',
            'water_temp',
            'air_temp',
            'air_humidity',
            'rssi',
            'relay1_pump',
            'relay2_fan',
            'relay3_heater',
        ]
        read_only_fields = ['id', 'board', 'received_at']


class RelayCommandSerializer(serializers.ModelSerializer):
    class Meta:
        model = RelayCommand
        fields = [
            'id',
            'board',
            'sent_at',
            'command',
            'payload',
            'sent_by',
        ]
        read_only_fields = ['id', 'board', 'sent_at']


class RelayControlPayloadSerializer(serializers.Serializer):
    """Serializer สำหรับ payload ควบคุม relay"""
    relay1_pump = serializers.BooleanField(required=False)
    relay2_fan = serializers.BooleanField(required=False)
    relay3_heater = serializers.BooleanField(required=False)


class TelemetryHistorySerializer(serializers.ModelSerializer):
    """Serializer สำหรับประวัติ telemetry ด้วย pagination"""
    class Meta:
        model = TelemetryLog
        fields = [
            'id',
            'received_at',
            'water_temp',
            'air_temp',
            'air_humidity',
            'rssi',
            'relay1_pump',
            'relay2_fan',
            'relay3_heater',
        ]
