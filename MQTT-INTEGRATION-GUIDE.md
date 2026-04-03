# 🌊 SmartFarm MQTT Dashboard Integration Guide

คู่มือการ integrate MQTT กับ Django Framework สำหรับ SmartFarm IoT Project

---

## 📋 สารบัญ

1. [Overview](#overview)
2. [Project Structure](#project-structure)
3. [Environment Configuration](#environment-configuration)
4. [Running the System](#running-the-system)
5. [API Endpoints Reference](#api-endpoints-reference)
6. [MQTT Message Format](#mqtt-message-format)
7. [Testing & Troubleshooting](#testing--troubleshooting)

---

## Overview

Project นี้ติดตั้ง MQTT subscriber ที่รับค่า sensor จาก ESP32 ผ่าน HiveMQ Broker และบันทึกข้อมูลลง Supabase PostgreSQL Database พร้อม REST API สำหรับตรวจสอบและควบคุม relay

### Architecture

```
[ESP32 Device]
      ↓
[MQTT: broker.hivemq.com:1883]
      ↓
[Django MQTT Subscriber (background thread)]
      ↓
[Database: Board, TelemetryLog, RelayCommand]
      ↓
[REST API: /api/boards/...]
      ↓
[Dashboard UI / Frontend]
```

---

## Project Structure

```
myAPP-Django-AIOTs/
├── myapp/
│   ├── admin.py              ← Django Admin config (Board, TelemetryLog, RelayCommand)
│   ├── apps.py               ← App config + start_mqtt_listener()
│   ├── models.py             ← Models: Board, TelemetryLog, RelayCommand
│   ├── mqtt.py               ← MQTT subscriber & publish logic
│   ├── serializers.py        ← DRF serializers
│   ├── views.py              ← REST API views
│   ├── management/
│   │   └── commands/
│   │       └── run_mqtt_worker.py  ← Management command to run MQTT
│   └── migrations/
│       └── 0001_initial.py   ← Database migrations
├── myproject/
│   ├── settings.py           ← Django settings (MQTT config, REST Framework)
│   ├── urls.py               ← URL routing
│   └── wsgi.py
├── .env                      ← Environment variables
├── manage.py                 ← Django CLI
├── requirements.txt          ← Python dependencies
└── ESP32_to_Dashboard_README.md ← ESP32 firmware spec
```

---

## Environment Configuration

### 1. ตรวจสอบ `.env`

```env
# DATABASE (Supabase PostgreSQL)
DATABASE_URL=postgresql://postgres.xrkkkvxkwxwkbdalixpf:PASSWORD@aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres

# MQTT Configuration
MQTT_BROKER_HOST=broker.hivemq.com
MQTT_BROKER_PORT=1883
MQTT_USERNAME=                    # (empty for public broker)
MQTT_PASSWORD=                    # (empty for public broker)
MQTT_CLIENT_ID=django-smartfarm-dashboard
MQTT_KEEPALIVE=60
MQTT_TOPIC_ROOT=smartfarm
MQTT_AUTO_START=True              # Auto-start MQTT subscriber on Django boot

# Default Board ID
DEFAULT_BOARD_ID=ESP32-FARM-001
```

### 2. Environment Variables สำคัญ

| Variable | ตัวอย่าง | อธิบาย |
|---|---|---|
| `DATABASE_URL` | `postgresql://...` | Supabase PostgreSQL connection string |
| `MQTT_BROKER_HOST` | `broker.hivemq.com` | Public MQTT broker (ไม่ต้องสมัครสมาชิก) |
| `MQTT_BROKER_PORT` | `1883` | Standard MQTT port (ไม่มี TLS) |
| `MQTT_AUTO_START` | `True` | เปิด MQTT subscriber หลังจาก Django boot |

---

## Running the System

### 1. ติดตั้ง Dependencies

```bash
pip install -r requirements.txt
```

**Packages ที่เพิ่ม:**
- `djangorestframework>=3.14.0` — REST API framework
- `paho-mqtt>=1.6.1` — MQTT client library

### 2. รัน Django Server

```bash
python manage.py runserver
```

**ผลลัพธ์:**
```
Django version 6.0.3, using settings 'myproject.settings'
Starting development server at http://127.0.0.1:8000/
```

### 3. MQTT Subscriber จะ Start Automatically

Django `ready()` ใน `apps.py` จะเรียก `start_mqtt_listener()` ซึ่งจะ:
- ✅ เชื่อมต่อกับ HiveMQ broker
- ✅ Subscribe ไปที่ topics:
  - `smartfarm/+/telemetry` (QoS 0)
  - `smartfarm/+/status` (QoS 1)
- ✅ รับข้อมูล JSON payload
- ✅ บันทึกลง Database
- ✅ รันใน background thread (ไม่บล็อก Django)

### 4. Logs

MQTT logs จะแสดงใน console:
```
[INFO] Connecting MQTT listener to broker.hivemq.com:1883
[INFO] MQTT connected and subscribed to SmartFarm topics
[INFO] Started background MQTT listener thread
```

---

## API Endpoints Reference

### 1. Get All Boards

```
GET /api/boards/
```

**Response:**
```json
{
  "count": 2,
  "results": [
    {
      "id": 1,
      "board_id": "ESP32-FARM-001",
      "name": "Main Farm",
      "firmware": "1.0.0",
      "ip_address": "192.168.1.100",
      "is_online": true,
      "last_seen": "2024-04-03T10:30:00Z",
      "uptime": 3600,
      "created_at": "2024-04-01T00:00:00Z",
      "updated_at": "2024-04-03T10:30:00Z",
      "latest_telemetry": {
        "id": 100,
        "board": 1,
        "received_at": "2024-04-03T10:30:00Z",
        "water_temp": 28.5,
        "air_temp": 32.1,
        "air_humidity": 65.0,
        "rssi": -65,
        "relay1_pump": false,
        "relay2_fan": true,
        "relay3_heater": false
      }
    }
  ]
}
```

### 2. Get Board Detail

```
GET /api/boards/{board_id}/
```

**Example:**
```
GET /api/boards/ESP32-FARM-001/
```

**Response:** (same as above, single board)

### 3. Get Latest Telemetry

```
GET /api/boards/{board_id}/telemetry/latest/
```

**Response:**
```json
{
  "id": 100,
  "board": "ESP32-FARM-001",
  "received_at": "2024-04-03T10:30:00Z",
  "water_temp": 28.5,
  "air_temp": 32.1,
  "air_humidity": 65.0,
  "rssi": -65,
  "relay1_pump": false,
  "relay2_fan": true,
  "relay3_heater": false
}
```

### 4. Get Telemetry History

```
GET /api/boards/{board_id}/telemetry/?limit=50&page=1&from=2024-04-01T00:00:00Z
```

**Query Parameters:**
- `limit` — items per page (default 100)
- `page` — page number (default 1)
- `from` — ISO datetime filter (optional)

**Response:**
```json
{
  "count": 1500,
  "next": "http://127.0.0.1:8000/api/boards/ESP32-FARM-001/telemetry/?limit=50&page=2",
  "previous": null,
  "results": [
    { "id": 100, "received_at": "2024-04-03T10:30:00Z", ... },
    { "id": 99, "received_at": "2024-04-03T10:29:00Z", ... }
  ]
}
```

### 5. Control Relay

```
POST /api/boards/{board_id}/control/relay/
Body: {
  "relay1_pump": true,
  "relay2_fan": false,
  "relay3_heater": false
}
```

**Response:**
```json
{
  "status": "sent",
  "board_id": "ESP32-FARM-001",
  "command": "relay_control",
  "relays": {
    "relay1_pump": true,
    "relay2_fan": false,
    "relay3_heater": false
  }
}
```

**ทำงาน:**
1. ส่งคำสั่ง MQTT ไปยัง `smartfarm/ESP32-FARM-001/control`
2. บันทึกคำสั่งใน `RelayCommand` table
3. ESP32 รับคำสั่งและทำการ

### 6. Reboot Board

```
POST /api/boards/{board_id}/control/reboot/
```

**Response:**
```json
{
  "status": "sent",
  "board_id": "ESP32-FARM-001",
  "command": "reboot"
}
```

### 7. Ping Board

```
POST /api/boards/{board_id}/control/ping/
```

**Response:**
```json
{
  "status": "sent",
  "board_id": "ESP32-FARM-001",
  "command": "ping"
}
```

---

## MQTT Message Format

### ESP32 → Django

**Topic:** `smartfarm/{board_id}/telemetry`  
**Interval:** ทุก 10 วินาที  
**QoS:** 0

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

**Topic:** `smartfarm/{board_id}/status`  
**Interval:** ทุก 30 วินาที  
**QoS:** 1, retain=true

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

### Django → ESP32

**Topic:** `smartfarm/{board_id}/control`  
**QoS:** 1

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

หรือ

```json
{ "command": "reboot" }
```

หรือ

```json
{ "command": "ping" }
```

---

## Testing & Troubleshooting

### 1. ทดสอบ MQTT Connection

ใช้ MQTT client tool เช่น [MQTT Explorer](http://mqtt-explorer.com/):

1. เปิด MQTT Explorer
2. เสื่อ:
   - Broker: `broker.hivemq.com`
   - Port: `1883`
3. Subscribe ไปที่ topics:
   - `smartfarm/#` (ดูทั้งหมด)
4. ตรวจสอบว่ารับ telemetry และ status ได้

### 2. ตรวจสอบ Database

```bash
python manage.py shell

>>> from myapp.models import Board, TelemetryLog
>>> Board.objects.all()
<QuerySet [<Board: ESP32-FARM-001>]>

>>> TelemetryLog.objects.all().count()
1250

>>> latest = TelemetryLog.objects.latest('received_at')
>>> latest.water_temp
28.5
```

### 3. ตรวจสอบ Django Admin

1. สร้าง Django superuser:
   ```bash
   python manage.py createsuperuser
   ```

2. เข้า Admin:
   ```
   http://127.0.0.1:8000/admin/
   ```

3. ดู:
   - Boards → board ทั้งหมด
   - Telemetry logs → ประวัติ sensor data
   - Relay commands → ประวัติคำสั่ง

### 4. Troubleshooting Common Issues

**❌ MQTT listener ไม่เชื่อมต่อ**
```
[ERROR] MQTT connection failed with rc=1
```
- ตรวจสอบ `MQTT_BROKER_HOST` ใน `.env`
- ตรวจสอบ internet connection
- ลองปิด VPN

**❌ Database connection error**
```
OperationalError: connection failed
```
- ตรวจสอบ `DATABASE_URL` ใน `.env`
- แทนที่รหัสผ่าน Supabase ให้ถูกต้อง
- ตรวจสอบ network ไปยัง Supabase

**❌ API return 404**
```
{ "detail": "No telemetry data available for this board" }
```
- ใช้ board_id ที่ถูกต้อง
- ตรวจสอบว่า MQTT ได้รับข้อมูลแล้ว (ใช้ MQTT Explorer)

### 5. Monitor MQTT Activity

ล้อก MQTT ใน Django console:

```python
import logging

logger = logging.getLogger('myapp.mqtt')
logger.setLevel(logging.DEBUG)

# ในเทอร์มิแนล
python manage.py runserver --verbosity 3
```

---

## Database Schema

### Board Table
- `board_id` (unique) — "ESP32-FARM-001"
- `name` — "Main Farm"
- `firmware` — "1.0.0"
- `ip_address` — "192.168.1.100"
- `is_online` — true/false
- `last_seen` — datetime
- `uptime` — seconds
- `created_at`, `updated_at` — timestamps

### TelemetryLog Table
- `board_id` (FK)
- `received_at` — datetime (indexed)
- `water_temp`, `air_temp`, `air_humidity` — floats
- `rssi` — dBm (signal strength)
- `relay1_pump`, `relay2_fan`, `relay3_heater` — booleans

### RelayCommand Table
- `board_id` (FK)
- `sent_at` — datetime
- `command` — "relay_control" / "reboot" / "ping"
- `payload` — JSON
- `sent_by` — username / "anonymous"

---

## Next Steps

1. **Create Frontend Dashboard** — React / Vue.js + Chart.js สำหรับแสดง live data
2. **Add WebSocket** — Django Channels สำหรับ real-time updates (optional)
3. **Add Alerts** — ตั้ง threshold สำหรับ sensor values
4. **Add Authentication** — เพิ่ม user login และ permissions
5. **Deploy to Production** — ใช้ Render, Railway, หรือ PythonAnywhere

---

## Resources

- **Django REST Framework:** https://www.django-rest-framework.org/
- **Paho MQTT:** https://github.com/eclipse/paho.mqtt.python
- **HiveMQ Broker:** https://www.hivemq.com/public-mqtt-broker/
- **Supabase:** https://supabase.com/docs
- **ESP32 Firmware:** [ESP32_to_Dashboard_README.md](ESP32_to_Dashboard_README.md)

---

**Last Updated:** April 3, 2026  
**Version:** 1.0 - Initial Integration  
**Project:** myAPP-Django-AIOTs SmartFarm Dashboard
