"""
URL configuration for app project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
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
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from home.views import robots

urlpatterns = [
    path('robots.txt', robots, name='robots'),
    path('admin/', admin.site.urls),
    path('catalogue/', include('catalogue.urls')),
    path('adherents/', include('adherents.urls')),
    path('prets/', include('prets.urls')),
    path('paniers/', include('paniers.urls')),
    path('periodiques/', include('periodiques.urls')),
    path('suivi/', include('changelog.urls')),
    path('comptes/', include('accounts.urls')),
    path('administration/', include('identite.urls')),
    path('administration/', include('acces.urls')),
    path('administration/', include('accounts.urls_administration')),
    path('administration/', include('prets.urls_administration')),
    path('administration/', include('paniers.urls_administration')),
    path('', include('home.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
