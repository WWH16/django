from django.contrib import admin
from django.urls import path, include
from dashboard.views import admin_osas_services
from django.conf import settings
from django.conf.urls.static import static
from django.views.decorators.cache import cache_control

urlpatterns = [
    path('admin/osas-services/', admin_osas_services, name='admin_osas_services'),
    path('admin/jsi18n/', cache_control(private=True, max_age=86400)(admin.site.i18n_javascript)),
    path('admin/', admin.site.urls),
    path('', include('system.urls')),
    path('student/', include('dashboard.urls')),
    path('accounts/', include('accounts.urls')),
    path('api/', include('api.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
