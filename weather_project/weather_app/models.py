from django.db import models
from django.utils import timezone


class City(models.Model):
    """Thành phố được theo dõi thời tiết"""
    name = models.CharField(max_length=100, verbose_name="Tên thành phố")
    country_code = models.CharField(max_length=5, verbose_name="Mã quốc gia")
    lat = models.FloatField(verbose_name="Vĩ độ")
    lon = models.FloatField(verbose_name="Kinh độ")
    openweather_city_id = models.IntegerField(null=True, blank=True, verbose_name="ID OpenWeather")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Thành phố"
        verbose_name_plural = "Danh sách thành phố"
        unique_together = ('name', 'country_code')
        ordering = ['name']

    def __str__(self):
        return f"{self.name}, {self.country_code}"


class WeatherRecord(models.Model):
    """Bản ghi dữ liệu thời tiết thực tế từ API"""
    WEATHER_ICONS = [
        ('01d', 'Nắng'), ('02d', 'Ít mây'), ('03d', 'Nhiều mây'),
        ('04d', 'U ám'), ('09d', 'Mưa rào'), ('10d', 'Mưa'),
        ('11d', 'Giông'), ('13d', 'Tuyết'), ('50d', 'Sương mù'),
    ]

    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='weather_records')
    recorded_at = models.DateTimeField(verbose_name="Thời gian ghi nhận")

    # Nhiệt độ
    temp = models.FloatField(verbose_name="Nhiệt độ (°C)")
    temp_feels_like = models.FloatField(verbose_name="Cảm giác như (°C)")
    temp_min = models.FloatField(verbose_name="Nhiệt độ thấp nhất (°C)")
    temp_max = models.FloatField(verbose_name="Nhiệt độ cao nhất (°C)")

    # Khí quyển
    pressure = models.FloatField(verbose_name="Áp suất (hPa)")
    humidity = models.IntegerField(verbose_name="Độ ẩm (%)")
    visibility = models.IntegerField(null=True, blank=True, verbose_name="Tầm nhìn (m)")
    uv_index = models.FloatField(null=True, blank=True, verbose_name="Chỉ số UV")

    # Gió
    wind_speed = models.FloatField(verbose_name="Tốc độ gió (m/s)")
    wind_direction = models.IntegerField(verbose_name="Hướng gió (độ)")
    wind_gust = models.FloatField(null=True, blank=True, verbose_name="Gió giật (m/s)")

    # Mây & Mưa
    cloudiness = models.IntegerField(verbose_name="Mây che phủ (%)")
    rain_1h = models.FloatField(null=True, blank=True, default=0, verbose_name="Lượng mưa 1h (mm)")
    rain_3h = models.FloatField(null=True, blank=True, default=0, verbose_name="Lượng mưa 3h (mm)")
    snow_1h = models.FloatField(null=True, blank=True, default=0, verbose_name="Lượng tuyết 1h (mm)")

    # Thời tiết mô tả
    weather_main = models.CharField(max_length=50, verbose_name="Loại thời tiết")
    weather_description = models.CharField(max_length=200, verbose_name="Mô tả")
    weather_icon = models.CharField(max_length=10, choices=WEATHER_ICONS, verbose_name="Icon")

    # Mặt trời
    sunrise = models.DateTimeField(null=True, blank=True, verbose_name="Bình minh")
    sunset = models.DateTimeField(null=True, blank=True, verbose_name="Hoàng hôn")

    # Raw JSON từ API
    raw_json = models.JSONField(null=True, blank=True, verbose_name="Dữ liệu thô JSON")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Bản ghi thời tiết"
        verbose_name_plural = "Bản ghi thời tiết"
        ordering = ['-recorded_at']
        indexes = [
            models.Index(fields=['city', '-recorded_at']),
            models.Index(fields=['-recorded_at']),
        ]

    def __str__(self):
        return f"{self.city} - {self.recorded_at.strftime('%d/%m/%Y %H:%M')}"


class ForecastRecord(models.Model):
    """Dữ liệu dự báo thời tiết 5 ngày"""
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='forecasts')
    fetched_at = models.DateTimeField(auto_now_add=True, verbose_name="Thời gian lấy dữ liệu")
    forecast_time = models.DateTimeField(verbose_name="Thời gian dự báo")

    temp = models.FloatField(verbose_name="Nhiệt độ (°C)")
    temp_min = models.FloatField(verbose_name="Nhiệt độ thấp nhất")
    temp_max = models.FloatField(verbose_name="Nhiệt độ cao nhất")
    humidity = models.IntegerField(verbose_name="Độ ẩm (%)")
    pressure = models.FloatField(verbose_name="Áp suất (hPa)")
    wind_speed = models.FloatField(verbose_name="Tốc độ gió (m/s)")
    cloudiness = models.IntegerField(verbose_name="Mây che phủ (%)")
    rain_3h = models.FloatField(null=True, blank=True, default=0, verbose_name="Lượng mưa 3h (mm)")
    pop = models.FloatField(default=0, verbose_name="Xác suất mưa")

    weather_main = models.CharField(max_length=50)
    weather_description = models.CharField(max_length=200)
    weather_icon = models.CharField(max_length=10)

    raw_json = models.JSONField(null=True, blank=True)

    class Meta:
        verbose_name = "Dự báo thời tiết"
        verbose_name_plural = "Dự báo thời tiết"
        ordering = ['forecast_time']
        indexes = [
            models.Index(fields=['city', 'forecast_time']),
        ]

    def __str__(self):
        return f"Dự báo {self.city} - {self.forecast_time.strftime('%d/%m/%Y %H:%M')}"


class WeatherAlert(models.Model):
    """Cảnh báo thời tiết nguy hiểm"""
    SEVERITY_CHOICES = [
        ('low', 'Thấp'),
        ('medium', 'Trung bình'),
        ('high', 'Cao'),
        ('extreme', 'Cực kỳ nguy hiểm'),
    ]

    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='alerts')
    alert_type = models.CharField(max_length=100, verbose_name="Loại cảnh báo")
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, verbose_name="Mức độ")
    message = models.TextField(verbose_name="Nội dung cảnh báo")
    start_time = models.DateTimeField(verbose_name="Bắt đầu")
    end_time = models.DateTimeField(verbose_name="Kết thúc")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cảnh báo thời tiết"
        verbose_name_plural = "Cảnh báo thời tiết"
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_severity_display()}] {self.city} - {self.alert_type}"


class DailyAnalysis(models.Model):
    """Phân tích thống kê hàng ngày"""
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='daily_analyses')
    date = models.DateField(verbose_name="Ngày")

    temp_avg = models.FloatField(verbose_name="Nhiệt độ trung bình")
    temp_min = models.FloatField(verbose_name="Nhiệt độ thấp nhất")
    temp_max = models.FloatField(verbose_name="Nhiệt độ cao nhất")
    humidity_avg = models.FloatField(verbose_name="Độ ẩm trung bình")
    wind_speed_avg = models.FloatField(verbose_name="Tốc độ gió trung bình")
    rain_total = models.FloatField(default=0, verbose_name="Tổng lượng mưa (mm)")
    dominant_weather = models.CharField(max_length=50, verbose_name="Thời tiết chủ đạo")

    class Meta:
        verbose_name = "Phân tích hàng ngày"
        unique_together = ('city', 'date')
        ordering = ['-date']

    def __str__(self):
        return f"{self.city} - {self.date}"
