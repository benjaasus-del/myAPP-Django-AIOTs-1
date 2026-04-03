"""
Supabase Client Utility
สร้าง Supabase client สำหรับใช้งาน features เช่น Real-time, Storage, Auth
"""

from supabase import create_client, Client
from django.conf import settings
from typing import Optional


class SupabaseClient:
    """Singleton Supabase client"""
    
    _instance: Optional[Client] = None
    
    @classmethod
    def get_client(cls) -> Client:
        """
        สร้างหรือคืนค่า Supabase client instance
        
        Returns:
            Client: Supabase client instance
        
        Raises:
            ValueError: ถ้า SUPABASE_URL หรือ SUPABASE_KEY ไม่ได้ตั้งค่า
        """
        if cls._instance is None:
            url = getattr(settings, 'SUPABASE_URL', '')
            key = getattr(settings, 'SUPABASE_KEY', '')
            
            if not url or not key:
                raise ValueError(
                    "SUPABASE_URL และ SUPABASE_KEY ต้องถูกตั้งค่าใน settings.py "
                    "หรือในไฟล์ .env"
                )
            
            cls._instance = create_client(url, key)
        
        return cls._instance


def get_supabase() -> Client:
    """
    Shortcut function สำหรับเรียกใช้ Supabase client
    
    Usage:
        from myapp.utils.supabase_client import get_supabase
        
        supabase = get_supabase()
        result = supabase.table('sensor_data').select('*').execute()
    """
    return SupabaseClient.get_client()


# ตัวอย่างการใช้งาน Real-time
def subscribe_to_table(table_name: str, callback):
    """
    Subscribe to real-time changes ในตาราง
    
    Args:
        table_name (str): ชื่อตารางที่ต้องการ subscribe
        callback (callable): Function ที่จะถูกเรียกเมื่อมีการเปลี่ยนแปลง
    
    Example:
        def on_change(payload):
            print(f"Change: {payload}")
        
        subscribe_to_table('sensor_data', on_change)
    """
    supabase = get_supabase()
    
    supabase.table(table_name).on('*', callback).subscribe()


# ตัวอย่างการใช้งาน Storage
def upload_file(bucket_name: str, file_path: str, file_data):
    """
    อัพโหลดไฟล์ไปยัง Supabase Storage
    
    Args:
        bucket_name (str): ชื่อ bucket
        file_path (str): path ของไฟล์ใน storage
        file_data: ข้อมูลไฟล์ (bytes หรือ file object)
    
    Returns:
        dict: Response from Supabase
    
    Example:
        with open('image.jpg', 'rb') as f:
            upload_file('images', 'sensors/temp1.jpg', f)
    """
    supabase = get_supabase()
    
    return supabase.storage.from_(bucket_name).upload(
        path=file_path,
        file=file_data
    )


def download_file(bucket_name: str, file_path: str):
    """
    ดาวน์โหลดไฟล์จาก Supabase Storage
    
    Args:
        bucket_name (str): ชื่อ bucket
        file_path (str): path ของไฟล์ใน storage
    
    Returns:
        bytes: ข้อมูลไฟล์
    
    Example:
        data = download_file('images', 'sensors/temp1.jpg')
        with open('downloaded.jpg', 'wb') as f:
            f.write(data)
    """
    supabase = get_supabase()
    
    return supabase.storage.from_(bucket_name).download(file_path)


def get_public_url(bucket_name: str, file_path: str) -> str:
    """
    รับ public URL ของไฟล์
    
    Args:
        bucket_name (str): ชื่อ bucket
        file_path (str): path ของไฟล์ใน storage
    
    Returns:
        str: Public URL ของไฟล์
    
    Example:
        url = get_public_url('images', 'sensors/temp1.jpg')
        print(f"Image URL: {url}")
    """
    supabase = get_supabase()
    
    return supabase.storage.from_(bucket_name).get_public_url(file_path)
