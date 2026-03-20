# 🌤️ SkyWatch — Hệ thống Dự báo Thời tiết Django + SQLite

**Stack:** Django 4.2 · SQLite · OpenWeatherMap API · Celery · Chart.js

---

## 📁 Cấu trúc dự án

```
weather_project/
├── manage.py
├── requirements.txt
├── .env.example              ← Copy → .env và điền API key
├── db.sqlite3                ← Tự tạo sau khi migrate (không cần cài DB)
│
├── weather_project/
│   ├── settings.py
│   ├── urls.py
│   ├── celery.py
│   └── wsgi.py
│
└── weather_app/
    ├── models.py             ← 5 models: City, WeatherRecord, Forecast, Alert, Analysis
    ├── views.py              ← Views + REST API endpoints
    ├── urls.py
    ├── services.py           ← OpenWeatherMap API service layer
    ├── tasks.py              ← Celery tasks tự động
    ├── admin.py
    └── management/commands/
        ├── seed_cities.py    ← python manage.py seed_cities
        └── fetch_weather.py  ← python manage.py fetch_weather
```

---

## 🚀 Cài đặt (3 bước đơn giản)

### Bước 1 — Cài dependencies

```bash
cd weather_project
python -m venv venv

# Linux/macOS
source venv/bin/activate

# Windows
venv\Scripts\activate

pip install -r requirements.txt
```

### Bước 2 — Cấu hình API key

```bash
cp .env.example .env
```

Mở file `.env` và điền API key:
```env
SECRET_KEY=django-insecure-your-random-key
DEBUG=True
OPENWEATHER_API_KEY=your_api_key_here   # ← bắt buộc
```

> **Lấy API key miễn phí:** https://openweathermap.org/api  
> Gói Free: 60 calls/phút, 1 triệu calls/tháng

### Bước 3 — Khởi tạo & chạy

```bash
# Tạo file db.sqlite3 và các bảng
mkdir -p logs
python manage.py makemigrations weather_app
python manage.py migrate

# Tạo tài khoản admin
python manage.py createsuperuser

# Thêm 8 thành phố Việt Nam + lấy dữ liệu từ API
python manage.py seed_cities

# Chạy server
python manage.py runserver
```

Mở trình duyệt: **http://localhost:8000**  
Django Admin: **http://localhost:8000/admin**

---

## 🌐 API Endpoints

| Method | URL | Mô tả |
|--------|-----|-------|
| GET | `/` | Dashboard tổng quan |
| GET | `/city/<id>/` | Chi tiết thành phố |
| GET | `/analysis/` | Trang phân tích |
| GET | `/cities/` | Quản lý thành phố |
| GET | `/api/fetch/<id>/` | Lấy dữ liệu mới từ OpenWeather |
| POST | `/api/add-city/` | Thêm thành phố `{name, country, lat, lon}` |
| GET | `/api/weather/<id>/` | JSON thời tiết hiện tại |
| GET | `/api/search-city/?q=...` | Tìm kiếm thành phố |
| GET | `/api/refresh-all/` | Cập nhật tất cả thành phố |

---

## 🗄️ Database Schema (SQLite)

```
City            → Danh sách thành phố theo dõi
WeatherRecord   → Dữ liệu thời tiết thực tế (lưu JSON thô từ API)
ForecastRecord  → Dự báo 5 ngày (3h/lần)
WeatherAlert    → Cảnh báo tự động: nắng nóng, gió mạnh, mưa lớn
DailyAnalysis   → Tổng hợp thống kê hàng ngày
```

---

## ⏰ Celery (tự động lấy dữ liệu — optional)

Cần Redis để chạy Celery:

```bash
# Terminal 1
celery -A weather_project worker -l info

# Terminal 2
celery -A weather_project beat -l info
```

| Task | Tần suất |
|------|----------|
| Lấy thời tiết hiện tại | Mỗi 30 phút |
| Lấy dự báo 5 ngày | Mỗi 3 giờ |
| Tổng hợp phân tích ngày | 00:05 hàng ngày |
| Kiểm tra & tạo cảnh báo | Mỗi giờ |

---

## 🛠️ Các lệnh hữu ích

```bash
# Thêm thành phố VN mặc định
python manage.py seed_cities

# Cập nhật thời tiết tất cả thành phố
python manage.py fetch_weather

# Cập nhật kèm dự báo
python manage.py fetch_weather --forecast

# Chỉ 1 thành phố
python manage.py fetch_weather --city "Hanoi"
```
