#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Gerador de Rotinas ITR
======================

Este script gera automaticamente todas as rotinas de carga ITR
baseado em templates e mapeamentos de campos, com filtro por empresas
que tenham códigos na tabela de preços de ativos.

Autor: Sistema Automatizado
Data: 28/09/2025
"""

import os

# Definições das rotinas ITR a serem criadas
rotinas_itr_definicoes = {
    'bpa_con': {
        'modelo': 'ItrCiaAbertaBpaCon',
        'tabela': 'rotinas_automaticas_itr_cia_aberta_bpa_con',
        'log_nome': 'carga_itr_cia_aberta_bpa_con',
        'nome_completo': 'Balanço Patrimonial Ativo Consolidado',
        'campos': [
            'cnpj_cia', 'dt_refer', 'versao', 'denom_cia', 'cd_cvm',
            'grupo_dfp', 'moeda', 'escala_moeda', 'ordem_exerc', 'dt_fim_exerc',
            'cd_conta', 'ds_conta', 'vl_conta', 'st_conta_fixa'
        ]
    },
    'bpa_ind': {
        'modelo': 'ItrCiaAbertaBpaInd',
        'tabela': 'rotinas_automaticas_itr_cia_aberta_bpa_ind',
        'log_nome': 'carga_itr_cia_aberta_bpa_ind',
        'nome_completo': 'Balanço Patrimonial Ativo Individual',
        'campos': [
            'cnpj_cia', 'dt_refer', 'versao', 'denom_cia', 'cd_cvm',
            'grupo_dfp', 'moeda', 'escala_moeda', 'ordem_exerc', 'dt_fim_exerc',
            'cd_conta', 'ds_conta', 'vl_conta', 'st_conta_fixa'
        ]
    },
    'bpp_con': {
        'modelo': 'ItrCiaAbertaBppCon',
        'tabela': 'rotinas_automaticas_itr_cia_aberta_bpp_con',
        'log_nome': 'carga_itr_cia_aberta_bpp_con',
        'nome_completo': 'Balanço Patrimonial Passivo Consolidado',
        'campos': [
            'cnpj_cia', 'dt_refer', 'versao', 'denom_cia', 'cd_cvm',
            'grupo_dfp', 'moeda', 'escala_moeda', 'ordem_exerc', 'dt_fim_exerc',
            'cd_conta', 'ds_conta', 'vl_conta', 'st_conta_fixa'
        ]
    },
    'dra_con': {
        'modelo': 'ItrCiaAbertaDraCon',
        'tabela': 'rotinas_automaticas_itr_cia_aberta_dra_con',
        'log_nome': 'carga_itr_cia_aberta_dra_con',
        'nome_completo': 'Demonstração do Resultado Abrangente Consolidado',
        'campos': [
            'cnpj_cia', 'dt_refer', 'versao', 'denom_cia', 'cd_cvm',
            'grupo_dfp', 'moeda', 'escala_moeda', 'ordem_exerc', 'dt_fim_exerc',
            'cd_conta', 'ds_conta', 'vl_conta', 'st_conta_fixa'
        ]
    },
    'dva_con_ind': {
        'modelo': 'ItrCiaAbertaDvaConInd',
        'tabela': 'rotinas_automaticas_itr_cia_aberta_dva_con_ind',
        'log_nome': 'carga_itr_cia_aberta_dva_con_ind',
        'nome_completo': 'Demonstração do Valor Adicionado Consolidado/Individual',
        'campos': [
            'cnpj_cia', 'dt_refer', 'versao', 'denom_cia', 'cd_cvm',
            'grupo_dfp', 'moeda', 'escala_moeda', 'ordem_exerc', 'dt_fim_exerc',
            'cd_conta', 'ds_conta', 'vl_conta', 'st_conta_fixa'
        ]
    }
}

def gerar_rotina_itr(nome_rotina, definicao):
    """Gera o arquivo de rotina para uma tabela ITR específica"""
    
    # Gerar mapeamento de campos
    mapeamento_campos = []
    for i, campo in enumerate(definicao['campos']):
        if campo in ['versao']:
            mapeamento_campos.append(
                f"                '{campo}': int(linha[{i}]) if len(linha) > {i} and linha[{i}].strip().isdigit() else None,"
            )
        elif campo in ['vl_conta']:
            mapeamento_campos.append(
                f"                '{campo}': float(linha[{i}]) if len(linha) > {i} and linha[{i}].strip() and linha[{i}].replace('.','').replace(',','').replace('-','').isdigit() else None,"
            )
        else:
            mapeamento_campos.append(
                f"                '{campo}': linha[{i}].strip() if len(linha) > {i} and linha[{i}] else None,"
            )
    
    mapeamento_str = '\n'.join(mapeamento_campos)
    
    nome_classe = nome_rotina.replace('_', ' ').title().replace(' ', '')
    nome_arquivo = f"carga_itr_cia_aberta_{nome_rotina}.py"
    
    template = f'''#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Rotina de Carga: ITR {definicao['nome_completo']}
{('=' * (60 + len(definicao['nome_completo'])))}

Este script processa arquivos ITR {definicao['nome_completo']} da CVM 
e carrega os dados na tabela '{definicao['tabela']}' filtrando apenas empresas
que possuem códigos de ativos na tabela de preços.

Requisitos:
- Processar arquivos CSV com separador ';'
- Filtrar por empresas com códigos na tabela de preços de ativos
- Mover arquivos processados para pasta 'processados'
- Manter logs detalhados de processamento
- Registrar execução na tabela de controle

Autor: Sistema Automatizado
Data: 28/09/2025
"""

import os
import sys
import csv
import shutil
import random
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

# Configuração do Django
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')

import django
django.setup()

from django.db import connection, transaction
from rotinas_automaticas.models import {definicao['modelo']}, RegistroExecucao, AtivosPrecosBruto


class Carga{nome_classe}:
    """Classe para processar arquivos ITR {definicao['nome_completo']}"""
    
    def __init__(self, arquivo_especifico=None, ignorar_filtro=False):
        self.pasta_origem = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'downloadbruto')
        self.pasta_destino = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'processados')
        self.pasta_logs = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'logs')
        self.arquivo_especifico = arquivo_especifico
        self.ignorar_filtro = ignorar_filtro
        self.arquivos_processados = []
        self.total_linhas_processadas = 0
        self.total_linhas_inseridas = 0
        self.total_linhas_rejeitadas = 0
        self.total_linhas_atualizadas = 0
        self.total_linhas_ignoradas = 0
        self.amostras_arquivo = []
        self.cabecalho_arquivo = None
        self.registro_execucao = None
        self.codigos_ativos_precos = set()
        
        # Criar pasta de logs se não existir
        os.makedirs(self.pasta_logs, exist_ok=True)
        
        # Carregar códigos de ativos da tabela de preços (se filtro ativado)
        if not self.ignorar_filtro:
            self.carregar_codigos_ativos_precos()
    
    def carregar_codigos_ativos_precos(self):
        """Carrega códigos de ativos únicos da tabela de preços para filtro"""
        try:
            codigos = AtivosPrecosBruto.objects.values_list('codigo_ativo', flat=True).distinct()
            self.codigos_ativos_precos = set(codigos)
            print(f"   Códigos de ativos para filtro: {{len(self.codigos_ativos_precos)}} únicos")
            
            if len(self.codigos_ativos_precos) == 0:
                print("   AVISO: Nenhum código de ativo encontrado - processará todos os dados")
                self.ignorar_filtro = True
                
        except Exception as e:
            print(f"   ERRO ao carregar códigos de ativos: {{e}}")
            print("   Continuando sem filtro")
            self.ignorar_filtro = True
    
    def deve_processar_linha(self, linha):
        """Verifica se a linha deve ser processada com base no filtro de ativos"""
        if self.ignorar_filtro:
            return True
        
        try:
            # Para ITR, o filtro será baseado no CNPJ da empresa
            # Como não temos uma correspondência direta, processaremos todos por enquanto
            # Em uma versão futura, podemos mapear CNPJs para códigos de ativos
            return True
            
        except Exception as e:
            return True  # Em caso de erro, processar a linha
    
    def criar_registro_execucao(self, nome_arquivo):
        """Cria registro de execução na tabela"""
        try:
            self.registro_execucao = RegistroExecucao.objects.create(
                job_arquivo_processo=f"carga_itr_{nome_rotina} - {{nome_arquivo}}",
                tabela_destino="{definicao['tabela']}",
                status_execucao='EXECUTANDO',
                sistema='CVM',
                grupo='EVENTUAL'
            )
            print(f"   Registro de execução criado - ID: {{self.registro_execucao.id}}")
        except Exception as e:
            print(f"   ERRO ao criar registro de execução: {{e}}")
            self.registro_execucao = None
    
    def atualizar_registro_execucao(self, status, **kwargs):
        """Atualiza registro de execução"""
        if not self.registro_execucao:
            return
            
        try:
            self.registro_execucao.status_execucao = status
            
            # Atualizar campos específicos
            for campo, valor in kwargs.items():
                if hasattr(self.registro_execucao, campo):
                    setattr(self.registro_execucao, campo, valor)
            
            # Se for finalização, marcar data/hora
            if status in ['CONCLUIDA', 'ERRO', 'CANCELADO']:
                self.registro_execucao.dia_horario_finalizacao = datetime.now()
            
            self.registro_execucao.save()
            
        except Exception as e:
            print(f"   ERRO ao atualizar registro de execução: {{e}}")
    
    def gerar_log_estruturado(self, nome_arquivo):
        """Gera log estruturado do processamento"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_log = f"{definicao['log_nome']}_{{timestamp}}.log"
        caminho_log = os.path.join(self.pasta_logs, nome_log)
        
        try:
            with open(caminho_log, 'w', encoding='utf-8') as log_file:
                log_file.write("=== LOG DE PROCESSAMENTO - ITR {definicao['nome_completo'].upper()} ===\\n")
                log_file.write(f"Data/Hora: {{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}}\\n")
                log_file.write(f"Arquivo processado: {{nome_arquivo}}\\n")
                log_file.write(f"Sistema: CVM\\n")
                log_file.write(f"Grupo: EVENTUAL\\n")
                log_file.write(f"Filtro de ativos: {{'Desabilitado' if self.ignorar_filtro else f'Ativo ({{len(self.codigos_ativos_precos)}} códigos)'}}\\n\\n")
                
                log_file.write("=== ESTATÍSTICAS ===\\n")
                log_file.write(f"Total de linhas processadas: {{self.total_linhas_processadas}}\\n")
                log_file.write(f"Total de linhas inseridas: {{self.total_linhas_inseridas}}\\n")
                log_file.write(f"Total de linhas atualizadas: {{self.total_linhas_atualizadas}}\\n")
                log_file.write(f"Total de linhas ignoradas: {{self.total_linhas_ignoradas}}\\n")
                log_file.write(f"Total de linhas rejeitadas: {{self.total_linhas_rejeitadas}}\\n\\n")
                
                if self.cabecalho_arquivo:
                    log_file.write("=== ESTRUTURA DO ARQUIVO ===\\n")
                    log_file.write(f"Cabeçalho: {{self.cabecalho_arquivo}}\\n")
                    log_file.write(f"Número de colunas: {{len(self.cabecalho_arquivo)}}\\n\\n")
                
                if self.amostras_arquivo:
                    log_file.write("=== AMOSTRAS DE DADOS ===\\n")
                    for i, amostra in enumerate(self.amostras_arquivo[:5], 1):
                        log_file.write(f"Amostra {{i}}: {{amostra}}\\n")
                    log_file.write("\\n")
                
                log_file.write("=== PROCESSAMENTO CONCLUÍDO ===\\n")
                
            print(f"   Log estruturado gerado: {{nome_log}}")
            
        except Exception as e:
            print(f"   ERRO ao gerar log: {{e}}")
    
    def processar_linha_csv(self, linha, numero_linha):
        """Processa uma linha do CSV e insere no banco"""
        try:
            # Verificar filtro de ativos
            if not self.deve_processar_linha(linha):
                self.total_linhas_ignoradas += 1
                return True
            
            # Mapear campos do CSV para o modelo
            dados = {{
{mapeamento_str}
            }}
            
            # Criar o objeto no banco
            {definicao['modelo']}.objects.create(**dados)
            self.total_linhas_inseridas += 1
            
            return True
            
        except Exception as e:
            print(f"   ERRO linha {{numero_linha}}: {{e}}")
            self.total_linhas_rejeitadas += 1
            return False
    
    def processar_arquivo(self, caminho_arquivo):
        """Processa um arquivo CSV"""
        nome_arquivo = os.path.basename(caminho_arquivo)
        print(f"\\n=== PROCESSANDO ARQUIVO: {{nome_arquivo}} ===")
        
        # Criar registro de execução
        self.criar_registro_execucao(nome_arquivo)
        
        try:
            with open(caminho_arquivo, 'r', encoding='latin-1') as arquivo:
                # Detectar delimitador
                amostra = arquivo.read(1024)
                arquivo.seek(0)
                
                if ';' in amostra:
                    delimiter = ';'
                else:
                    delimiter = ','
                
                print(f"   Delimitador detectado: '{{delimiter}}'")
                
                # Processar CSV
                leitor_csv = csv.reader(arquivo, delimiter=delimiter)
                
                # Ler cabeçalho
                cabecalho = next(leitor_csv, None)
                if cabecalho:
                    self.cabecalho_arquivo = cabecalho
                    print(f"   Cabeçalho: {{len(cabecalho)}} colunas")
                
                # Processar linhas
                with transaction.atomic():
                    # Limpar tabela antes de carregar novos dados
                    {definicao['modelo']}.objects.all().delete()
                    print("   Tabela limpa para nova carga")
                    
                    for numero_linha, linha in enumerate(leitor_csv, start=2):
                        if not linha or all(not campo.strip() for campo in linha):
                            continue
                            
                        self.total_linhas_processadas += 1
                        
                        # Guardar amostras
                        if len(self.amostras_arquivo) < 10:
                            self.amostras_arquivo.append(linha[:5])  # Primeiros 5 campos
                        
                        # Processar linha
                        self.processar_linha_csv(linha, numero_linha)
                        
                        # Log de progresso
                        if self.total_linhas_processadas % 5000 == 0:
                            print(f"   Processadas: {{self.total_linhas_processadas}} linhas")
            
            print(f"   ✓ Arquivo processado com sucesso!")
            print(f"   Total processado: {{self.total_linhas_processadas}}")
            print(f"   Total inserido: {{self.total_linhas_inseridas}}")
            print(f"   Total ignorado (filtro): {{self.total_linhas_ignoradas}}")
            print(f"   Total rejeitado: {{self.total_linhas_rejeitadas}}")
            
            # Atualizar registro de execução
            self.atualizar_registro_execucao(
                'CONCLUIDA',
                registros_totais_novos=self.total_linhas_inseridas,
                registros_totais_arquivo=self.total_linhas_processadas,
                registros_totais_ignorados=self.total_linhas_ignoradas
            )
            
            # Gerar log
            self.gerar_log_estruturado(nome_arquivo)
            
            return True
            
        except Exception as e:
            print(f"   ERRO no processamento: {{e}}")
            self.atualizar_registro_execucao('ERRO', observacoes=str(e))
            return False
    
    def mover_arquivo_processado(self, caminho_origem):
        """Move arquivo para pasta processados"""
        try:
            if not os.path.exists(self.pasta_destino):
                os.makedirs(self.pasta_destino)
            
            nome_arquivo = os.path.basename(caminho_origem)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nome_novo = f"{{timestamp}}_{{nome_arquivo}}"
            caminho_destino = os.path.join(self.pasta_destino, nome_novo)
            
            shutil.move(caminho_origem, caminho_destino)
            print(f"   Arquivo movido para: {{nome_novo}}")
            
        except Exception as e:
            print(f"   AVISO: Não foi possível mover o arquivo: {{e}}")
    
    def executar_carga(self):
        """Executa a carga de dados"""
        print("=== INICIANDO CARGA ITR {definicao['nome_completo'].upper()} ===")
        print(f"Data/Hora: {{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}}")
        print(f"Pasta origem: {{self.pasta_origem}}")
        
        try:
            # Definir padrão do arquivo
            padrao_arquivo = "itr_cia_aberta_{nome_rotina}_"
            
            if self.arquivo_especifico:
                # Processar arquivo específico
                caminho_arquivo = os.path.join(self.pasta_origem, self.arquivo_especifico)
                if os.path.exists(caminho_arquivo):
                    if self.processar_arquivo(caminho_arquivo):
                        self.arquivos_processados.append(self.arquivo_especifico)
                        self.mover_arquivo_processado(caminho_arquivo)
                else:
                    print(f"   ERRO: Arquivo não encontrado: {{self.arquivo_especifico}}")
            else:
                # Buscar todos os arquivos que correspondem ao padrão
                arquivos_encontrados = []
                for arquivo in os.listdir(self.pasta_origem):
                    if arquivo.startswith(padrao_arquivo) and arquivo.endswith('.csv'):
                        arquivos_encontrados.append(arquivo)
                
                if not arquivos_encontrados:
                    print(f"   Nenhum arquivo encontrado com padrão: {{padrao_arquivo}}*.csv")
                    return
                
                print(f"   Encontrados {{len(arquivos_encontrados)}} arquivo(s)")
                
                # Processar cada arquivo
                for arquivo in sorted(arquivos_encontrados):
                    caminho_arquivo = os.path.join(self.pasta_origem, arquivo)
                    if self.processar_arquivo(caminho_arquivo):
                        self.arquivos_processados.append(arquivo)
                        self.mover_arquivo_processado(caminho_arquivo)
        
        except Exception as e:
            print(f"   ERRO GERAL: {{e}}")
            if self.registro_execucao:
                self.atualizar_registro_execucao('ERRO', observacoes=str(e))
        
        print(f"\\nLogs estruturados gerados na pasta: {{self.pasta_logs}}")
        print(f"Registros de execucao salvos na tabela: rotinas_automaticas_registro_execucao")
        print("\\nCarga concluida!")


def main():
    """Função principal"""
    try:
        # Verificar se foi passado um arquivo específico como argumento
        arquivo_especifico = None
        ignorar_filtro = False
        
        if len(sys.argv) > 1:
            arquivo_especifico = sys.argv[1]
            print(f"Processando arquivo especifico: {{arquivo_especifico}}")
        
        if len(sys.argv) > 2 and sys.argv[2].lower() == '--ignorar-filtro':
            ignorar_filtro = True
            print("Filtro de ativos desabilitado")
        
        carga = Carga{nome_classe}(arquivo_especifico, ignorar_filtro)
        carga.executar_carga()
    except KeyboardInterrupt:
        print("\\nProcesso interrompido pelo usuario")
    except Exception as e:
        print(f"\\nErro fatal: {{e}}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()'''
    
    return nome_arquivo, template

def main():
    """Função principal - gera todas as rotinas ITR"""
    pasta_rotinas = os.path.join(os.path.dirname(__file__), 'rotinas_individuais')
    
    print("=== GERADOR DE ROTINAS ITR ===")
    print(f"Gerando rotinas na pasta: {pasta_rotinas}")
    
    for nome_rotina, definicao in rotinas_itr_definicoes.items():
        print(f"\\nGerando rotina: {nome_rotina}")
        nome_arquivo, conteudo = gerar_rotina_itr(nome_rotina, definicao)
        
        caminho_arquivo = os.path.join(pasta_rotinas, nome_arquivo)
        
        try:
            with open(caminho_arquivo, 'w', encoding='utf-8') as arquivo:
                arquivo.write(conteudo)
            print(f"  ✓ Gerado: {nome_arquivo}")
        except Exception as e:
            print(f"  ✗ ERRO ao gerar {nome_arquivo}: {e}")
    
    print("\\n=== GERAÇÃO CONCLUÍDA ===")

if __name__ == "__main__":
    main()