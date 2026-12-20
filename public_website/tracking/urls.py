from django.urls import path
from . import api_views, views

app_name = 'tracking'

urlpatterns = [
    path('track/', views.track_entry_view, name='track_entry'),
    path('track/verify/', views.track_verify_step2_view, name='track_verify'),
    path('track/change/', views.track_change_number_view, name='track_change'),
    path('track/status/', views.track_status_view, name='track_status'),
    path('track/no-record/', views.track_no_record_view, name='track_no_record'),
    path('track/lockout/', views.track_lockout_view, name='track_lockout'),
    # API endpoints
    path('api/tracking/init/', api_views.TrackingInitAPIView.as_view(), name='api_tracking_init'),
    path('api/tracking/verify/', api_views.TrackingVerifyAPIView.as_view(), name='api_tracking_verify'),
    path('api/tracking/reset/', api_views.TrackingResetAPIView.as_view(), name='api_tracking_reset'),
    path('api/tracking/status/', api_views.TrackingStatusAPIView.as_view(), name='api_tracking_status'),
]
