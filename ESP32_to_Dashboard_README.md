# SmartFarm ESP32 Firmware v1.0.0

Firmware สำหรับ ESP32 ที่ทำหน้าที่อ่านค่า sensor, ควบคุม relay และส่งข้อมูลผ่าน MQTT  
เอกสารนี้ครอบคลุมโครงสร้างทั้งหมดเพื่อใช้เป็นแนวทางการสร้าง **Django Smart Farm Dashboard**

---

## สารบัญ

1. [โครงสร้างโปรเจกต์](#โครงสร้างโปรเจกต์)
2. [Hardware & GPIO](#hardware--gpio)
3. [Sensor ที่ใช้งาน](#sensor-ที่ใช้งาน)
4. [การเชื่อมต่อ WiFi](#การเชื่อมต่อ-wifi)
5. [MQTT Protocol](#mqtt-protocol)
6. [MQTT Topics & Payload Schema](#mqtt-topics--payload-schema)
7. [Relay Control](#relay-control)
8. [OLED Display Layout](#oled-display-layout)
9. [Timing / Intervals](#timing--intervals)
10. [Sensor Simulation Mode](#sensor-simulation-mode)
11. [แนวทางออกแบบ Django Dashboard](#แนวทางออกแบบ-django-dashboard)
12. [Django Data Models](#django-data-models)
13. [Django MQTT Consumer (paho-mqtt)](#django-mqtt-consumer-paho-mqtt)
14. [REST API Endpoints ที่ควรสร้าง](#rest-api-endpoints-ที่ควรสร้าง)
15. [WebSocket (Django Channels)](#websocket-django-channels)
16. [UI Dashboard Components](#ui-dashboard-components)
17. [Tech Stack แนะนำ](#tech-stack-แนะนำ)
18. [Environment Variables](#environment-variables)

---

## โครงสร้างโปรเจกต์

```
esp32-firmware-V1.0/
├── platformio.ini          # PlatformIO build config
├── include/
│   ├── config.h            # ค่าคงที่ทั้งหมด (WiFi, MQTT, GPIO, Timing)
│   ├── sensors.h           # struct SensorData + function declarations
│   ├── mqtt_client.h       # MQTT function declarations
│   ├── relay_control.h     # Relay function declarations
│   └── display.h           # OLED function declarations
└── src/
    ├── main.cpp            # Setup + main loop (WiFi / MQTT / Telemetry)
    ├── sensors.cpp         # DS18B20 + XY-MD03 Modbus RTU
    ├── mqtt_client.cpp     # PubSubClient + JSON publish/subscribe
    ├── relay_control.cpp   # GPIO relay driver (Active LOW)
    └── display.cpp         # OLED SSD1306 128×64 driver
```

### Dependencies (PlatformIO lib_deps)

| Library | Version | ใช้งาน |
|---|---|---|
| knolleary/PubSubClient | ^2.8 | MQTT client |
| bblanchon/ArduinoJson | ^7.3 | JSON serialize/deserialize |
| paulstoffregen/OneWire | ^2.3 | DS18B20 protocol |
| milesburton/DallasTemperature | ^3.11 | DS18B20 driver |
| 4-20ma/ModbusMaster | ^2.0 | Modbus RTU (XY-MD03) |
| adafruit/Adafruit SSD1306 | ^2.5 | OLED driver |
| adafruit/Adafruit GFX Library | ^1.11 | OLED graphics |

---

## Hardware & GPIO

| GPIO | หน้าที่ | รายละเอียด |
|---|---|---|
| GPIO 14 | DS18B20 Data (OneWire) | Water Temperature sensor |
| GPIO 1 (TX0) | RS485 TX (Serial0) | XY-MD03 Modbus RTU ผ่าน MAX13487 |
| GPIO 3 (RX0) | RS485 RX (Serial0) | XY-MD03 Modbus RTU ผ่าน MAX13487 |
| GPIO 17 | Relay 1 - Water Pump | Active LOW (LOW = เปิดปั๊ม) |
| GPIO 16 | Relay 2 - Fan | Active LOW (LOW = เปิดพัดลม) |
| GPIO 4 | Relay 3 - Heater | Active LOW (LOW = เปิดเครื่องทำความร้อน) |
| GPIO 21 | OLED SDA (I2C) | SSD1306 128×64 |
| GPIO 22 | OLED SCL (I2C) | SSD1306 128×64 |

**หมายเหตุ:** Serial0 (GPIO1/3) ถูกใช้สำหรับ Modbus RTU → USB Serial debugging ไม่พร้อมใช้งาน

---

## Sensor ที่ใช้งาน

### 1. DS18B20 — อุณหภูมิน้ำ (Water Temperature)

- **Protocol:** OneWire บน GPIO 14
- **Resolution:** 11-bit (~375ms conversion time)
- **ค่าที่อ่านได้:** อุณหภูมิ °C ทศนิยม 1 ตำแหน่ง
- **Validation:** ค่า `85.0°C` = power-on default (invalid), `DEVICE_DISCONNECTED_C (-127)` = ไม่มี sensor
- **Field:** `water_temp` (float, °C)

### 2. XY-MD03 — อุณหภูมิอากาศ + ความชื้น (Air Temp + Humidity)

- **Protocol:** Modbus RTU via RS485 (MAX13487 auto-direction, ไม่ต้องการ DE pin)
- **Baud Rate:** 9600 bps, 8N1
- **Slave Address:** 0x01
- **Registers (Function Code 04 - Read Input Registers):**

| Register | ค่า | Field |
|---|---|---|
| 0x0001 | Temperature × 10 | `air_temp` (หาร 10 = °C) |
| 0x0002 | Humidity × 10 | `air_humidity` (หาร 10 = %) |

- **Fields:** `air_temp` (float, °C), `air_humidity` (float, %)

### SensorData Struct

```cpp
struct SensorData {
  float waterTemp;        // DS18B20 (°C)
  float airTemp;          // XY-MD03 (°C)
  float airHumidity;      // XY-MD03 (%)
  bool  waterTempValid;   // false = sensor error หรือ disconnected
  bool  airTempValid;     // false = Modbus read failed
  bool  airHumidityValid; // false = Modbus read failed
};
```

---

## การเชื่อมต่อ WiFi

- **Mode:** `WIFI_STA` (Station mode)
- **SSID / Password:** กำหนดใน `config.h`
- **Timeout:** 15 วินาที ต่อครั้ง
- **Reconnect:** พยายาม reconnect ทุก 5 วินาทีเมื่อหลุด
- **ลำดับ boot:** `relayInit()` → `displayInit()` → `sensorsInit()` → `wifiConnect()` → `mqttSetup()` → `mqttConnect()`

---

## MQTT Protocol

| พารามิเตอร์ | ค่า |
|---|---|
| Broker | `broker.hivemq.com` (HiveMQ Public Free Broker) |
| Port | `1883` (TCP, ไม่มี TLS) |
| Client ID | `ESP32-FARM-001` (= BOARD_ID) |
| Username / Password | ไม่มี (Public broker) |
| Keep Alive | 60 วินาที |
| Buffer Size | 512 bytes |
| QoS Telemetry | 0 (at most once) |
| QoS Control | 1 (at least once) |
| QoS Status | 1 + retain = true |

### Last Will and Testament (LWT)

เมื่อ board หลุดการเชื่อมต่อโดยไม่ตั้งใจ broker จะ publish LWT ไปที่ `TOPIC_STATUS` อัตโนมัติ:

```json
{
  "board_id": "ESP32-FARM-001",
  "status": "offline",
  "timestamp": 123456
}
```

---

## MQTT Topics & Payload Schema

### Topic Pattern

```
smartfarm/{board_id}/telemetry   ← ESP32 publish sensor+relay ทุก 10 วินาที
smartfarm/{board_id}/status      ← ESP32 publish heartbeat ทุก 30 วินาที (retained)
smartfarm/{board_id}/control     ← Dashboard publish คำสั่งควบคุม → ESP32 subscribe
```

ตัวอย่าง board_id = `ESP32-FARM-001`:
```
smartfarm/ESP32-FARM-001/telemetry
smartfarm/ESP32-FARM-001/status
smartfarm/ESP32-FARM-001/control
```

---

### 1. Telemetry Payload

**Topic:** `smartfarm/{board_id}/telemetry`  
**Direction:** ESP32 → Dashboard  
**Interval:** ทุก 10 วินาที  
**QoS:** 0, retain = false

```json
{
  "board_id": "ESP32-FARM-001",
  "timestamp": 123456,
  "rssi": -65,
  "sensors": {
    "water_temp": 28.5,
    "air_temp": 32.1,
    "air_humidity": 65.0
  },
  "relays": {
    "relay1_pump": false,
    "relay2_fan": true,
    "relay3_heater": false
  }
}
```

| Field | Type | Unit | รายละเอียด |
|---|---|---|---|
| `board_id` | string | - | Device identifier |
| `timestamp` | integer | ms | `millis()` ของ ESP32 (ไม่ใช่ Unix time) |
| `rssi` | integer | dBm | WiFi signal strength |
| `sensors.water_temp` | float | °C | อุณหภูมิน้ำ (DS18B20) — อาจไม่มีถ้า sensor error |
| `sensors.air_temp` | float | °C | อุณหภูมิอากาศ (XY-MD03) — อาจไม่มีถ้า Modbus error |
| `sensors.air_humidity` | float | % | ความชื้นสัมพัทธ์ (XY-MD03) — อาจไม่มีถ้า Modbus error |
| `relays.relay1_pump` | boolean | - | สถานะปั๊มน้ำ |
| `relays.relay2_fan` | boolean | - | สถานะพัดลม |
| `relays.relay3_heater` | boolean | - | สถานะเครื่องทำความร้อน |

> **หมายเหตุ:** fields ใน `sensors` อาจไม่มี key ถ้า sensor นั้น invalid (ต้องใช้ `.get()` ใน Python)  
> `timestamp` เป็น milliseconds จาก boot ไม่ใช่ Unix epoch — ควรบันทึก `datetime.utcnow()` ใน backend แทน

---

### 2. Status Payload

**Topic:** `smartfarm/{board_id}/status`  
**Direction:** ESP32 → Dashboard  
**Interval:** ทุก 30 วินาที + ทันทีที่ connect/disconnect  
**QoS:** 1, retain = **true** (broker จะส่งค่าล่าสุดให้ subscriber ใหม่ทันที)

```json
{
  "board_id": "ESP32-FARM-001",
  "status": "online",
  "ip": "192.168.1.100",
  "firmware": "1.0.0",
  "uptime": 3600,
  "timestamp": 3600000
}
```

| Field | Type | รายละเอียด |
|---|---|---|
| `board_id` | string | Device identifier |
| `status` | string | `"online"` หรือ `"offline"` |
| `ip` | string | IP address ใน LAN (ไม่มีใน LWT payload) |
| `firmware` | string | Firmware version (ไม่มีใน LWT payload) |
| `uptime` | integer | วินาที นับจาก boot |
| `timestamp` | integer | `millis()` ms |

---

### 3. Control Payload

**Topic:** `smartfarm/{board_id}/control`  
**Direction:** Dashboard → ESP32  
**QoS:** 1  
**ESP32 action:** รับ JSON แล้วแปลงเป็น command

#### 3a. relay_control — สั่ง ON/OFF relay

```json
{
  "command": "relay_control",
  "relays": {
    "relay1_pump": true,
    "relay2_fan": false,
    "relay3_heater": false
  }
}
```

- ESP32 จะตอบกลับด้วย telemetry ทันทีหลังรับคำสั่ง (sync state)
- ไม่จำเป็นต้องส่งทุก field — ส่งเฉพาะ relay ที่ต้องการเปลี่ยนได้

#### 3b. reboot — สั่ง restart ESP32

```json
{
  "command": "reboot"
}
```

- ESP32 จะ publish `status: "offline"` ก่อน restart

#### 3c. ping — ตรวจสอบว่า board ยังออนไลน์

```json
{
  "command": "ping"
}
```

- ESP32 จะตอบกลับด้วย `status: "online"` ผ่าน TOPIC_STATUS

---

## Relay Control

| Relay | GPIO | หน้าที่ | Logic |
|---|---|---|---|
| relay1_pump | 17 | Water Pump | Active LOW (false = เปิด, true = ปิด ที่ GPIO level) |
| relay2_fan | 16 | Fan | Active LOW |
| relay3_heater | 4 | Heater | Active LOW |

> **ตรรกะ:** `RELAY_ACTIVE_HIGH = false` → `digitalWrite(LOW)` = relay **เปิด**  
> ใน payload `relay1_pump: true` = ปั๊มทำงาน (ON state ใน logic ระดับ application)

---

## OLED Display Layout

จอ SSD1306 ขนาด 128×64 pixels, I2C address 0x3C

```
┌─────────────────────────────────────────┐
│ SmartFarm         W:OK  M:OK            │ ← y=0  (status header)
├─────────────────────────────────────────┤ ← y=9  (divider)
│ H2O  28.5C                              │ ← y=11 (water temp, font size 2)
│ Air:32.1C        Hum:65%                │ ← y=29 (air temp + humidity)
├─────────────────────────────────────────┤ ← y=38 (divider)
│ ┌────────┐  ┌────────┐  ┌────────┐     │
│ │  Pump  │  │  Fan   │  │  Heat  │     │ ← relay labels
│ │   ON   │  │  OFF   │  │  OFF   │     │ ← relay states
│ └────────┘  └────────┘  └────────┘     │ ← y=43..62
└─────────────────────────────────────────┘
```

- **W:OK / W:--** = WiFi connected / disconnected
- **M:OK / M:--** = MQTT connected / disconnected
- Relay **ON** = filled white box + black text
- Relay **OFF** = empty box outline + white text

---

## Timing / Intervals

| ฟังก์ชัน | Interval | รายละเอียด |
|---|---|---|
| `mqttPublishTelemetry()` | 10,000 ms | อ่าน sensor + publish MQTT |
| `displayUpdate()` | 2,000 ms | อัปเดต OLED |
| `mqttPublishStatus()` | 30,000 ms | Heartbeat "online" |
| WiFi/MQTT reconnect | 5,000 ms | พยายาม reconnect เมื่อหลุด |

---

## Sensor Simulation Mode

เมื่อ `#define SIMULATE_SENSORS` เปิดใน `config.h`:

- DS18B20 อ่านค่าไม่ได้ → สุ่มค่าในช่วง `20.0–35.0°C`
- XY-MD03 อ่านค่าไม่ได้ → สุ่มอุณหภูมิ `25.0–40.0°C`, ความชื้น `40.0–90.0%`
- ใช้ `esp_random()` สุ่มค่า ทศนิยม 1 ตำแหน่ง
- **Dashboard ควรรองรับ simulated data ได้เหมือน real data**

---

## แนวทางออกแบบ Django Dashboard

### Architecture Overview

```
[ESP32 Firmware]
      │
      │  MQTT publish (telemetry / status)
      ▼
[HiveMQ Public Broker broker.hivemq.com:1883]
      │
      │  MQTT subscribe
      ▼
[Django Backend]
  ├── paho-mqtt subscriber (background thread / management command)
  │     ├── parse JSON payload
  │     ├── save to PostgreSQL / SQLite
  │     └── push to Django Channels (WebSocket)
  ├── Django REST Framework (API)
  │     ├── GET  /api/boards/              ← รายการ board ทั้งหมด
  │     ├── GET  /api/boards/{id}/         ← ข้อมูล board + status ล่าสุด
  │     ├── GET  /api/boards/{id}/telemetry/ ← ประวัติ sensor data
  │     └── POST /api/boards/{id}/control/ ← ส่งคำสั่งไปยัง ESP32
  ├── Django Channels (WebSocket)
  │     └── ws://dashboard/ws/boards/{id}/ ← real-time data push
  └── Django Views (HTML Dashboard)
        └── Jinja2 / Django Templates + Chart.js / HTMX
```

---

## Django Data Models

```python
# models.py

from django.db import models
from django.utils import timezone


class Board(models.Model):
    """ตัวแทนของ ESP32 device แต่ละตัว"""
    board_id   = models.CharField(max_length=64, unique=True)   # "ESP32-FARM-001"
    name       = models.CharField(max_length=128, blank=True)   # ชื่อที่ตั้งให้
    firmware   = models.CharField(max_length=32, blank=True)    # "1.0.0"
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    is_online  = models.BooleanField(default=False)
    last_seen  = models.DateTimeField(null=True, blank=True)
    uptime     = models.PositiveIntegerField(default=0)         # seconds
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.board_id


class TelemetryLog(models.Model):
    """บันทึกข้อมูล sensor และ relay state ทุกครั้งที่รับ MQTT"""
    board       = models.ForeignKey(Board, on_delete=models.CASCADE,
                                    related_name='telemetry_logs')
    received_at = models.DateTimeField(default=timezone.now, db_index=True)

    # Sensor values (nullable เมื่อ sensor error)
    water_temp    = models.FloatField(null=True, blank=True)   # °C
    air_temp      = models.FloatField(null=True, blank=True)   # °C
    air_humidity  = models.FloatField(null=True, blank=True)   # %
    rssi          = models.IntegerField(null=True, blank=True) # dBm

    # Relay states
    relay1_pump   = models.BooleanField(default=False)
    relay2_fan    = models.BooleanField(default=False)
    relay3_heater = models.BooleanField(default=False)

    class Meta:
        ordering = ['-received_at']
        indexes  = [models.Index(fields=['board', '-received_at'])]


class RelayCommand(models.Model):
    """บันทึกคำสั่งที่ Dashboard ส่งไปยัง ESP32"""
    board       = models.ForeignKey(Board, on_delete=models.CASCADE,
                                    related_name='relay_commands')
    sent_at     = models.DateTimeField(auto_now_add=True)
    command     = models.CharField(max_length=32)              # "relay_control", "reboot", "ping"
    payload     = models.JSONField()                           # full JSON payload ที่ส่งไป
    sent_by     = models.CharField(max_length=128, blank=True) # username หรือ "system"
```

---

## Django MQTT Consumer (paho-mqtt)

```python
# mqtt_subscriber.py  (รันเป็น management command หรือ background thread)
# pip install paho-mqtt

import json
import paho.mqtt.client as mqtt
from django.utils import timezone

BROKER_HOST = "broker.hivemq.com"
BROKER_PORT = 1883
TOPIC_WILDCARD = "smartfarm/+/telemetry"  # subscribe ทุก board
STATUS_WILDCARD = "smartfarm/+/status"


def on_connect(client, userdata, flags, rc):
    client.subscribe(TOPIC_WILDCARD, qos=0)
    client.subscribe(STATUS_WILDCARD, qos=1)


def on_message(client, userdata, msg):
    topic = msg.topic
    try:
        payload = json.loads(msg.payload.decode())
    except json.JSONDecodeError:
        return

    parts = topic.split("/")
    # parts = ["smartfarm", "{board_id}", "{type}"]
    if len(parts) != 3:
        return

    board_id   = parts[1]
    topic_type = parts[2]

    from boards.models import Board, TelemetryLog  # import ใน function เพื่อหลีก circular import

    board, _ = Board.objects.get_or_create(board_id=board_id)

    if topic_type == "telemetry":
        sensors = payload.get("sensors", {})
        relays  = payload.get("relays", {})

        TelemetryLog.objects.create(
            board         = board,
            received_at   = timezone.now(),  # ใช้ server time เพราะ ESP32 timestamp เป็น millis()
            water_temp    = sensors.get("water_temp"),
            air_temp      = sensors.get("air_temp"),
            air_humidity  = sensors.get("air_humidity"),
            rssi          = payload.get("rssi"),
            relay1_pump   = relays.get("relay1_pump", False),
            relay2_fan    = relays.get("relay2_fan", False),
            relay3_heater = relays.get("relay3_heater", False),
        )
        board.last_seen = timezone.now()
        board.is_online = True
        board.save(update_fields=["last_seen", "is_online"])

    elif topic_type == "status":
        status = payload.get("status", "offline")
        board.is_online  = (status == "online")
        board.last_seen  = timezone.now()
        board.firmware   = payload.get("firmware", board.firmware)
        board.ip_address = payload.get("ip") or board.ip_address
        board.uptime     = payload.get("uptime", 0)
        board.save(update_fields=["is_online", "last_seen", "firmware", "ip_address", "uptime"])


def start_mqtt():
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_forever()  # blocking — รันใน thread แยก


def publish_control(board_id: str, payload: dict):
    """ส่งคำสั่งไปยัง ESP32"""
    topic = f"smartfarm/{board_id}/control"
    client = mqtt.Client()
    client.connect(BROKER_HOST, BROKER_PORT)
    client.publish(topic, json.dumps(payload), qos=1)
    client.disconnect()
```

---

## REST API Endpoints ที่ควรสร้าง

### Boards

```
GET  /api/boards/
     → รายการ board ทั้งหมด พร้อม is_online, last_seen, ค่า sensor ล่าสุด

GET  /api/boards/{board_id}/
     → ข้อมูล board เดี่ยว + telemetry ล่าสุด 1 รายการ

GET  /api/boards/{board_id}/telemetry/?limit=100&from=2024-01-01T00:00:00Z
     → ประวัติ sensor data (pagination)
     → Response: { count, results: [{received_at, water_temp, air_temp, air_humidity, rssi, relay1_pump, ...}] }

GET  /api/boards/{board_id}/telemetry/latest/
     → ค่า sensor + relay state ล่าสุด 1 รายการ
```

### Control

```
POST /api/boards/{board_id}/control/relay/
     Body: {"relay1_pump": true, "relay2_fan": false, "relay3_heater": false}
     → publish MQTT control payload ไปยัง ESP32
     → บันทึกใน RelayCommand

POST /api/boards/{board_id}/control/reboot/
     → publish {"command": "reboot"}

POST /api/boards/{board_id}/control/ping/
     → publish {"command": "ping"}
```

### MQTT Control Payload ที่ Dashboard ต้องส่ง

```json
// relay_control
{
  "command": "relay_control",
  "relays": {
    "relay1_pump": true,
    "relay2_fan": false,
    "relay3_heater": false
  }
}

// reboot
{ "command": "reboot" }

// ping
{ "command": "ping" }
```

---

## WebSocket (Django Channels)

```python
# consumers.py
# pip install channels channels-redis

import json
from channels.generic.websocket import AsyncWebsocketConsumer

class BoardConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.board_id   = self.scope["url_route"]["kwargs"]["board_id"]
        self.group_name = f"board_{self.board_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def board_telemetry(self, event):
        """รับ telemetry จาก MQTT subscriber แล้ว push ไปยัง browser"""
        await self.send(text_data=json.dumps(event["data"]))

    async def board_status(self, event):
        """รับ status update แล้ว push ไปยัง browser"""
        await self.send(text_data=json.dumps(event["data"]))
```

WebSocket URL: `ws://localhost:8000/ws/boards/ESP32-FARM-001/`

---

## UI Dashboard Components

### หน้าหลัก (Board List)

- ตาราง/การ์ด แสดง board ทั้งหมด
- Badge: `Online` (เขียว) / `Offline` (แดง) ตาม `is_online`
- แสดง `last_seen` เป็น relative time ("2 minutes ago")
- คลิกเข้าดู board detail

### หน้า Board Detail

#### Status Bar
- Board ID, Firmware version, IP address, Uptime
- WiFi RSSI (แสดงเป็น signal bars หรือ dBm)
- MQTT connection status

#### Sensor Cards (real-time ผ่าน WebSocket)
- **Water Temperature** — ค่าตัวเลขขนาดใหญ่ + หน่วย °C + Gauge chart
- **Air Temperature** — ค่าตัวเลข °C
- **Air Humidity** — ค่าตัวเลข % + progress bar
- สีเปลี่ยนตาม threshold (เช่น อุณหภูมิสูงเกิน → แดง)

#### Relay Control Panel
- Toggle switch / Button สำหรับแต่ละ relay
- แสดง state ปัจจุบัน (ON/OFF) sync กับ ESP32

| Relay | ไอคอนแนะนำ | Label |
|---|---|---|
| relay1_pump | 💧 pump icon | Water Pump |
| relay2_fan | 🌀 fan icon | Fan / Ventilation |
| relay3_heater | 🔥 fire icon | Heater |

#### Historical Charts (Chart.js / Recharts)
- Line chart: Water Temp, Air Temp ตามเวลา (เลือกช่วงได้: 1h / 6h / 24h / 7d)
- Line chart: Humidity ตามเวลา
- Relay timeline: แสดงช่วงเวลาที่ relay เปิด/ปิด (gantt-style)

#### Threshold Alerts (optional)
- กำหนด min/max สำหรับแต่ละ sensor
- แสดง alert banner เมื่อเกิน threshold

---

## Tech Stack แนะนำ

### Backend

```
Python 3.11+
Django 5.x
Django REST Framework
Django Channels + channels-redis
paho-mqtt
PostgreSQL (production) / SQLite (development)
Redis (Channel layer + cache)
Celery (optional: scheduled tasks, alert notifications)
```

### Frontend

```
Django Templates + Bootstrap 5
HTMX (real-time update โดยไม่ต้องใช้ React)
Chart.js หรือ ApexCharts (sensor graphs)
Alpine.js (interactive UI components)
```

หรือ Full SPA:
```
React / Vue.js + Tailwind CSS
WebSocket client สำหรับ real-time
axios สำหรับ REST API
```

---

## Environment Variables

```env
# .env สำหรับ Django Dashboard

# Django
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DATABASE_URL=sqlite:///db.sqlite3
# DATABASE_URL=postgresql://user:pass@localhost:5432/smartfarm

# MQTT
MQTT_BROKER_HOST=broker.hivemq.com
MQTT_BROKER_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=

# Redis (สำหรับ Django Channels)
REDIS_URL=redis://localhost:6379/0

# Board config (ถ้า hardcode)
DEFAULT_BOARD_ID=ESP32-FARM-001
```

---

## Quick Reference — MQTT Payload Summary

```
PUBLISH  smartfarm/ESP32-FARM-001/telemetry  (ทุก 10s, QoS 0)
{
  "board_id": "ESP32-FARM-001",
  "timestamp": <millis>,
  "rssi": <dBm>,
  "sensors": {
    "water_temp": <float °C>,       // optional
    "air_temp": <float °C>,         // optional
    "air_humidity": <float %>       // optional
  },
  "relays": {
    "relay1_pump": <bool>,
    "relay2_fan": <bool>,
    "relay3_heater": <bool>
  }
}

PUBLISH  smartfarm/ESP32-FARM-001/status  (ทุก 30s, QoS 1, retain=true)
{
  "board_id": "ESP32-FARM-001",
  "status": "online" | "offline",
  "ip": "<ip>",
  "firmware": "1.0.0",
  "uptime": <seconds>,
  "timestamp": <millis>
}

SUBSCRIBE  smartfarm/ESP32-FARM-001/control  (QoS 1)
{
  "command": "relay_control",
  "relays": { "relay1_pump": <bool>, "relay2_fan": <bool>, "relay3_heater": <bool> }
}
| { "command": "reboot" }
| { "command": "ping" }
```

---

*SmartFarm ESP32 Firmware v1.0.0 — สร้างด้วย PlatformIO + Arduino Framework*
