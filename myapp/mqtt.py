import json
import logging
import threading
import time
from typing import Any

import paho.mqtt.client as mqtt
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .models import Board, TelemetryLog

logger = logging.getLogger(__name__)
_listener_lock = threading.Lock()
_listener_started = False


def _topic_root() -> str:
    return settings.MQTT_TOPIC_ROOT.strip("/")


def _allowed_board_ids() -> set[str]:
    return set(getattr(settings, "MQTT_ALLOWED_BOARD_IDS", []))


def telemetry_topic_pattern() -> str:
    return f"{_topic_root()}/+/telemetry"


def status_topic_pattern() -> str:
    return f"{_topic_root()}/+/status"


def control_topic(board_id: str) -> str:
    return f"{_topic_root()}/{board_id}/control"


def _build_client(client_id_suffix: str = "listener") -> mqtt.Client:
    client_id = f"{settings.MQTT_CLIENT_ID}-{client_id_suffix}"
    client = mqtt.Client(client_id=client_id)
    if settings.MQTT_USERNAME:
        client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD or None)
    return client


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "on", "yes"}


def process_mqtt_message(topic: str, payload_bytes: bytes) -> None:
    close_old_connections()

    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != _topic_root():
        logger.debug("Ignoring topic outside SmartFarm pattern: %s", topic)
        return

    board_id = parts[1]
    topic_type = parts[2]

    allowed_board_ids = _allowed_board_ids()
    if allowed_board_ids and board_id not in allowed_board_ids:
        logger.debug("Ignoring board '%s' not in allowed list", board_id)
        return

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except json.JSONDecodeError:
        logger.warning("Invalid JSON payload on topic %s", topic)
        return

    board, _ = Board.objects.get_or_create(board_id=board_id)
    now = timezone.now()

    if topic_type == "telemetry":
        sensors = payload.get("sensors") or {}
        relays = payload.get("relays") or {}

        TelemetryLog.objects.create(
            board=board,
            received_at=now,
            water_temp=sensors.get("water_temp"),
            air_temp=sensors.get("air_temp"),
            air_humidity=sensors.get("air_humidity"),
            rssi=payload.get("rssi"),
            relay1_pump=_coerce_bool(relays.get("relay1_pump")),
            relay2_fan=_coerce_bool(relays.get("relay2_fan")),
            relay3_heater=_coerce_bool(relays.get("relay3_heater")),
        )
        Board.objects.filter(pk=board.pk).update(is_online=True, last_seen=now)
        return

    if topic_type == "status":
        Board.objects.filter(pk=board.pk).update(
            is_online=payload.get("status", "offline") == "online",
            last_seen=now,
            firmware=payload.get("firmware", board.firmware),
            ip_address=payload.get("ip") or board.ip_address,
            uptime=payload.get("uptime") or 0,
        )
        return

    logger.debug("Ignoring unsupported topic type %s", topic_type)


def publish_control_command(board_id: str, payload: dict[str, Any]) -> None:
    client = _build_client("publisher")
    try:
        client.connect(settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT, keepalive=settings.MQTT_KEEPALIVE)
        client.loop_start()
        info = client.publish(control_topic(board_id), json.dumps(payload), qos=1, retain=False)
        info.wait_for_publish(timeout=5)
        if not info.is_published():
            raise RuntimeError("MQTT publish timed out")
    finally:
        client.loop_stop()
        client.disconnect()


class MQTTListener:
    def __init__(self) -> None:
        self.client = _build_client("subscriber")
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect

    def on_connect(self, client, userdata, flags, rc):
        if rc != 0:
            logger.error("MQTT connection failed with rc=%s", rc)
            return
        client.subscribe(telemetry_topic_pattern(), qos=0)
        client.subscribe(status_topic_pattern(), qos=1)
        logger.info("MQTT connected and subscribed to SmartFarm topics")

    def on_message(self, client, userdata, message):
        process_mqtt_message(message.topic, message.payload)

    def on_disconnect(self, client, userdata, rc):
        if rc != 0:
            logger.warning("MQTT disconnected unexpectedly with rc=%s", rc)

    def serve_forever(self) -> None:
        while True:
            try:
                logger.info(
                    "Connecting MQTT listener to %s:%s",
                    settings.MQTT_BROKER_HOST,
                    settings.MQTT_BROKER_PORT,
                )
                self.client.connect(
                    settings.MQTT_BROKER_HOST,
                    settings.MQTT_BROKER_PORT,
                    keepalive=settings.MQTT_KEEPALIVE,
                )
                self.client.loop_forever(retry_first_connection=True)
            except Exception:
                logger.exception("MQTT listener crashed; retrying in 5 seconds")
                time.sleep(5)


def start_mqtt_listener() -> None:
    global _listener_started

    with _listener_lock:
        if _listener_started:
            return
        thread = threading.Thread(target=MQTTListener().serve_forever, daemon=True, name="smartfarm-mqtt")
        thread.start()
        _listener_started = True
        logger.info("Started background MQTT listener thread")
