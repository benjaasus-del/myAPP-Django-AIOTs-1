"""
ตัวอย่าง Views สำหรับใช้งาน Supabase กับ Django
"""

from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.db.models import Avg, Max, Min, Count
from django.utils import timezone
from datetime import timedelta

from .models import Device, SensorData, Alert, FarmZone
from .utils.supabase_client import get_supabase


# ===== Dashboard Views =====

def dashboard(request):
    """
    หน้า Dashboard หลัก
    แสดงสรุปข้อมูลจากเซ็นเซอร์ทั้งหมด
    """
    # สถิติอุปกรณ์
    total_devices = Device.objects.count()
    active_devices = Device.objects.filter(status='ACTIVE').count()
    
    # แจ้งเตือนที่ยังไม่ได้รับทราบ
    open_alerts = Alert.objects.filter(status='OPEN').count()
    
    # ข้อมูลล่าสุดจากเซ็นเซอร์
    latest_readings = SensorData.objects.select_related('device')[:10]
    
    # ค่าเฉลี่ยใน 24 ชั่วโมงล่าสุด
    yesterday = timezone.now() - timedelta(days=1)
    stats = SensorData.objects.filter(recorded_at__gte=yesterday).aggregate(
        avg_temp=Avg('temperature'),
        avg_humidity=Avg('humidity'),
        avg_soil=Avg('soil_moisture'),
        max_temp=Max('temperature'),
        min_temp=Min('temperature'),
    )
    
    context = {
        'total_devices': total_devices,
        'active_devices': active_devices,
        'open_alerts': open_alerts,
        'latest_readings': latest_readings,
        'stats': stats,
    }
    
    return render(request, 'myapp/dashboard.html', context)


def device_detail(request, device_id):
    """
    รายละเอียดอุปกรณ์
    แสดงข้อมูลและกราฟจากเซ็นเซอร์
    """
    device = get_object_or_404(Device, device_id=device_id)
    
    # ข้อมูล 24 ชั่วโมงล่าสุด
    yesterday = timezone.now() - timedelta(days=1)
    readings = device.readings.filter(recorded_at__gte=yesterday).order_by('recorded_at')
    
    # แจ้งเตือนที่เกี่ยวข้อง
    alerts = device.alerts.filter(status__in=['OPEN', 'ACKNOWLEDGED'])[:5]
    
    context = {
        'device': device,
        'readings': readings,
        'alerts': alerts,
    }
    
    return render(request, 'myapp/device_detail.html', context)


# ===== API Views =====

@require_http_methods(["GET"])
def api_latest_data(request, device_id):
    """
    API: ดึงข้อมูลล่าสุดจากเซ็นเซอร์
    
    Usage:
        GET /api/sensor/TEMP001/latest/
    
    Response:
        {
            "device_id": "TEMP001",
            "temperature": 28.5,
            "humidity": 65.2,
            "recorded_at": "2026-04-03T10:30:00Z"
        }
    """
    device = get_object_or_404(Device, device_id=device_id)
    latest = device.readings.first()
    
    if not latest:
        return JsonResponse({'error': 'No data available'}, status=404)
    
    data = {
        'device_id': device.device_id,
        'device_name': device.device_name,
        'temperature': latest.temperature,
        'humidity': latest.humidity,
        'soil_moisture': latest.soil_moisture,
        'light_intensity': latest.light_intensity,
        'ph_value': latest.ph_value,
        'recorded_at': latest.recorded_at.isoformat(),
    }
    
    return JsonResponse(data)


@require_http_methods(["GET"])
def api_historical_data(request, device_id):
    """
    API: ดึงข้อมูลย้อนหลัง
    
    Query Parameters:
        - hours: จำนวนชั่วโมงย้อนหลัง (default: 24)
        - limit: จำนวนรายการสูงสุด (default: 100)
    
    Usage:
        GET /api/sensor/TEMP001/history/?hours=12&limit=50
    """
    device = get_object_or_404(Device, device_id=device_id)
    
    # รับ parameters
    hours = int(request.GET.get('hours', 24))
    limit = int(request.GET.get('limit', 100))
    
    # Query data
    start_time = timezone.now() - timedelta(hours=hours)
    readings = device.readings.filter(
        recorded_at__gte=start_time
    ).order_by('-recorded_at')[:limit]
    
    # Format response
    data = {
        'device_id': device.device_id,
        'device_name': device.device_name,
        'period_hours': hours,
        'count': readings.count(),
        'data': [
            {
                'temperature': r.temperature,
                'humidity': r.humidity,
                'soil_moisture': r.soil_moisture,
                'recorded_at': r.recorded_at.isoformat(),
            }
            for r in readings
        ]
    }
    
    return JsonResponse(data)


# ===== ตัวอย่างการใช้งาน Supabase Client =====

def example_supabase_realtime(request):
    """
    ตัวอย่างการใช้งาน Supabase Real-time
    (ใช้ใน background task หรือ WebSocket)
    """
    from .utils.supabase_client import subscribe_to_table
    
    def on_sensor_change(payload):
        """Callback เมื่อมีข้อมูลใหม่"""
        print(f"New sensor data: {payload}")
        
        # ตรวจสอบค่าผิดปกติ
        data = payload.get('new', {})
        temp = data.get('temperature')
        
        if temp and temp > 35:
            # สร้างการแจ้งเตือน
            Alert.objects.create(
                device_id=data.get('device_id'),
                title="อุณหภูมิสูงเกินไป!",
                message=f"อุณหภูมิขณะนี้ {temp}°C",
                severity='HIGH'
            )
    
    # Subscribe to changes
    subscribe_to_table('sensor_data', on_sensor_change)
    
    return JsonResponse({'status': 'subscribed'})


def example_supabase_query(request):
    """
    ตัวอย่างการ Query ข้อมูลผ่าน Supabase Client
    (ใช้ Django ORM ดีกว่าในกรณีส่วนใหญ่)
    """
    supabase = get_supabase()
    
    # Query ข้อมูล
    response = supabase.table('sensor_data')\
        .select('*')\
        .eq('device_id', 'TEMP001')\
        .order('recorded_at', desc=True)\
        .limit(10)\
        .execute()
    
    data = response.data
    
    return JsonResponse({'data': data})


# ===== Zone Management =====

def zone_overview(request):
    """
    ภาพรวมโซนทั้งหมดในฟาร์ม
    """
    zones = FarmZone.objects.prefetch_related('devices').all()
    
    zone_data = []
    for zone in zones:
        latest_readings = zone.get_latest_readings()
        
        zone_data.append({
            'zone': zone,
            'device_count': zone.devices.count(),
            'latest_readings': latest_readings,
        })
    
    context = {
        'zone_data': zone_data,
    }
    
    return render(request, 'myapp/zones.html', context)


# ===== Alert Management =====

def alert_list(request):
    """
    รายการแจ้งเตือนทั้งหมด
    """
    # Filter by status
    status = request.GET.get('status', 'OPEN')
    
    alerts = Alert.objects.select_related('device', 'sensor_data')
    
    if status != 'ALL':
        alerts = alerts.filter(status=status)
    
    alerts = alerts[:50]
    
    context = {
        'alerts': alerts,
        'current_status': status,
    }
    
    return render(request, 'myapp/alerts.html', context)


@require_http_methods(["POST"])
def acknowledge_alert(request, alert_id):
    """
    API: รับทราบการแจ้งเตือน
    """
    alert = get_object_or_404(Alert, id=alert_id)
    
    # Acknowledge
    alert.acknowledge(request.user)
    
    return JsonResponse({
        'status': 'success',
        'alert_id': alert.id,
        'new_status': alert.status,
    })


# ===== Statistics & Reports =====

def statistics_view(request):
    """
    สถิติและรายงานสรุป
    """
    # เลือกช่วงเวลา
    days = int(request.GET.get('days', 7))
    start_date = timezone.now() - timedelta(days=days)
    
    # สถิติเซ็นเซอร์แยกตามประเภท
    stats_by_type = {}
    
    for device_type, _ in Device.DEVICE_TYPES:
        devices = Device.objects.filter(device_type=device_type)
        readings = SensorData.objects.filter(
            device__in=devices,
            recorded_at__gte=start_date
        )
        
        stats_by_type[device_type] = {
            'count': devices.count(),
            'avg_temp': readings.aggregate(Avg('temperature'))['temperature__avg'],
            'avg_humidity': readings.aggregate(Avg('humidity'))['humidity__avg'],
        }
    
    # Alert statistics
    alert_stats = Alert.objects.filter(
        created_at__gte=start_date
    ).values('severity').annotate(count=Count('id'))
    
    context = {
        'days': days,
        'stats_by_type': stats_by_type,
        'alert_stats': alert_stats,
    }
    
    return render(request, 'myapp/statistics.html', context)
