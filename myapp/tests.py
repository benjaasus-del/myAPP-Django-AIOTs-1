from django.test import TestCase, override_settings

from .models import Board, RelayCommand, TelemetryLog
from .mqtt import process_mqtt_message


class MQTTMessageProcessingTests(TestCase):
	def test_telemetry_payload_creates_board_and_log(self):
		topic = "smartfarm/ESP32-FARM-001/telemetry"
		payload = b'{"board_id":"ESP32-FARM-001","rssi":-65,"sensors":{"water_temp":28.5,"air_temp":32.1,"air_humidity":65.0},"relays":{"relay1_pump":true,"relay2_fan":false,"relay3_heater":true}}'

		process_mqtt_message(topic, payload)

		board = Board.objects.get(board_id="ESP32-FARM-001")
		latest = board.telemetry_logs.first()
		self.assertTrue(board.is_online)
		self.assertIsNotNone(board.last_seen)
		self.assertEqual(latest.water_temp, 28.5)
		self.assertEqual(latest.air_temp, 32.1)
		self.assertEqual(latest.air_humidity, 65.0)
		self.assertEqual(latest.rssi, -65)
		self.assertTrue(latest.relay1_pump)
		self.assertFalse(latest.relay2_fan)
		self.assertTrue(latest.relay3_heater)

	def test_status_payload_updates_board_state(self):
		board = Board.objects.create(board_id="ESP32-FARM-001")

		process_mqtt_message(
			"smartfarm/ESP32-FARM-001/status",
			b'{"board_id":"ESP32-FARM-001","status":"online","ip":"192.168.1.100","firmware":"1.0.0","uptime":3600}',
		)

		board.refresh_from_db()
		self.assertTrue(board.is_online)
		self.assertEqual(board.ip_address, "192.168.1.100")
		self.assertEqual(board.firmware, "1.0.0")
		self.assertEqual(board.uptime, 3600)


@override_settings(MQTT_AUTO_START=False)
class DashboardViewTests(TestCase):
	def test_landing_page_renders_board_data(self):
		board = Board.objects.create(board_id="ESP32-FARM-001", is_online=True)
		TelemetryLog.objects.create(board=board, water_temp=27.0, air_temp=31.0, air_humidity=70.0)

		response = self.client.get("/")

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "ESP32-FARM-001")
		self.assertContains(response, "27.0")

	def test_relay_control_creates_command_record(self):
		board = Board.objects.create(board_id="ESP32-FARM-001")

		with self.settings(MQTT_BROKER_HOST="localhost"):
			from unittest.mock import patch

			with patch("myapp.views.publish_control_command"):
				response = self.client.post(
					f"/api/boards/{board.board_id}/control/relay/",
					{
						"relay1_pump": "on",
						"relay2_fan": "",
						"relay3_heater": "on",
					},
				)

		self.assertEqual(response.status_code, 302)
		command = RelayCommand.objects.get(board=board)
		self.assertEqual(command.command, RelayCommand.COMMAND_RELAY)
		self.assertTrue(command.payload["relays"]["relay1_pump"])
		self.assertFalse(command.payload["relays"]["relay2_fan"])
		self.assertTrue(command.payload["relays"]["relay3_heater"])
