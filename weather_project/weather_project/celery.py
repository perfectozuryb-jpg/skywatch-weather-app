"""
Celery configuration cho Weather Project
Tự động lấy dữ liệu thời tiết theo lịch
"""
import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'weather_project.settings')

app = Celery('weather_project')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# ── Lịch tự động lấy dữ liệu ──────────────────────────────────────────────
app.conf.beat_schedule = {
    # Lấy thời tiết hiện tại mỗi 30 phút
    'fetch-current-weather-every-30min': {
        'task': 'weather_app.tasks.fetch_all_cities_weather',
        'schedule': crontab(minute='*/30'),
    },
    # Lấy dự báo mỗi 3 tiếng
    'fetch-forecast-every-3h': {
        'task': 'weather_app.tasks.fetch_all_cities_forecast',
        'schedule': crontab(minute=0, hour='*/3'),
    },
    # Tổng hợp phân tích hàng ngày lúc 00:05
    'daily-analysis-midnight': {
        'task': 'weather_app.tasks.generate_daily_analysis',
        'schedule': crontab(minute=5, hour=0),
    },
    # Tạo cảnh báo tự động mỗi giờ
    'check-weather-alerts-hourly': {
        'task': 'weather_app.tasks.check_and_create_alerts',
        'schedule': crontab(minute=0),
    },
}
