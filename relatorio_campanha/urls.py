# Arquivo: relatorio_campanha/urls.py
from django.urls import path
from . import views # Importa as views do nosso app

# Este nome é importante para referenciar as URLs no código HTML
app_name = 'relatorio_campanha'

urlpatterns = [
    # Ex: http://127.0.0.1:8000/relatorio/upload/
    # Esta será a nossa página principal para fazer o upload dos arquivos
    path('upload/', views.upload_view, name='upload_view'),
    path('lote/<int:lote_id>/', views.lote_detail_view, name='lote_detail_view'),
    path('lote/<int:lote_id>/export/', views.export_lote_to_excel, name='export_lote_to_excel'),

]