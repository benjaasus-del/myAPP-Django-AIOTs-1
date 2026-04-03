import uuid

from django.db import models
from django.utils import timezone


class Board(models.Model):
	board_id = models.CharField(max_length=64, unique=True)
	name = models.CharField(max_length=128, blank=True)
	firmware = models.CharField(max_length=32, blank=True)
	ip_address = models.GenericIPAddressField(null=True, blank=True)
	is_online = models.BooleanField(default=False)
	last_seen = models.DateTimeField(null=True, blank=True)
	uptime = models.PositiveIntegerField(default=0)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ["board_id"]

	def __str__(self):
		return self.name or self.board_id

	@property
	def latest_log(self):
		logs = getattr(self, "prefetched_telemetry_logs", None)
		if logs is not None:
			return logs[0] if logs else None
		return self.telemetry_logs.order_by("-received_at").first()


class TelemetryLog(models.Model):
	board = models.ForeignKey(
		Board,
		on_delete=models.CASCADE,
		related_name="telemetry_logs",
	)
	received_at = models.DateTimeField(default=timezone.now, db_index=True)
	water_temp = models.FloatField(null=True, blank=True)
	air_temp = models.FloatField(null=True, blank=True)
	air_humidity = models.FloatField(null=True, blank=True)
	rssi = models.IntegerField(null=True, blank=True)
	relay1_pump = models.BooleanField(default=False)
	relay2_fan = models.BooleanField(default=False)
	relay3_heater = models.BooleanField(default=False)

	class Meta:
		ordering = ["-received_at"]
		indexes = [
			models.Index(fields=["board", "-received_at"]),
		]

	def __str__(self):
		return f"{self.board.board_id} @ {self.received_at:%Y-%m-%d %H:%M:%S}"


class RelayCommand(models.Model):
	COMMAND_RELAY = "relay_control"
	COMMAND_REBOOT = "reboot"
	COMMAND_PING = "ping"
	DELIVERY_PENDING = "pending"
	DELIVERY_SENT = "sent"
	DELIVERY_ACK = "ack"
	DELIVERY_FAILED = "failed"
	DELIVERY_TIMEOUT = "timeout"
	COMMAND_CHOICES = [
		(COMMAND_RELAY, "Relay Control"),
		(COMMAND_REBOOT, "Reboot"),
		(COMMAND_PING, "Ping"),
	]
	DELIVERY_STATUS_CHOICES = [
		(DELIVERY_PENDING, "Pending"),
		(DELIVERY_SENT, "Sent"),
		(DELIVERY_ACK, "Acknowledged"),
		(DELIVERY_FAILED, "Failed"),
		(DELIVERY_TIMEOUT, "Timeout"),
	]

	board = models.ForeignKey(
		Board,
		on_delete=models.CASCADE,
		related_name="relay_commands",
	)
	sent_at = models.DateTimeField(auto_now_add=True)
	command_id = models.UUIDField(default=uuid.uuid4, editable=False, db_index=True)
	command = models.CharField(max_length=32, choices=COMMAND_CHOICES)
	payload = models.JSONField()
	sent_by = models.CharField(max_length=128, blank=True)
	delivery_status = models.CharField(
		max_length=16,
		choices=DELIVERY_STATUS_CHOICES,
		default=DELIVERY_PENDING,
	)
	ack_at = models.DateTimeField(null=True, blank=True)
	ack_payload = models.JSONField(null=True, blank=True)
	error_message = models.TextField(blank=True)

	class Meta:
		ordering = ["-sent_at"]

	def __str__(self):
		return f"{self.command} -> {self.board.board_id}"
