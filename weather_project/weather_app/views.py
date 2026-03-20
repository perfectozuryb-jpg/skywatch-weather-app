import logging
import requests
from datetime import datetime, timezone

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.conf import settings

from .models import City, WeatherRecord, ForecastRecord

logger = logging.getLogger(__name__)
BASE_URL = 'https://api.openweathermap.org/data/2.5'


def index(request):
    return render(request, 'weather_app/index.html')


@require_GET
def api_weather(request):
    """
    Nhận lat, lon, name, country, id từ frontend
    → Gọi OpenWeather API (key giữ ở server)
    → Lưu SQLite
    → Trả JSON về frontend
    """
    lat     = request.GET.get('lat')
    lon     = request.GET.get('lon')
    name    = request.GET.get('name', '')
    country = request.GET.get('country', '')
    city_id = request.GET.get('id')

    if not lat or not lon:
        return JsonResponse({'error': 'Thiếu lat/lon'}, status=400)

    api_key = settings.OPENWEATHER_API_KEY
    if not api_key:
        return JsonResponse({'error': 'Chưa cấu hình OPENWEATHER_API_KEY trong .env'}, status=500)

    params = {
        'lat': lat, 'lon': lon,
        'appid': api_key,
        'units': 'metric',
        'lang': 'vi',
    }

    try:
        w_res = requests.get(f'{BASE_URL}/weather',  params=params, timeout=8)
        f_res = requests.get(f'{BASE_URL}/forecast', params={**params, 'cnt': 40}, timeout=8)
        w_res.raise_for_status()
        f_res.raise_for_status()
        weather  = w_res.json()
        forecast = f_res.json()
    except requests.exceptions.Timeout:
        return JsonResponse({'error': 'OpenWeather API timeout'}, status=504)
    except requests.exceptions.HTTPError as e:
        return JsonResponse({'error': f'API lỗi {e.response.status_code}'}, status=502)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    # Lưu vào SQLite
    try:
        city, _ = City.objects.get_or_create(
            name=name or weather.get('name', ''),
            country_code=country,
            defaults={'lat': float(lat), 'lon': float(lon)}
        )

        record = WeatherRecord(
            city=city,
            recorded_at=datetime.fromtimestamp(weather['dt'], tz=timezone.utc),
            temp=weather['main']['temp'],
            temp_feels_like=weather['main']['feels_like'],
            temp_min=weather['main']['temp_min'],
            temp_max=weather['main']['temp_max'],
            pressure=weather['main']['pressure'],
            humidity=weather['main']['humidity'],
            visibility=weather.get('visibility'),
            wind_speed=weather['wind']['speed'],
            wind_direction=weather['wind'].get('deg', 0),
            wind_gust=weather['wind'].get('gust'),
            cloudiness=weather['clouds']['all'],
            rain_1h=weather.get('rain', {}).get('1h', 0),
            rain_3h=weather.get('rain', {}).get('3h', 0),
            snow_1h=weather.get('snow', {}).get('1h', 0),
            weather_main=weather['weather'][0]['main'],
            weather_description=weather['weather'][0]['description'],
            weather_icon=weather['weather'][0]['icon'],
            raw_json=weather,
        )
        if 'sys' in weather:
            record.sunrise = datetime.fromtimestamp(weather['sys']['sunrise'], tz=timezone.utc)
            record.sunset  = datetime.fromtimestamp(weather['sys']['sunset'],  tz=timezone.utc)
        record.save()

        for item in forecast.get('list', []):
            try:
                ForecastRecord.objects.create(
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
            except Exception:
                pass

        logger.info(f"Saved: {city} — {record.temp}°C")

    except Exception as e:
        logger.error(f"DB save error: {e}")

    return JsonResponse({'weather': weather, 'forecast': forecast})


@require_GET
def api_geo(request):
    """
    Fallback tìm thành phố khi không có city.list.json
    Nhận: q=Hanoi
    Trả: { results: [{name, state, country, lat, lon}, ...] }
    """
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'results': []})

    api_key = settings.OPENWEATHER_API_KEY
    try:
        res = requests.get(
            'https://api.openweathermap.org/geo/1.0/direct',
            params={'q': q, 'limit': 6, 'appid': api_key},
            timeout=6
        )
        data = res.json()
        results = [
            {'name': d['name'], 'state': d.get('state', ''),
             'country': d['country'], 'lat': d['lat'], 'lon': d['lon']}
            for d in data
        ]
        return JsonResponse({'results': results})
    except Exception as e:
        return JsonResponse({'results': [], 'error': str(e)})


@require_GET
def api_history(request):
    """
    Xem lịch sử thời tiết đã lưu
    Nhận: city=Hanoi&country=VN&limit=20
    """
    name    = request.GET.get('city', '')
    country = request.GET.get('country', '')
    limit   = int(request.GET.get('limit', 20))

    qs = WeatherRecord.objects.select_related('city')
    if name:    qs = qs.filter(city__name__icontains=name)
    if country: qs = qs.filter(city__country_code=country)

    records = qs.order_by('-recorded_at')[:limit]
    return JsonResponse({'status': 'ok', 'records': [
        {'city': r.city.name, 'country': r.city.country_code,
         'recorded_at': r.recorded_at.isoformat(),
         'temp': r.temp, 'humidity': r.humidity,
         'weather': r.weather_main, 'description': r.weather_description,
         'wind_speed': r.wind_speed, 'rain_1h': r.rain_1h}
        for r in records
    ]})