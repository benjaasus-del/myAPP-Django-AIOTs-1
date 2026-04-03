from django.contrib import admin
from .models import Board, TelemetryLog, RelayCommand


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    list_display = (
        'board_id',
        'name',
        'is_online',
        'last_seen',
        'firmware',
        'ip_address',
        'uptime',
    )
    list_filter = ('is_online', 'created_at', 'updated_at')
    search_fields = ('board_id', 'name', 'ip_address')
    readonly_fields = ('created_at', 'updated_at', 'last_seen')

    fieldsets = (
        ('Board Information', {
            'fields': ('board_id', 'name', 'firmware', 'ip_address'),
        }),
        ('Status', {
            'fields': ('is_online', 'last_seen', 'uptime'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )


@admin.register(TelemetryLog)
class TelemetryLogAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'board',
        'received_at',
        'water_temp',
        'air_temp',
        'air_humidity',
        'relay1_pump',
        'relay2_fan',
        'relay3_heater',
    )
    list_filter = ('board', 'received_at', 'relay1_pump', 'relay2_fan', 'relay3_heater')
    search_fields = ('board__board_id',)
    readonly_fields = ('received_at',)
    date_hierarchy = 'received_at'

    fieldsets = (
        ('Board Info', {
            'fields': ('board', 'received_at'),
        }),
        ('Sensor Data', {
            'fields': ('water_temp', 'air_temp', 'air_humidity', 'rssi'),
        }),
        ('Relay Status', {
            'fields': ('relay1_pump', 'relay2_fan', 'relay3_heater'),
        }),
    )

    def has_add_permission(self, request):
        # ห้าม add ด้วย admin เพราะ data มาจาก MQTT เท่านั้น
        return False


@admin.register(RelayCommand)
class RelayCommandAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'board',
        'sent_at',
        'command',
        'sent_by',
    )
    list_filter = ('board', 'sent_at', 'command')
    search_fields = ('board__board_id', 'sent_by', 'command')
    readonly_fields = ('sent_at', 'payload')

    fieldsets = (
        ('Command Info', {
            'fields': ('board', 'command', 'sent_by', 'sent_at'),
        }),
        ('Payload', {
            'fields': ('payload',),
        }),
    )

    def has_add_permission(self, request):
        # ห้าม add ด้วย admin เพราะ commands มาจาก API เท่านั้น
        return False
