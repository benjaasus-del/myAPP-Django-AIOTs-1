# 🚀 คู่มือการติดตั้ง Supabase กับ Django (ฉบับสมบูรณ์)

คู่มือทีละขั้นตอนสำหรับการเชื่อมต่อ Django กับ Supabase PostgreSQL Database

---

## 📋 สารบัญ

1. [ข้อมูลเบื้องต้น](#1-ข้อมูลเบื้องต้น)
2. [สร้าง Supabase Project](#2-สร้าง-supabase-project)
3. [ติดตั้ง Dependencies](#3-ติดตั้ง-dependencies)
4. [ตั้งค่า Environment Variables](#4-ตั้งค่า-environment-variables)
5. [แก้ไข Django Settings](#5-แก้ไข-django-settings)
6. [Migrate Database](#6-migrate-database)
7. [สร้าง Superuser ใหม่](#7-สร้าง-superuser-ใหม่)
8. [ทดสอบการทำงาน](#8-ทดสอบการทำงาน)
9. [แก้ไขปัญหาที่พบบ่อย](#9-แก้ไขปัญหาที่พบบ่อย)

---

## 1. ข้อมูลเบื้องต้น

### Supabase คืออะไร?
- Open-source Firebase alternative
- มี PostgreSQL Database แบบ cloud (ไม่ต้องติดตั้งเอง)
- มี Free tier: 500MB storage, 2GB bandwidth/เดือน
- เหมาะสำหรับ development และ production

### ทำไมต้องเปลี่ยนจาก SQLite?
- ✅ PostgreSQL มีประสิทธิภาพสูงกว่า SQLite มาก
- ✅ รองรับ concurrent users ได้ดีกว่า
- ✅ มี advanced features (JSON, Full-text search, etc.)
- ✅ พร้อมสำหรับ production
- ✅ มี GUI สำหรับจัดการข้อมูล

---

## 2. สร้าง Supabase Project

### ขั้นตอนที่ 1: สร้างบัญชี
1. ไปที่ https://supabase.com
2. คลิก **"Start your project"**
3. Sign in ด้วย **GitHub** (แนะนำ) หรือ Email

### ขั้นตอนที่ 2: สร้าง Project
1. คลิก **"New Project"**
2. กรอกข้อมูล:
   ```
   Organization: เลือกหรือสร้างใหม่
   Name: myapp-django-aiots
   Database Password: ตั้งรหัสผ่านที่แข็งแกร่ง (อย่างน้อย 12 ตัวอักษร)
   Region: Southeast Asia (Singapore)
   Pricing Plan: Free
   ```
3. คลิก **"Create new project"**
4. รอ 2-3 นาที จนกว่า project จะพร้อม

### ขั้นตอนที่ 3: รับ Connection String
1. ใน Supabase Dashboard ไปที่:
   ```
   Settings (เมนูซ้าย) → Database → Connection String
   ```
2. เลือกแท็บ **"URI"**
3. **สำคัญ:** เลือก Mode: **"Session"** หรือ **"Transaction"** 
   - Session mode: `aws-1-ap-southeast-2.pooler.supabase.com`
   - Transaction mode: `aws-1-ap-southeast-2.pooler.supabase.com`
4. คัดลอก Connection string:
   ```
   postgresql://postgres.xrkkkvxkwxwkbdalixpf:[YOUR-PASSWORD]@aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres
   ```

> ⚠️ **สำคัญมาก:** เก็บรหัสผ่านและ connection string ให้ปลอดภัย ห้ามแชร์หรือ commit ใน Git!

---

## 3. ติดตั้ง Dependencies

### ขั้นตอนที่ 1: Activate Virtual Environment

**Windows (PowerShell):**
```powershell
cd D:\myAPP-Django-AIOTs
.venv\Scripts\Activate.ps1
```

**Windows (CMD):**
```cmd
cd D:\myAPP-Django-AIOTs
.venv\Scripts\activate.bat
```

### ขั้นตอนที่ 2: ตรวจสอบ requirements.txt

ไฟล์ `requirements.txt` ควรมีหน้าตาแบบนี้:

```
asgiref==3.11.1
Django>=6.0.3
psycopg2-binary>=2.9.0
python-decouple>=3.8
dj-database-url>=2.1.0
```

> **หมายเหตุ:** เราไม่ต้องใช้ `supabase>=2.0.0` เพราะ Django เชื่อมต่อผ่าน `psycopg2-binary` โดยตรง

### ขั้นตอนที่ 3: ติดตั้ง Packages

```powershell
pip install -r requirements.txt
```

**ผลลัพธ์ที่คาดหวัง:**
```
Successfully installed Django-6.0.3 dj-database-url-2.1.0 psycopg2-binary-2.9.9 python-decouple-3.8 ...
```

---

## 4. ตั้งค่า Environment Variables

### ขั้นตอนที่ 1: สร้างไฟล์ .env

สร้างไฟล์ `.env` ในโฟลเดอร์ root (เดียวกับ `manage.py`):

```env
# .env
# ⚠️ ไฟล์นี้ห้าม commit ใน Git!

# Django Secret Key
SECRET_KEY=django-insecure-fb%_3i9^s!!kz_o4hmfg3u*0c!v5bbn105#jm5jkyvk3xw$i^n

# Supabase Database Configuration
# แทนที่ [YOUR-PASSWORD] ด้วยรหัสผ่าน Supabase ของคุณ
DATABASE_URL=postgresql://postgres.xrkkkvxkwxwkbdalixpf:รหัสผ่านของคุณ@aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres

# Supabase API Configuration (Optional - ถ้าต้องการใช้ Storage, Auth)
SUPABASE_URL=https://xrkkkvxkwxwkbdalixpf.supabase.co
SUPABASE_KEY=your-anon-public-key-here

# Debug Mode
DEBUG=True

# Allowed Hosts
ALLOWED_HOSTS=localhost,127.0.0.1
```

**วิธีแทนค่า:**
1. เปิดไฟล์ `.env`
2. หา `[YOUR-PASSWORD]` หรือ `รหัสผ่านของคุณ`
3. แทนที่ด้วยรหัสผ่าน Supabase จริงของคุณ
4. บันทึกไฟล์

**ตัวอย่าง (สมมุติรหัสผ่านคือ `MyPass123`):**
```env
DATABASE_URL=postgresql://postgres.xrkkkvxkwxwkbdalixpf:MyPass123@aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres
```

### ขั้นตอนที่ 2: ตรวจสอบ .gitignore

ตรวจสอบว่าไฟล์ `.gitignore` มีบรรทัดนี้:

```gitignore
# Environment Variables
.env
```

ถ้ายังไม่มีให้เพิ่มเข้าไป!

---

## 5. แก้ไข Django Settings

ไฟล์ `myproject/settings.py` ได้ถูกแก้ไขให้รองรับ Supabase แล้ว:

### ส่วนที่ถูกเพิ่ม/แก้ไข:

**1. Import เพิ่มเติม:**
```python
from pathlib import Path
from decouple import config
import dj_database_url
```

**2. SECRET_KEY:**
```python
SECRET_KEY = config('SECRET_KEY', default='django-insecure-fb%_3i9^s!!kz_o4hmfg3u*0c!v5bbn105#jm5jkyvk3xw$i^n')
```

**3. DEBUG:**
```python
DEBUG = config('DEBUG', default=True, cast=bool)
```

**4. ALLOWED_HOSTS:**
```python
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1').split(',')
```

**5. DATABASES (เปลี่ยนจาก SQLite เป็น PostgreSQL):**
```python
DATABASES = {
    'default': dj_database_url.config(
        default=config('DATABASE_URL', default=f'sqlite:///{BASE_DIR / "db.sqlite3"}'),
        conn_max_age=600,
        conn_health_checks=True,
    )
}
```

> **อธิบาย:**
> - `conn_max_age=600`: ใช้ connection ซ้ำได้ 10 นาที (ประหยัด resources)
> - `conn_health_checks=True`: ตรวจสอบสุขภาพของ connection อัตโนมัติ
> - ถ้าไม่มี `DATABASE_URL` จะใช้ SQLite แทน (fallback)

---

## 6. Migrate Database

### ขั้นตอนที่ 1: ตรวจสอบการเชื่อมต่อ

```powershell
python manage.py check
```

**ผลลัพธ์ที่ดี:**
```
System check identified no issues (0 silenced).
```

**ถ้ามี Error:** ตรวจสอบ
- รหัสผ่านใน `.env` ถูกต้องหรือไม่
- Connection string ครบถ้วนหรือไม่
- ติดตั้ง `psycopg2-binary` แล้วหรือยัง

### ขั้นตอนที่ 2: รัน Migrations

```powershell
python manage.py migrate
```

**ผลลัพธ์ที่คาดหวัง:**
```
Operations to perform:
  Apply all migrations: admin, auth, contenttypes, myapp, sessions
Running migrations:
  Applying contenttypes.0001_initial... OK
  Applying auth.0001_initial... OK
  Applying admin.0001_initial... OK
  Applying admin.0002_logentry_remove_auto_add... OK
  Applying admin.0003_logentry_add_action_flag_choices... OK
  Applying contenttypes.0002_remove_content_type_name... OK
  Applying auth.0002_alter_permission_name_max_length... OK
  ...
  Applying sessions.0001_initial... OK
```

### ขั้นตอนที่ 3: ตรวจสอบใน Supabase Dashboard

1. ไปที่ Supabase Dashboard
2. เลือก **Table Editor** (เมนูซ้าย)
3. คุณควรเห็น Django tables:
   - ✅ `auth_user`
   - ✅ `auth_group`
   - ✅ `auth_permission`
   - ✅ `django_admin_log`
   - ✅ `django_content_type`
   - ✅ `django_migrations`
   - ✅ `django_session`
   - ✅ tables จาก `myapp` (ถ้ามี models)

---

## 7. สร้าง Superuser ใหม่

### ⚠️ สำคัญ: ทำไมต้องสร้างใหม่?

เมื่อเปลี่ยนจาก SQLite → Supabase:
- Database เดิม (SQLite) มี user `admin` อยู่ใน `db.sqlite3`
- Database ใหม่ (Supabase) เป็นคนละตัว → **ยังไม่มี users เลย**
- ต้องสร้าง superuser ใหม่ใน Supabase

### ขั้นตอนการสร้าง Superuser:

```powershell
python manage.py createsuperuser
```

**ตัวอย่างการกรอกข้อมูล:**

```
Username (leave blank to use 'your-pc-name'): admin
Email address: admin@example.com
Password: ********
Password (again): ********
Superuser created successfully.
```

**คำแนะนำ:**
- **Username:** `admin` หรือชื่อที่จำง่าย
- **Email:** กรอกอีเมลจริง (จะใช้สำหรับ reset password)
- **Password:** 
  - อย่างน้อย 8 ตัวอักษร
  - ไม่ควรคล้ายกับ username
  - ไม่ควรเป็นรหัสผ่านธรรมดา (common password)
  - ไม่ควรเป็นตัวเลขทั้งหมด

**ข้อผิดพลาดที่พบบ่อย:**
```
This password is too short. It must contain at least 8 characters.
This password is too common.
This password is entirely numeric.
```

→ **วิธีแก้:** ใช้รหัสผ่านที่แข็งแกร่งขึ้น เช่น `Admin@2026!`

---

## 8. ทดสอบการทำงาน

### ขั้นตอนที่ 1: รัน Development Server

```powershell
python manage.py runserver
```

**ผลลัพธ์:**
```
Watching for file changes with StatReloader
Performing system checks...

System check identified no issues (0 silenced).
April 03, 2026 - 10:30:15
Django version 6.0.3, using settings 'myproject.settings'
Starting development server at http://127.0.0.1:8000/
Quit the server with CTRL-BREAK.
```

### ขั้นตอนที่ 2: ทดสอบ Django Admin

1. เปิดเบราว์เซอร์ไปที่: http://127.0.0.1:8000/admin/
2. Login ด้วย:
   - **Username:** `admin` (หรือที่คุณตั้ง)
   - **Password:** รหัสผ่านที่คุณตั้งในขั้นตอนที่ 7
3. ถ้า login ได้ แสดงว่า **สำเร็จ!** 🎉

### ขั้นตอนที่ 3: ทดสอบ Landing Page

เปิดเบราว์เซอร์ไปที่: http://127.0.0.1:8000/

คุณควรเห็นหน้า Landing page ของ myapp

### ขั้นตอนที่ 4: ตรวจสอบข้อมูลใน Supabase

1. ไปที่ Supabase Dashboard → **Table Editor**
2. คลิกที่ตาราง `auth_user`
3. คุณควรเห็น user ที่เพิ่งสร้าง (username: admin)

---

## 9. แก้ไขปัญหาที่พบบ่อย

### ❌ ปัญหา: "Microsoft Visual C++ 14.0 required"

**สาเหตุ:** พยายามติดตั้ง package ที่ต้อง compile (เช่น `supabase-py` → `pyiceberg`)

**วิธีแก้:**
1. ลบ `supabase>=2.0.0` ออกจาก `requirements.txt`
2. รันใหม่: `pip install -r requirements.txt`

**อธิบาย:** Django เชื่อมต่อ PostgreSQL ผ่าน `psycopg2-binary` ไม่ต้องใช้ Supabase SDK

---

### ❌ ปัญหา: "django.db.utils.OperationalError: connection failed"

**สาเหตุที่เป็นไปได้:**

**1. รหัสผ่านผิด**
```
FATAL: password authentication failed
```
**วิธีแก้:** 
- ตรวจสอบรหัสผ่านใน `.env`
- ไม่ควรมี spaces หรือ special characters ที่ไม่ตรง
- ลอง copy-paste ใหม่จาก Supabase Dashboard

**2. Connection string ผิด**
```
could not translate host name to address
```
**วิธีแก้:**
- ตรวจสอบ host ใน `DATABASE_URL`
- ควรเป็น `aws-1-ap-southeast-2.pooler.supabase.com` (pooler)
- ไม่ใช่ `db.xrkkkvxkwxwkbdalixpf.supabase.co` (direct)

**3. Network/Firewall issue**
```
timeout expired
```
**วิธีแก้:**
- ตรวจสอบ internet connection
- ปิด VPN ที่อาจปิดกั้น connection
- ตรวจสอบ Firewall settings

---

### ❌ ปัญหา: "Login ด้วย username/password เดิมไม่ได้"

**สาเหตุ:** Database เปลี่ยนจาก SQLite → Supabase (คนละ database)

**วิธีแก้:**
```powershell
python manage.py createsuperuser
```
สร้าง user ใหม่ใน Supabase database

---

### ❌ ปัญหา: "SECRET_KEY ไม่ถูกตั้งค่า"

**Error:**
```
django.core.exceptions.ImproperlyConfigured: The SECRET_KEY setting must not be empty.
```

**วิธีแก้:**
1. ตรวจสอบว่ามีไฟล์ `.env` หรือไม่
2. ตรวจสอบว่า `.env` มีบรรทัด `SECRET_KEY=...`
3. ตรวจสอบว่า install `python-decouple` แล้ว:
   ```powershell
   pip install python-decouple
   ```

---

### ❌ ปัญหา: "No module named 'psycopg2'"

**Error:**
```
django.core.exceptions.ImproperlyConfigured: Error loading psycopg2 module: No module named 'psycopg2'
```

**วิธีแก้:**
```powershell
pip install psycopg2-binary
```

---

### ❌ ปัญหา: "No module named 'decouple'"

**Error:**
```
ModuleNotFoundError: No module named 'decouple'
```

**วิธีแก้:**
```powershell
pip install python-decouple
```

---

## 📚 ข้อมูลเพิ่มเติม

### Supabase Dashboard Features

**1. Table Editor**
- ดู/แก้ไขข้อมูลในตารางแบบ GUI
- เพิ่ม/ลบ rows ได้โดยตรง
- Export ข้อมูลเป็น CSV

**2. SQL Editor**
- รัน SQL queries โดยตรง
- บันทึก queries ที่ใช้บ่อย
- View query history

**3. Database**
- ดูโครงสร้าง Schema
- จัดการ Extensions
- ดู Connection pooling settings

**4. API**
- Auto-generated REST API
- Auto-generated GraphQL API
- API documentation

---

### Best Practices

**1. Security:**
- ✅ **ห้าม** commit `.env` ใน Git
- ✅ ใช้รหัสผ่านที่แข็งแกร่ง
- ✅ เปลี่ยน `SECRET_KEY` ก่อน production
- ✅ ตั้ง `DEBUG=False` ใน production
- ✅ กำหนด `ALLOWED_HOSTS` ให้ถูกต้อง

**2. Database:**
- ✅ ใช้ `conn_max_age` เพื่อ connection pooling
- ✅ ใช้ `conn_health_checks=True`
- ✅ สำรองข้อมูลเป็นประจำ (Supabase มี auto backup)

**3. Development:**
- ✅ ใช้ Virtual Environment เสมอ
- ✅ Update `requirements.txt` เมื่อติดตั้ง package ใหม่
- ✅ ทำ migrations ทุกครั้งที่แก้ไข models

---

### Connection Pooling (Pooler vs Direct)

Supabase มี 2 โหมด:

**1. Pooler Mode (แนะนำ):**
```
aws-1-ap-southeast-2.pooler.supabase.com:5432
```
- ใช้ PgBouncer pooling
- รองรับ connections จำนวนมาก
- เหมาะสำหรับ web apps

**2. Direct Mode:**
```
db.xrkkkvxkwxwkbdalixpf.supabase.co:5432
```
- เชื่อมต่อตรงกับ PostgreSQL
- จำกัด connections (max 60-100)
- เหมาะสำหรับ batch jobs, migrations

**สำหรับ Django:** ใช้ **Pooler Mode** เสมอ

---

## 🎉 สรุป

คุณได้ทำสำเร็จแล้ว:

- ✅ สร้าง Supabase Project
- ✅ ติดตั้ง Dependencies (`psycopg2-binary`, `python-decouple`, `dj-database-url`)
- ✅ ตั้งค่า Environment Variables (`.env`)
- ✅ แก้ไข Django Settings เพื่อใช้ PostgreSQL
- ✅ Migrate database ไป Supabase
- ✅ สร้าง Superuser ใหม่
- ✅ ทดสอบระบบทำงานได้

**Next Steps:**
1. เริ่มพัฒนา models ใน `myapp/models.py`
2. สร้าง views และ templates
3. Deploy ไป production (Vercel, Railway, Render)

---

## 🆘 ต้องการความช่วยเหลือ?

- **Supabase Docs:** https://supabase.com/docs
- **Django Docs:** https://docs.djangoproject.com
- **PostgreSQL Docs:** https://www.postgresql.org/docs/

---

**สร้างเมื่อ:** April 3, 2026  
**เวอร์ชัน:** 1.0  
**สำหรับ:** myAPP-Django-AIOTs Project
