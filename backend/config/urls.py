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
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path, re_path

from apps.core.views import api_not_found

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.care.urls")),
    path("api/", include("apps.medications.urls")),
    path("api/", include("apps.appointments.urls")),
    path("api/", include("apps.reminders.urls")),
    path("api/", include("apps.uploads.urls")),
    re_path(r"^api/", api_not_found),
]

# Django looks for this exact name. It runs when a view crashes and DEBUG is off.
handler500 = "apps.core.views.server_error"
