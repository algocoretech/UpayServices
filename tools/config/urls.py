from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('portal.urls', namespace='portal')),
]

handler400 = 'portal.views.error_400_view'
handler403 = 'portal.views.error_403_view'
handler404 = 'portal.views.error_404_view'
handler500 = 'portal.views.error_500_view'
