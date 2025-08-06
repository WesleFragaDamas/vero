# Arquivo: vero/vero/urls.py
from django.contrib import admin
from django.urls import path, include # Adicione 'include' aqui

urlpatterns = [
    path('admin/', admin.site.urls),
    # Qualquer URL que começar com 'relatorio/' será redirecionada
    # para ser tratada pelo nosso app 'relatorio_campanha'
    path('relatorio/', include('relatorio_campanha.urls')),
]