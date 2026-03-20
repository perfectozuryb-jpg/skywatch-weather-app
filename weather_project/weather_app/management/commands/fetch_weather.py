"""
Management command: Lấy dữ liệu thời tiết cho tất cả thành phố
Usage: python manage.py fetch_weather
"""
from django.core.management.base import BaseCommand
from weather_app.models import City
from weather_app.services import OpenWeatherService


class Command(BaseCommand):
    help = 'Lấy dữ liệu thời tiết mới nhất từ OpenWeatherMap cho tất cả thành phố'

    def add_arguments(self, parser):
        parser.add_argument('--city', type=str, help='Tên thành phố cụ thể')
        parser.add_argument('--forecast', action='store_true', help='Lấy thêm dữ liệu dự báo')

    def handle(self, *args, **options):
        service = OpenWeatherService()

        if options['city']:
            cities = City.objects.filter(name__icontains=options['city'], is_active=True)
        else:
            cities = City.objects.filter(is_active=True)

        if not cities.exists():
            self.stdout.write(self.style.WARNING('⚠️  Không có thành phố nào. Thêm thành phố trước.'))
            return

        for city in cities:
            self.stdout.write(f'🌍 Đang lấy dữ liệu: {city}...')
            record = service.get_current_weather(city)
            if record:
                self.stdout.write(self.style.SUCCESS(
                    f'   ✅ {city.name}: {record.temp}°C, {record.weather_description}'
                ))
            else:
                self.stdout.write(self.style.ERROR(f'   ❌ Lỗi khi lấy dữ liệu cho {city}'))

            if options['forecast']:
                forecasts = service.get_forecast(city)
                self.stdout.write(f'   📅 Đã lấy {len(forecasts)} bản ghi dự báo')

        self.stdout.write(self.style.SUCCESS('\n🎉 Hoàn thành!'))
