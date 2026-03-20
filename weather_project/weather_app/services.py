"""
Service layer để giao tiếp với OpenWeatherMap API
và lưu dữ liệu vào MySQL
"""
import requests
import logging
from datetime import datetime, timezone
from django.conf import settings
from django.utils import timezone as django_timezone
from .models import City, WeatherRecord, ForecastRecord, WeatherAlert, DailyAnalysis

logger = logging.getLogger(__name__)

BASE_URL = "https://api.openweathermap.org/data/2.5"
GEO_URL = "http://api.openweathermap.org/geo/1.0"


class OpenWeatherService:
    """Service chính để lấy và xử lý dữ liệu từ OpenWeatherMap API"""

    def __init__(self):
        self.api_key = settings.OPENWEATHER_API_KEY
        self.session = requests.Session()
        self.session.params = {'appid': self.api_key, 'units': 'metric', 'lang': 'vi'}

    def _make_request(self, url, params=None):
        """Thực hiện HTTP request tới API"""
        try:
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError:
            logger.error(f"Không thể kết nối tới {url}")
            return None
        except requests.exceptions.Timeout:
            logger.error(f"Timeout khi gọi {url}")
            return None
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP Error {e.response.status_code} khi gọi {url}: {e.response.text}")
            return None
        except Exception as e:
            logger.error(f"Lỗi không xác định: {e}")
            return None

    def geocode_city(self, city_name, country_code=None):
        """Lấy tọa độ địa lý của thành phố"""
        query = f"{city_name},{country_code}" if country_code else city_name
        url = f"{GEO_URL}/direct"
        data = self._make_request(url, params={'q': query, 'limit': 5})
        if data:
            return [{'name': item['name'], 'lat': item['lat'], 'lon': item['lon'],
                     'country': item['country']} for item in data]
        return []

    def get_current_weather(self, city: City):
        """Lấy thời tiết hiện tại cho thành phố"""
        url = f"{BASE_URL}/weather"
        data = self._make_request(url, params={'lat': city.lat, 'lon': city.lon})

        if not data:
            return None

        try:
            record = WeatherRecord(
                city=city,
                recorded_at=datetime.fromtimestamp(data['dt'], tz=timezone.utc),
                temp=data['main']['temp'],
                temp_feels_like=data['main']['feels_like'],
                temp_min=data['main']['temp_min'],
                temp_max=data['main']['temp_max'],
                pressure=data['main']['pressure'],
                humidity=data['main']['humidity'],
                visibility=data.get('visibility'),
                wind_speed=data['wind']['speed'],
                wind_direction=data['wind']['deg'],
                wind_gust=data['wind'].get('gust'),
                cloudiness=data['clouds']['all'],
                rain_1h=data.get('rain', {}).get('1h', 0),
                rain_3h=data.get('rain', {}).get('3h', 0),
                snow_1h=data.get('snow', {}).get('1h', 0),
                weather_main=data['weather'][0]['main'],
                weather_description=data['weather'][0]['description'],
                weather_icon=data['weather'][0]['icon'],
                sunrise=datetime.fromtimestamp(data['sys']['sunrise'], tz=timezone.utc) if 'sys' in data else None,
                sunset=datetime.fromtimestamp(data['sys']['sunset'], tz=timezone.utc) if 'sys' in data else None,
                raw_json=data,
            )
            record.save()
            logger.info(f"✅ Đã lưu thời tiết hiện tại: {city}")
            return record
        except Exception as e:
            logger.error(f"❌ Lỗi lưu dữ liệu thời tiết: {e}")
            return None

    def get_forecast(self, city: City, days=5):
        """Lấy dự báo thời tiết 5 ngày (3h/lần)"""
        url = f"{BASE_URL}/forecast"
        data = self._make_request(url, params={'lat': city.lat, 'lon': city.lon, 'cnt': days * 8})

        if not data:
            return []

        records = []
        for item in data.get('list', []):
            try:
                record = ForecastRecord(
                    city=city,
                    forecast_time=datetime.fromtimestamp(item['dt'], tz=timezone.utc),
                    temp=item['main']['temp'],
                    temp_min=item['main']['temp_min'],
                    temp_max=item['main']['temp_max'],
                    humidity=item['main']['humidity'],
                    pressure=item['main']['pressure'],
                    wind_speed=item['wind']['speed'],
                    cloudiness=item['clouds']['all'],
                    rain_3h=item.get('rain', {}).get('3h', 0),
                    pop=item.get('pop', 0),
                    weather_main=item['weather'][0]['main'],
                    weather_description=item['weather'][0]['description'],
                    weather_icon=item['weather'][0]['icon'],
                    raw_json=item,
                )
                record.save()
                records.append(record)
            except Exception as e:
                logger.error(f"Lỗi lưu forecast: {e}")

        logger.info(f"✅ Đã lưu {len(records)} bản ghi dự báo cho {city}")
        return records

    def get_air_quality(self, city: City):
        """Lấy chất lượng không khí"""
        url = f"{BASE_URL}/air_pollution"
        data = self._make_request(url, params={'lat': city.lat, 'lon': city.lon})
        if data and 'list' in data:
            return data['list'][0] if data['list'] else None
        return None

    def refresh_all_cities(self):
        """Làm mới dữ liệu cho tất cả thành phố đang hoạt động"""
        cities = City.objects.filter(is_active=True)
        results = {'success': 0, 'failed': 0}
        for city in cities:
            try:
                self.get_current_weather(city)
                self.get_forecast(city)
                results['success'] += 1
            except Exception as e:
                logger.error(f"Lỗi refresh {city}: {e}")
                results['failed'] += 1
        return results


class WeatherAnalysisService:
    """Service phân tích dữ liệu thời tiết"""

    def get_temperature_trend(self, city: City, days=7):
        """Xu hướng nhiệt độ theo ngày"""
        from django.db.models.functions import TruncDate
        from django.db.models import Avg, Max, Min
        cutoff = django_timezone.now() - django_timezone.timedelta(days=days)

        return (WeatherRecord.objects
                .filter(city=city, recorded_at__gte=cutoff)
                .annotate(date=TruncDate('recorded_at'))
                .values('date')
                .annotate(avg=Avg('temp'), max=Max('temp'), min=Min('temp'))
                .order_by('date'))

    def get_humidity_stats(self, city: City, days=7):
        """Thống kê độ ẩm"""
        from django.db.models import Avg, Max, Min
        cutoff = django_timezone.now() - django_timezone.timedelta(days=days)
        return WeatherRecord.objects.filter(city=city, recorded_at__gte=cutoff).aggregate(
            avg=Avg('humidity'), max=Max('humidity'), min=Min('humidity')
        )

    def get_rainfall_summary(self, city: City, days=30):
        """Tổng hợp lượng mưa"""
        from django.db.models.functions import TruncDate
        from django.db.models import Sum
        cutoff = django_timezone.now() - django_timezone.timedelta(days=days)
        return (WeatherRecord.objects
                .filter(city=city, recorded_at__gte=cutoff)
                .annotate(date=TruncDate('recorded_at'))
                .values('date')
                .annotate(total_rain=Sum('rain_1h'))
                .order_by('date'))

    def get_weather_distribution(self, city: City, days=30):
        """Phân phối loại thời tiết"""
        from django.db.models import Count
        cutoff = django_timezone.now() - django_timezone.timedelta(days=days)
        return (WeatherRecord.objects
                .filter(city=city, recorded_at__gte=cutoff)
                .values('weather_main')
                .annotate(count=Count('id'))
                .order_by('-count'))

    def get_hourly_temperature(self, city: City, hours=24):
        """Nhiệt độ theo giờ trong 24h"""
        cutoff = django_timezone.now() - django_timezone.timedelta(hours=hours)
        return WeatherRecord.objects.filter(
            city=city, recorded_at__gte=cutoff
        ).values('recorded_at', 'temp', 'humidity', 'wind_speed').order_by('recorded_at')

    def get_forecast_chart_data(self, city: City):
        """Dữ liệu biểu đồ dự báo 5 ngày"""
        cutoff = django_timezone.now()
        forecasts = ForecastRecord.objects.filter(
            city=city,
            forecast_time__gte=cutoff
        ).order_by('forecast_time')[:40]

        return {
            'labels': [f.forecast_time.strftime('%d/%m %H:%M') for f in forecasts],
            'temps': [round(f.temp, 1) for f in forecasts],
            'humidity': [f.humidity for f in forecasts],
            'rain': [round(f.rain_3h or 0, 2) for f in forecasts],
            'wind': [round(f.wind_speed, 1) for f in forecasts],
            'pop': [round(f.pop * 100, 0) for f in forecasts],
        }
