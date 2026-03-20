from django.urls import path
from . import views

app_name = 'weather_app'

urlpatterns = [
    path('',                    views.index,            name='index'),
    path('api/weather/',        views.api_weather,      name='api_weather'),
    path('api/geo/',            views.api_geo,          name='api_geo'),
    path('api/history/',        views.api_history,      name='api_history'),
]
