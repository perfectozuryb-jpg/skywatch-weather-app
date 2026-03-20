from django.contrib import admin
from .models import City, WeatherRecord, ForecastRecord, WeatherAlert, DailyAnalysis


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ['name', 'country_code', 'lat', 'lon', 'is_active', 'created_at']
    list_filter = ['is_active', 'country_code']
    search_fields = ['name', 'country_code']
    list_editable = ['is_active']


@admin.register(WeatherRecord)
class WeatherRecordAdmin(admin.ModelAdmin):
    list_display = ['city', 'recorded_at', 'temp', 'humidity', 'weather_main', 'wind_speed']
    list_filter = ['city', 'weather_main']
    search_fields = ['city__name']
    date_hierarchy = 'recorded_at'
    readonly_fields = ['raw_json']


@admin.register(ForecastRecord)
class ForecastRecordAdmin(admin.ModelAdmin):
    list_display = ['city', 'forecast_time', 'temp', 'humidity', 'weather_main', 'pop']
    list_filter = ['city', 'weather_main']
    date_hierarchy = 'forecast_time'


@admin.register(WeatherAlert)
class WeatherAlertAdmin(admin.ModelAdmin):
    list_display = ['city', 'alert_type', 'severity', 'start_time', 'end_time', 'is_active']
    list_filter = ['severity', 'is_active']
    list_editable = ['is_active']


@admin.register(DailyAnalysis)
class DailyAnalysisAdmin(admin.ModelAdmin):
    list_display = ['city', 'date', 'temp_avg', 'temp_min', 'temp_max', 'rain_total']
    list_filter = ['city']
    date_hierarchy = 'date'
