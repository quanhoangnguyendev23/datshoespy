# dashboard/urls.py  (tạo file mới)
from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
   path('', views.dashboard_stats, name='stats'),
path('stats/', views.dashboard_stats, name='stats'),
]