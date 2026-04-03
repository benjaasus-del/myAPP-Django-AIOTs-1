"""
ตัวอย่าง Models สำหรับ IoT Smart Farm
ใช้กับ Supabase PostgreSQL Database
"""

from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Device(models.Model):
    """อุปกรณ์เซ็นเซอร์ในระบบ"""
    
    DEVICE_TYPES = [
        ('TEMP', 'Temperature Sensor'),
        ('HUM', 'Humidity Sensor'),
        ('SOIL', 'Soil Moisture Sensor'),
        ('LIGHT', 'Light Sensor'),
        ('PH', 'pH Sensor'),
    ]
    
    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
        ('MAINTENANCE', 'Under Maintenance'),
    ]
    
    device_id = models.CharField(max_length=50, unique=True, verbose_name="Device ID")
    device_name = models.CharField(max_length=100, verbose_name="ชื่ออุปกรณ์")
    device_type = models.CharField(max_length=10, choices=DEVICE_TYPES, verbose_name="ประเภท")
    location = models.CharField(max_length=200, blank=True, verbose_name="ตำแหน่ง")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    
    # Metadata
    installed_date = models.DateField(null=True, blank=True, verbose_name="วันที่ติดตั้ง")
    last_maintenance = models.DateField(null=True, blank=True, verbose_name="วันซ่อมบำรุงล่าสุด")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Additional configuration as JSON (PostgreSQL JSONField)
    config = models.JSONField(default=dict, blank=True, verbose_name="การตั้งค่า")
    
    owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        db_table = 'devices'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['device_id']),
            models.Index(fields=['device_type', 'status']),
        ]
        verbose_name = "อุปกรณ์"
        verbose_name_plural = "อุปกรณ์ทั้งหมด"
    
    def __str__(self):
        return f"{self.device_name} ({self.device_id})"
    
    @property
    def is_active(self):
        return self.status == 'ACTIVE'


class SensorData(models.Model):
    """ข้อมูลจากเซ็นเซอร์"""
    
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name='readings')
    
    # Sensor values
    temperature = models.FloatField(
        null=True, 
        blank=True,
        validators=[MinValueValidator(-50), MaxValueValidator(100)],
        verbose_name="อุณหภูมิ (°C)"
    )
    humidity = models.FloatField(
        null=True, 
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name="ความชื้น (%)"
    )
    soil_moisture = models.FloatField(
        null=True, 
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name="ความชื้นดิน (%)"
    )
    light_intensity = models.FloatField(
        null=True, 
        blank=True,
        validators=[MinValueValidator(0)],
        verbose_name="ความเข้มแสง (lux)"
    )
    ph_value = models.FloatField(
        null=True, 
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(14)],
        verbose_name="ค่า pH"
    )
    
    # Additional data as JSON
    raw_data = models.JSONField(default=dict, blank=True, verbose_name="ข้อมูลดิบ")
    
    # Timestamp
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="เวลาบันทึก")
    
    class Meta:
        db_table = 'sensor_data'
        ordering = ['-recorded_at']
        indexes = [
            models.Index(fields=['device', '-recorded_at']),
            models.Index(fields=['-recorded_at']),
        ]
        verbose_name = "ข้อมูลเซ็นเซอร์"
        verbose_name_plural = "ข้อมูลเซ็นเซอร์ทั้งหมด"
    
    def __str__(self):
        return f"{self.device.device_name} - {self.recorded_at}"


class Alert(models.Model):
    """แจ้งเตือนเมื่อค่าผิดปกติ"""
    
    SEVERITY_CHOICES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    ]
    
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('ACKNOWLEDGED', 'Acknowledged'),
        ('RESOLVED', 'Resolved'),
    ]
    
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name='alerts')
    sensor_data = models.ForeignKey(
        SensorData, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='alerts'
    )
    
    title = models.CharField(max_length=200, verbose_name="หัวข้อ")
    message = models.TextField(verbose_name="รายละเอียด")
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='MEDIUM')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN')
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    acknowledged_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='acknowledged_alerts'
    )
    
    class Meta:
        db_table = 'alerts'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['severity', 'status']),
        ]
        verbose_name = "การแจ้งเตือน"
        verbose_name_plural = "การแจ้งเตือนทั้งหมด"
    
    def __str__(self):
        return f"{self.title} - {self.severity}"
    
    def acknowledge(self, user):
        """รับทราบการแจ้งเตือน"""
        from django.utils import timezone
        self.status = 'ACKNOWLEDGED'
        self.acknowledged_at = timezone.now()
        self.acknowledged_by = user
        self.save()
    
    def resolve(self):
        """ปิดการแจ้งเตือน"""
        from django.utils import timezone
        self.status = 'RESOLVED'
        self.resolved_at = timezone.now()
        self.save()


class FarmZone(models.Model):
    """โซนต่างๆ ในฟาร์ม"""
    
    name = models.CharField(max_length=100, verbose_name="ชื่อโซน")
    description = models.TextField(blank=True, verbose_name="รายละเอียด")
    area_size = models.FloatField(null=True, blank=True, verbose_name="ขนาดพื้นที่ (ตร.ม.)")
    
    # Location coordinates (optional)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Devices in this zone
    devices = models.ManyToManyField(Device, related_name='zones', blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'farm_zones'
        ordering = ['name']
        verbose_name = "โซนในฟาร์ม"
        verbose_name_plural = "โซนในฟาร์มทั้งหมด"
    
    def __str__(self):
        return self.name
    
    def get_latest_readings(self):
        """ดึงข้อมูลล่าสุดจากอุปกรณ์ทั้งหมดในโซน"""
        from django.db.models import Max
        
        latest_readings = []
        for device in self.devices.filter(status='ACTIVE'):
            latest = device.readings.first()
            if latest:
                latest_readings.append(latest)
        
        return latest_readings
