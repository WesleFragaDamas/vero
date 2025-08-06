# Arquivo: relatorio_campanha/views.py

from django.http import HttpResponse # Adicione este import
import io # Adicione este import

from django.shortcuts import render, redirect
from django.contrib import messages
from django.db import transaction
from django.utils import timezone  # <-- IMPORT ADICIONADO
import pandas as pd
from datetime import datetime

from .models import LoteCampanha, Envio

from django.shortcuts import render, redirect, get_object_or_404 # adicione get_object_or_404
from django.contrib import messages
from django.db import transaction, models # adicione models
from django.db.models import Count, Q # adicione Count e Q
from django.utils import timezone

def upload_view(request):
    """
    View principal que lida com:
    - Exibição da página e listagem de lotes (GET).
    - Processamento do upload do arquivo base (POST).
    - Processamento do upload dos arquivos de retorno (POST).
    """

    if request.method == 'POST':

        if 'processar_base' in request.POST:
            arquivo_base = request.FILES.get('arquivo_base')
            if not arquivo_base:
                messages.error(request, "Nenhum arquivo base foi selecionado.")
                return redirect('relatorio_campanha:upload_view')

            try:
                with transaction.atomic():
                    lote = LoteCampanha.objects.create(nome_arquivo_original=arquivo_base.name)
                    df = pd.read_excel(arquivo_base)
                    colunas_telefone = [f'TELEFONE{i}' for i in range(1, 9)]
                    envios_para_criar = []
                    clientes_processados = set()
                    telefones_unicos_no_lote = set()

                    for index, row in df.iterrows():
                        cnpj_cpf_cliente = row.get('CNPJCPF')
                        nome_cliente = row.get('CLIENTE')
                        template = row.get('TEMPLATES')

                        if pd.notna(cnpj_cpf_cliente):
                            clientes_processados.add(str(cnpj_cpf_cliente))

                        telefones_ja_adicionados_para_este_cliente = set()

                        for coluna in colunas_telefone:
                            telefone = row.get(coluna)
                            if pd.isna(telefone):
                                continue

                            telefone_limpo = str(int(telefone))
                            if telefone_limpo in telefones_ja_adicionados_para_este_cliente:
                                continue

                            envios_para_criar.append(
                                Envio(
                                    lote=lote,
                                    cnpj_cpf=cnpj_cpf_cliente,
                                    nome_cliente=nome_cliente,
                                    telefone_enviado=telefone_limpo,
                                    template=template
                                )
                            )
                            telefones_ja_adicionados_para_este_cliente.add(telefone_limpo)
                            telefones_unicos_no_lote.add(telefone_limpo)

                    Envio.objects.bulk_create(envios_para_criar, ignore_conflicts=True)

                    lote.total_clientes_unicos = len(clientes_processados)
                    lote.total_telefones_unicos = len(telefones_unicos_no_lote)
                    lote.save()

                    messages.success(request,
                                     f"Lote '{lote.nome_arquivo_original}' processado com sucesso! {len(envios_para_criar)} envios criados.")

            except Exception as e:
                messages.error(request, f"Ocorreu um erro ao processar o arquivo base: {e}")

            return redirect('relatorio_campanha:upload_view')

        elif 'atualizar_lote' in request.POST:
            lote_id = request.POST.get('lote_existente')
            arquivos_retorno = request.FILES.getlist('arquivos_retorno')

            if not lote_id:
                messages.error(request, "Você deve selecionar um Lote de Campanha para atualizar.")
                return redirect('relatorio_campanha:upload_view')
            if not arquivos_retorno:
                messages.error(request, "Você deve selecionar pelo menos um arquivo de retorno.")
                return redirect('relatorio_campanha:upload_view')

            try:
                lote_para_atualizar = LoteCampanha.objects.get(id=lote_id)
                total_atualizado = 0

                for arquivo in arquivos_retorno:
                    if arquivo.name.endswith('.csv'):
                        df_retorno = pd.read_csv(arquivo, dtype={'CPF/CNPJ': str}, sep=None, engine='python')
                    else:
                        df_retorno = pd.read_excel(arquivo, dtype={'CPF/CNPJ': str})

                    for index, row in df_retorno.iterrows():
                        cnpj_cpf = row.get('CPF/CNPJ')
                        telefone = str(row.get('Telefone'))
                        resultado = row.get('Resultado')
                        data_entregue_str = row.get('Entregue')
                        data_lido_str = row.get('Lido')

                        data_entregue = pd.to_datetime(data_entregue_str, format='%d/%m/%Y %H:%M', errors='coerce')
                        data_lido = pd.to_datetime(data_lido_str, format='%d/%m/%Y %H:%M', errors='coerce')

                        status_final = 'FALHA'
                        motivo_falha = resultado
                        if not pd.isna(data_lido):
                            status_final = 'LIDO'
                            motivo_falha = None
                        elif not pd.isna(data_entregue):
                            status_final = 'ENTREGUE'
                            motivo_falha = None
                        elif resultado == 'OK':
                            status_final = 'ENVIADO'
                            motivo_falha = None

                        # --- CÓDIGO CORRIGIDO AQUI ---
                        envios_atualizados = Envio.objects.filter(
                            lote=lote_para_atualizar,
                            cnpj_cpf=cnpj_cpf,
                            telefone_enviado=telefone
                        ).update(
                            status=status_final,
                            data_entrega=data_entregue if not pd.isna(data_entregue) else None,
                            data_leitura=data_lido if not pd.isna(data_lido) else None,
                            motivo_falha=motivo_falha,
                            data_atualizacao=timezone.now()
                        )
                        # --- FIM DA CORREÇÃO ---
                        total_atualizado += envios_atualizados

                messages.success(request,
                                 f"Lote '{lote_para_atualizar.nome_arquivo_original}' atualizado. {total_atualizado} registros foram modificados.")

            except LoteCampanha.DoesNotExist:
                messages.error(request, "O lote selecionado não foi encontrado.")
            except Exception as e:
                messages.error(request, f"Ocorreu um erro ao processar os arquivos de retorno: {e}")

            return redirect('relatorio_campanha:upload_view')

    lotes_list = LoteCampanha.objects.all()
    filter_date = request.GET.get('filter_date', None)
    if filter_date:
        lotes_list = lotes_list.filter(data_upload__date=filter_date)

    context = {
        'lotes_list': lotes_list,
        'filter_date_value': filter_date,
    }

    return render(request, 'relatorio_campanha/upload_page.html', context)


def lote_detail_view(request, lote_id):
    """
    NOVA VERSÃO: Exibe o relatório agrupado por cliente, com detalhes expansíveis.
    """
    lote = get_object_or_404(LoteCampanha, id=lote_id)

    # Busca inicial de todos os envios do lote
    base_envios_list = Envio.objects.filter(lote=lote).order_by('nome_cliente')

    # --- Lógica de Filtro e Busca (agora aplicada na lista base) ---
    status_filter = request.GET.get('status_filter', '')
    search_query = request.GET.get('search_query', '')

    if status_filter:
        base_envios_list = base_envios_list.filter(status=status_filter)
    if search_query:
        base_envios_list = base_envios_list.filter(
            Q(cnpj_cpf__icontains=search_query) | Q(telefone_enviado__icontains=search_query) | Q(
                nome_cliente__icontains=search_query)
        )

    # --- AGRUPAMENTO E PROCESSAMENTO DOS DADOS ---
    clientes_data = {}
    status_hierarchy = {'LIDO': 5, 'ENTREGUE': 4, 'ENVIADO': 3, 'PENDENTE': 2, 'FALHA': 1}

    for envio in base_envios_list:
        cnpj = envio.cnpj_cpf
        if cnpj not in clientes_data:
            # Se é a primeira vez que vemos este cliente, inicializamos seus dados
            clientes_data[cnpj] = {
                'nome_cliente': envio.nome_cliente,
                'envios': [],
                'status_geral_val': 0,  # Valor numérico do melhor status
                'data_efetiva': None,
            }

        # Adiciona o envio atual à lista de envios deste cliente
        clientes_data[cnpj]['envios'].append(envio)

        # Atualiza o status geral do cliente (pega sempre o melhor status)
        status_atual_val = status_hierarchy.get(envio.status, 0)
        if status_atual_val > clientes_data[cnpj]['status_geral_val']:
            clientes_data[cnpj]['status_geral_val'] = status_atual_val

        # Atualiza a data efetiva (pega a data de leitura ou entrega mais antiga)
        data_relevante = envio.data_leitura or envio.data_entrega
        if data_relevante:
            if clientes_data[cnpj]['data_efetiva'] is None or data_relevante < clientes_data[cnpj]['data_efetiva']:
                clientes_data[cnpj]['data_efetiva'] = data_relevante

    # Converte o status geral de número para texto novamente
    val_to_status = {v: k for k, v in status_hierarchy.items()}
    for cnpj, data in clientes_data.items():
        data['status_geral'] = val_to_status.get(data['status_geral_val'], 'PENDENTE')

    # --- Estatísticas (agora calculadas a partir da lista original, antes do agrupamento) ---
    stats = Envio.objects.filter(lote=lote).aggregate(
        total=Count('id'),
        lido=Count('id', filter=Q(status='LIDO')),
        entregue=Count('id', filter=Q(status='ENTREGUE')),
        falha=Count('id', filter=Q(status='FALHA')),
        pendente=Count('id', filter=Q(status='PENDENTE')),
    )

    context = {
        'lote': lote,
        'clientes_data': clientes_data.values(),  # Passa os dados agrupados para o template
        'stats': stats,
        'status_choices': Envio.STATUS_CHOICES,
    }
    return render(request, 'relatorio_campanha/lote_detail.html', context)


# (no final do arquivo, depois da função lote_detail_view)

def export_lote_to_excel(request, lote_id):
    """
    Gera um arquivo Excel com os dados de um lote, respeitando os filtros aplicados.
    """
    lote = get_object_or_404(LoteCampanha, id=lote_id)

    # 1. REAPLICA EXATAMENTE OS MESMOS FILTROS DA PÁGINA DE DETALHES
    envios_list = Envio.objects.filter(lote=lote)

    status_filter = request.GET.get('status_filter', '')
    search_query = request.GET.get('search_query', '')

    if status_filter:
        envios_list = envios_list.filter(status=status_filter)
    if search_query:
        envios_list = envios_list.filter(
            Q(cnpj_cpf__icontains=search_query) |
            Q(telefone_enviado__icontains=search_query) |
            Q(nome_cliente__icontains=search_query)
        )

    # 2. SELECIONA OS CAMPOS DESEJADOS PARA O EXCEL
    data_to_export = envios_list.values(
        'cnpj_cpf',
        'nome_cliente',
        'telefone_enviado',
        'template',
        'status',
        'data_envio',
        'data_entrega',
        'data_leitura',
        'motivo_falha'
    )

    # 3. CRIA UM DATAFRAME COM PANDAS
    df = pd.DataFrame(list(data_to_export))

    # 4. RENOMEIA AS COLUNAS PARA UM FORMATO MAIS AMIGÁVEL
    df.rename(columns={
        'cnpj_cpf': 'CNPJ/CPF',
        'nome_cliente': 'Cliente',
        'telefone_enviado': 'Telefone Enviado',
        'template': 'Template',
        'status': 'Status Final',
        'data_envio': 'Data de Envio',
        'data_entrega': 'Data de Entrega',
        'data_leitura': 'Data de Leitura',
        'motivo_falha': 'Motivo da Falha'
    }, inplace=True)

    # Formata as colunas de data para remover o fuso horário (mais limpo no Excel)
    for col in ['Data de Envio', 'Data de Entrega', 'Data de Leitura']:
        if col in df.columns:
            # A correção está aqui: adicionamos .dt antes de strftime
            df[col] = pd.to_datetime(df[col]).dt.tz_localize(None).dt.strftime('%d/%m/%Y %H:%M:%S')

    # 5. GERA O ARQUIVO EXCEL EM MEMÓRIA
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Relatorio')

    # Prepara a resposta HTTP para o download
    buffer.seek(0)
    response = HttpResponse(
        buffer,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    # Define o nome do arquivo que será baixado
    response['Content-Disposition'] = f'attachment; filename="relatorio_lote_{lote.id}.xlsx"'

    return response
