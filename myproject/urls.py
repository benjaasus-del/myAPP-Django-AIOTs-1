"""
URL configuration for myproject project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from myapp import views

urlpatterns = [
    path('', views.landing_page, name='landing_page'),
    path('admin/', admin.site.urls),
    path('api/boards/', views.boards_api, name='boards_api'),
    path('api/boards/<str:board_id>/', views.board_detail_api, name='board_detail_api'),
    path('api/boards/<str:board_id>/telemetry/', views.board_telemetry_history, name='board_telemetry_history'),
    path('api/boards/<str:board_id>/telemetry/latest/', views.latest_telemetry_api, name='latest_telemetry_api'),
    path('api/boards/<str:board_id>/control/relay/', views.relay_control, name='relay_control'),
    path('api/boards/<str:board_id>/control/reboot/', views.reboot_board, name='reboot_board'),
    path('api/boards/<str:board_id>/control/ping/', views.ping_board, name='ping_board'),
]
