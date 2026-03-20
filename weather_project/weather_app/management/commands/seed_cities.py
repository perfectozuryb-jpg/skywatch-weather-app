"""
Management command: Thêm các thành phố Việt Nam mặc định
Usage: python manage.py seed_cities
"""
from django.core.management.base import BaseCommand
from weather_app.models import City
from weather_app.services import OpenWeatherService


VIETNAM_CITIES = [
    {"name": "Ho Chi Minh", "country_code": "VN", "lat": 10.8231, "lon": 106.6297},
    {"name": "Hanoi", "country_code": "VN", "lat": 21.0245, "lon": 105.8412},
    {"name": "Da Nang", "country_code": "VN", "lat": 16.0544, "lon": 108.2022},
    {"name": "Can Tho", "country_code": "VN", "lat": 10.0452, "lon": 105.7469},
    {"name": "Nha Trang", "country_code": "VN", "lat": 12.2388, "lon": 109.1967},
    {"name": "Hue", "country_code": "VN", "lat": 16.4637, "lon": 107.5909},
    {"name": "Vung Tau", "country_code": "VN", "lat": 10.4113, "lon": 107.1362},
    {"name": "Da Lat", "country_code": "VN", "lat": 11.9465, "lon": 108.4419},
]


class Command(BaseCommand):
    help = 'Thêm các thành phố Việt Nam mặc định và lấy dữ liệu thời tiết'

    def add_arguments(self, parser):
        parser.add_argument('--no-fetch', action='store_true', help='Không lấy dữ liệu thời tiết ngay')

    def handle(self, *args, **options):
        service = OpenWeatherService()
        created_count = 0

        for city_data in VIETNAM_CITIES:
            city, created = City.objects.get_or_create(
                name=city_data['name'],
                country_code=city_data['country_code'],
                defaults={'lat': city_data['lat'], 'lon': city_data['lon']}
            )

            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f'✅ Đã thêm: {city}'))
            else:
                self.stdout.write(f'   ℹ️  Đã tồn tại: {city}')

            if not options['no_fetch']:
                try:
                    record = service.get_current_weather(city)
                    if record:
                        self.stdout.write(f'      🌡️  {record.temp}°C - {record.weather_description}')
                    service.get_forecast(city)
                    self.stdout.write(f'      📅 Đã lấy dự báo 5 ngày')
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'      ❌ Lỗi API: {e}'))

        self.stdout.write(self.style.SUCCESS(f'\n🎉 Đã thêm {created_count} thành phố mới!'))
        if not options['no_fetch']:
            self.stdout.write('💡 Dữ liệu thời tiết đã được lưu vào MySQL database')
