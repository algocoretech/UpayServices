from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/admin/', include('admin_api.urls')),
    path('', include('tracking.urls')),
    path('', include('website.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler400 = 'website.views.error_400_view'
handler403 = 'website.views.error_403_view'
handler404 = 'website.views.error_404_view'
handler500 = 'website.views.error_500_view'
