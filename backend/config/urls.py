"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path

from apps.uat import views as uat_views
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.uat import views as uat_views

urlpatterns = [
    path("admin/", admin.site.urls),
    # Log kunjungan UAT (404 di luar mode multi-salinan).
    path("uat/kejadian/", uat_views.visit_event, name="uat-visit-event"),
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),
    path(
        "",
        include("apps.dashboard.urls"),
    ),
    path(
        "indikator/",
        include("apps.indicators.urls"),
    ),
    path(
        "notifikasi/",
        include("apps.notifications.urls"),
    ),
    path(
        "pengguna/",
        include("apps.accounts.urls"),
    ),
]
