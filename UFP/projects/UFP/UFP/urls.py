from django.contrib import admin
from django.urls import path, include
from dashboard.views import admin_osas_services
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Custom admin page (must be before default admin route)
    path('admin/osas-services/', admin_osas_services, name='admin_osas_services'),
    path('admin/', admin.site.urls),
    path('', include('system.urls')),
    path('student/', include('dashboard.urls')),
    path('accounts/', include('accounts.urls')),
    path('api/', include('api.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
