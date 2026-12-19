from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from detector import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('history/', views.history_view, name='history'),
    path('api/history/live/', views.log_live_session, name='log_live_session'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('api/detect-frame/', views.detect_frame, name='detect_frame'),
    path('process-image/', views.process_image_view, name='process_image'),
    path('process-video/', views.process_video_view, name='process_video'),
    path('api/cctv/start/', views.start_cctv, name='start_cctv'),
    path('api/cctv/status/', views.cctv_status, name='cctv_status'),
    path('api/cctv/stop/', views.stop_cctv, name='stop_cctv'),
    path('cctv/stream/', views.cctv_stream, name='cctv_stream'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
