# Arquivo: relatorio_campanha/models.py
from django.db import models


class LoteCampanha(models.Model):
    """
    Representa o upload de um arquivo de campanha.
    Cada vez que o usuário sobe um arquivo base, um novo LoteCampanha é criado.
    Isso agrupa todos os envios de uma mesma importação.
    """
    nome_arquivo_original = models.CharField(max_length=255, help_text="Nome do arquivo Excel que foi importado")
    data_upload = models.DateTimeField(auto_now_add=True, help_text="Data e hora em que o lote foi processado")
    total_clientes_unicos = models.IntegerField(default=0)
    total_telefones_unicos = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.nome_arquivo_original} - {self.data_upload.strftime('%d/%m/%Y %H:%M')}"

    class Meta:
        verbose_name = "Lote de Campanha"
        verbose_name_plural = "Lotes de Campanha"
        ordering = ['-data_upload']


class Envio(models.Model):
    """
    Armazena cada envio individual.
    Um envio é a combinação única de um Lote, um Cliente (CNPJCPF) e um Telefone.
    """
    # Constantes para o campo de status (boa prática)
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('ENVIADO', 'Enviado'),
        ('ENTREGUE', 'Entregue'),
        ('LIDO', 'Lido'),
        ('FALHA', 'Falha no Envio'),
    ]

    # Relacionamento: Cada envio pertence a um Lote de Campanha.
    lote = models.ForeignKey(LoteCampanha, on_delete=models.CASCADE, related_name='envios')

    # --- Dados vindos do Arquivo Base ---
    cnpj_cpf = models.CharField(max_length=18, db_index=True, help_text="CNPJ ou CPF do cliente")
    nome_cliente = models.CharField(max_length=255, help_text="Nome do cliente")
    telefone_enviado = models.CharField(max_length=20, db_index=True,
                                        help_text="O número de telefone para o qual a mensagem foi enviada")
    template = models.CharField(max_length=100, blank=True, null=True, help_text="Nome do template usado")

    # --- Dados a serem preenchidos pelos Arquivos de Retorno ---
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDENTE', db_index=True)
    data_envio = models.DateTimeField(null=True, blank=True, help_text="Data e hora do envio da mensagem")
    data_entrega = models.DateTimeField(null=True, blank=True, help_text="Data e hora da entrega da mensagem")
    data_leitura = models.DateTimeField(null=True, blank=True, help_text="Data e hora da leitura da mensagem")
    motivo_falha = models.TextField(blank=True, null=True, help_text="Descrição do erro, caso o envio falhe")

    # --- Dados de Auditoria ---
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cliente {self.cnpj_cpf} -> Tel {self.telefone_enviado} [{self.status}]"

    class Meta:
        verbose_name = "Envio de Mensagem"
        verbose_name_plural = "Envios de Mensagens"
        # Garante que, para um mesmo LOTE, a combinação de CNPJ e Telefone seja única.
        # Isso impede que o número '51996103346' seja cadastrado duas vezes para a cliente Juliete no mesmo upload.
        unique_together = ('lote', 'cnpj_cpf', 'telefone_enviado')
        ordering = ['-data_criacao']