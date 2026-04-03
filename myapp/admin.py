from django.contrib import admin, messages
from django.utils import timezone

from .models import Board, TelemetryLog, RelayCommand
from .mqtt import publish_control_command


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    change_form_template = 'admin/myapp/board/change_form.html'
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
    actions = ('action_ping_board', 'action_reboot_board')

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

    @staticmethod
    def _parse_bool(value):
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        return str(value).strip().lower() in {'1', 'true', 'on', 'yes'}

    def _send_command(self, request, board, command, payload):
        relay_command = RelayCommand.objects.create(
            board=board,
            command=command,
            payload=payload,
            sent_by=request.user.get_username() or 'admin',
            delivery_status=RelayCommand.DELIVERY_PENDING,
        )
        try:
            publish_control_command(board.board_id, payload)
            relay_command.delivery_status = RelayCommand.DELIVERY_SENT
            relay_command.error_message = ''
            relay_command.save(update_fields=['delivery_status', 'error_message'])

            if command == RelayCommand.COMMAND_RELAY:
                self._create_optimistic_relay_snapshot(board, payload.get('relays', {}))

            messages.success(request, f"Sent {command} command to {board.board_id}")
            return True
        except Exception as exc:
            relay_command.delivery_status = RelayCommand.DELIVERY_FAILED
            relay_command.error_message = str(exc)
            relay_command.save(update_fields=['delivery_status', 'error_message'])
            messages.error(request, f"MQTT publish failed for {board.board_id}: {exc}")
            return False

    def _create_optimistic_relay_snapshot(self, board, relays):
        """Create immediate local relay-state snapshot so admin UI reflects command instantly."""
        latest = board.latest_log
        TelemetryLog.objects.create(
            board=board,
            received_at=timezone.now(),
            water_temp=latest.water_temp if latest else None,
            air_temp=latest.air_temp if latest else None,
            air_humidity=latest.air_humidity if latest else None,
            rssi=latest.rssi if latest else None,
            relay1_pump=bool(relays.get('relay1_pump', False)),
            relay2_fan=bool(relays.get('relay2_fan', False)),
            relay3_heater=bool(relays.get('relay3_heater', False)),
        )

    @admin.action(description='Ping selected boards')
    def action_ping_board(self, request, queryset):
        sent_count = 0
        for board in queryset:
            payload = {'command': RelayCommand.COMMAND_PING}
            if self._send_command(request, board, RelayCommand.COMMAND_PING, payload):
                sent_count += 1
        if sent_count:
            self.message_user(request, f"Ping sent to {sent_count} board(s).", level=messages.SUCCESS)

    @admin.action(description='Reboot selected boards')
    def action_reboot_board(self, request, queryset):
        sent_count = 0
        for board in queryset:
            payload = {'command': RelayCommand.COMMAND_REBOOT}
            if self._send_command(request, board, RelayCommand.COMMAND_REBOOT, payload):
                sent_count += 1
        if sent_count:
            self.message_user(request, f"Reboot sent to {sent_count} board(s).", level=messages.SUCCESS)

    def response_change(self, request, obj):
        if '_send_ping' in request.POST:
            payload = {'command': RelayCommand.COMMAND_PING}
            self._send_command(request, obj, RelayCommand.COMMAND_PING, payload)
            return super().response_change(request, obj)

        if '_send_reboot' in request.POST:
            payload = {'command': RelayCommand.COMMAND_REBOOT}
            self._send_command(request, obj, RelayCommand.COMMAND_REBOOT, payload)
            return super().response_change(request, obj)

        if '_send_relay' in request.POST:
            payload = {
                'command': RelayCommand.COMMAND_RELAY,
                'relays': {
                    'relay1_pump': self._parse_bool(request.POST.get('relay1_pump')),
                    'relay2_fan': self._parse_bool(request.POST.get('relay2_fan')),
                    'relay3_heater': self._parse_bool(request.POST.get('relay3_heater')),
                },
            }
            self._send_command(request, obj, RelayCommand.COMMAND_RELAY, payload)
            return super().response_change(request, obj)

        return super().response_change(request, obj)

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        relay_defaults = {
            'relay1_pump': False,
            'relay2_fan': False,
            'relay3_heater': False,
        }

        if obj:
            latest = obj.latest_log
            if latest:
                relay_defaults.update(
                    {
                        'relay1_pump': bool(latest.relay1_pump),
                        'relay2_fan': bool(latest.relay2_fan),
                        'relay3_heater': bool(latest.relay3_heater),
                    }
                )

        if request.method == 'POST':
            relay_defaults.update(
                {
                    'relay1_pump': self._parse_bool(request.POST.get('relay1_pump')),
                    'relay2_fan': self._parse_bool(request.POST.get('relay2_fan')),
                    'relay3_heater': self._parse_bool(request.POST.get('relay3_heater')),
                }
            )

        context.update(relay_defaults)
        return super().render_change_form(request, context, add, change, form_url, obj)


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
