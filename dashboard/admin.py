from django.contrib import admin

# Register your models here.
# dashboard/admin.py
from django.contrib.admin import AdminSite

# Thêm link vào admin index
original_index = AdminSite.index

def custom_index(self, request, extra_context=None):
    extra_context = extra_context or {}
    extra_context['dashboard_url'] = '/dashboard/'
    return original_index(self, request, extra_context)

AdminSite.index = custom_index