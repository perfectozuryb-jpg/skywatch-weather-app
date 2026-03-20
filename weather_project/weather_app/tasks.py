"""
Celery Tasks — Các tác vụ nền tự động
"""
import logging
from celery import shared_task
from django.utils import timezone
from django.db.models import Avg, Max, Min, Sum, Count

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def fetch_all_cities_weather(self):
    """Task: Lấy thời tiết hiện tại cho TẤT CẢ thành phố"""
    from .models import City
    from .services import OpenWeatherService

    service = OpenWeatherService()
    cities = City.objects.filter(is_active=True)
    success, failed = 0, 0

    for city in cities:
        try:
            record = service.get_current_weather(city)
            if record:
                success += 1
                logger.info(f"✅ [{city}] {record.temp}°C - {record.weather_description}")
            else:
                failed += 1
        except Exception as exc:
            failed += 1
            logger.error(f"❌ Lỗi lấy thời tiết [{city}]: {exc}")
            try:
                self.retry(exc=exc)
            except self.MaxRetriesExceededError:
                pass

    logger.info(f"📊 fetch_all_cities_weather: {success} thành công, {failed} thất bại")
    return {'success': success, 'failed': failed}


@shared_task(bind=True, max_retries=3, default_retry_delay=120)
def fetch_all_cities_forecast(self):
    """Task: Lấy dự báo 5 ngày cho TẤT CẢ thành phố"""
    from .models import City
    from .services import OpenWeatherService

    service = OpenWeatherService()
    cities = City.objects.filter(is_active=True)
    total_records = 0

    for city in cities:
        try:
            records = service.get_forecast(city)
            total_records += len(records)
            logger.info(f"📅 [{city}] Đã lưu {len(records)} bản ghi dự báo")
        except Exception as exc:
            logger.error(f"❌ Lỗi lấy forecast [{city}]: {exc}")

    logger.info(f"📊 fetch_all_cities_forecast: Tổng {total_records} bản ghi")
    return {'total_forecast_records': total_records}


@shared_task
def generate_daily_analysis():
    """Task: Tổng hợp phân tích thống kê hàng ngày"""
    from .models import City, WeatherRecord, DailyAnalysis
    from django.db.models.functions import TruncDate

    yesterday = (timezone.now() - timezone.timedelta(days=1)).date()
    cities = City.objects.filter(is_active=True)
    created_count = 0

    for city in cities:
        records = WeatherRecord.objects.filter(
            city=city,
            recorded_at__date=yesterday
        )

        if not records.exists():
            continue

        stats = records.aggregate(
            temp_avg=Avg('temp'),
            temp_min=Min('temp'),
            temp_max=Max('temp'),
            humidity_avg=Avg('humidity'),
            wind_avg=Avg('wind_speed'),
            rain_total=Sum('rain_1h'),
        )

        # Tìm thời tiết phổ biến nhất trong ngày
        dominant = (records.values('weather_main')
                    .annotate(count=Count('id'))
                    .order_by('-count')
                    .first())

        analysis, created = DailyAnalysis.objects.update_or_create(
            city=city,
            date=yesterday,
            defaults={
                'temp_avg': round(stats['temp_avg'] or 0, 2),
                'temp_min': round(stats['temp_min'] or 0, 2),
                'temp_max': round(stats['temp_max'] or 0, 2),
                'humidity_avg': round(stats['humidity_avg'] or 0, 2),
                'wind_speed_avg': round(stats['wind_avg'] or 0, 2),
                'rain_total': round(stats['rain_total'] or 0, 2),
                'dominant_weather': dominant['weather_main'] if dominant else 'N/A',
            }
        )

        if created:
            created_count += 1
            logger.info(f"📊 Đã tạo phân tích ngày {yesterday} cho {city}")

    return {'created': created_count, 'date': str(yesterday)}


@shared_task
def check_and_create_alerts():
    """Task: Kiểm tra và tạo cảnh báo thời tiết tự động"""
    from .models import City, WeatherRecord, WeatherAlert

    cities = City.objects.filter(is_active=True)
    alerts_created = 0
    now = timezone.now()

    for city in cities:
        latest = WeatherRecord.objects.filter(city=city).first()
        if not latest:
            continue

        def create_alert(alert_type, severity, message):
            nonlocal alerts_created
            # Tránh tạo trùng cảnh báo trong 6 tiếng
            exists = WeatherAlert.objects.filter(
                city=city,
                alert_type=alert_type,
                is_active=True,
                created_at__gte=now - timezone.timedelta(hours=6)
            ).exists()
            if not exists:
                WeatherAlert.objects.create(
                    city=city,
                    alert_type=alert_type,
                    severity=severity,
                    message=message,
                    start_time=now,
                    end_time=now + timezone.timedelta(hours=6),
                )
                alerts_created += 1
                logger.warning(f"⚠️  Cảnh báo [{severity}] {city}: {alert_type}")

        # Kiểm tra nhiệt độ cao
        if latest.temp >= 38:
            create_alert('Nắng nóng cực đoan', 'extreme',
                f'Nhiệt độ {latest.temp}°C tại {city}. Nguy hiểm cho sức khỏe!')
        elif latest.temp >= 35:
            create_alert('Nắng nóng', 'high',
                f'Nhiệt độ {latest.temp}°C tại {city}. Hạn chế ra ngoài trời.')

        # Kiểm tra gió mạnh
        if latest.wind_speed >= 20:
            create_alert('Gió mạnh cấp nguy hiểm', 'extreme',
                f'Tốc độ gió {latest.wind_speed} m/s tại {city}. Nguy hiểm!')
        elif latest.wind_speed >= 14:
            create_alert('Gió mạnh', 'high',
                f'Tốc độ gió {latest.wind_speed} m/s tại {city}. Cẩn thận khi đi lại.')

        # Kiểm tra mưa lớn
        rain = latest.rain_1h or 0
        if rain >= 30:
            create_alert('Mưa rất to', 'extreme',
                f'Lượng mưa {rain}mm/h tại {city}. Nguy cơ ngập lụt cao!')
        elif rain >= 15:
            create_alert('Mưa to', 'high',
                f'Lượng mưa {rain}mm/h tại {city}. Chú ý khi di chuyển.')

        # Kiểm tra giông bão
        if latest.weather_main == 'Thunderstorm':
            create_alert('Giông bão', 'high',
                f'Có giông bão tại {city}. Tránh ở ngoài trời và khu vực trống.')

        # Kiểm tra tầm nhìn thấp (sương mù)
        if latest.visibility and latest.visibility < 500:
            create_alert('Sương mù dày đặc', 'high',
                f'Tầm nhìn chỉ {latest.visibility}m tại {city}. Nguy hiểm giao thông!')

    logger.info(f"✅ check_alerts: Tạo {alerts_created} cảnh báo mới")
    return {'alerts_created': alerts_created}


@shared_task
def cleanup_old_data(days_to_keep=90):
    """Task: Xóa dữ liệu cũ hơn N ngày để tiết kiệm dung lượng DB"""
    from .models import WeatherRecord, ForecastRecord

    cutoff = timezone.now() - timezone.timedelta(days=days_to_keep)

    deleted_weather, _ = WeatherRecord.objects.filter(recorded_at__lt=cutoff).delete()
    deleted_forecast, _ = ForecastRecord.objects.filter(forecast_time__lt=cutoff).delete()

    logger.info(f"🗑️  Đã xóa {deleted_weather} bản ghi thời tiết & {deleted_forecast} bản ghi dự báo cũ")
    return {'deleted_weather': deleted_weather, 'deleted_forecast': deleted_forecast}
