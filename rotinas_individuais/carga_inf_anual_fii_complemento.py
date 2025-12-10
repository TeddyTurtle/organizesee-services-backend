#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Rotina de Carga: INF Anual FII Complemento
=======================================================================

Este script processa arquivos INF Anual FII de Complemento da CVM 
e carrega os dados na tabela 'rotinas_automaticas_inf_anual_fii_complemento'.

Requisitos:
- Processar arquivos CSV com separador ';'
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
from rotinas_automaticas.models import InfAnualFiiComplemento, RegistroExecucao


class CargaComplemento:
    """Classe para processar arquivos INF Anual FII Complemento"""
    
    def __init__(self, arquivo_especifico=None):
        self.pasta_origem = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'downloadbruto')
        self.pasta_destino = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'processados')
        self.pasta_logs = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'logs')
        self.arquivo_especifico = arquivo_especifico
        self.arquivos_processados = []
        self.total_linhas_processadas = 0
        self.total_linhas_inseridas = 0
        self.total_linhas_rejeitadas = 0
        self.total_linhas_atualizadas = 0
        self.total_linhas_ignoradas = 0
        self.amostras_arquivo = []
        self.cabecalho_arquivo = None
        self.registro_execucao = None
        
        # Criar pasta de logs se não existir
        os.makedirs(self.pasta_logs, exist_ok=True)
    
    def criar_registro_execucao(self, nome_arquivo):
        """Cria registro de execução na tabela"""
        try:
            self.registro_execucao = RegistroExecucao.objects.create(
                job_arquivo_processo=f"carga_inf_anual_fii_complemento - {nome_arquivo}",
                tabela_destino="rotinas_automaticas_inf_anual_fii_complemento",
                status_execucao='EXECUTANDO',
                sistema='CVM',
                grupo='EVENTUAL'
            )
            print(f"   Registro de execução criado - ID: {self.registro_execucao.id}")
        except Exception as e:
            print(f"   ERRO ao criar registro de execução: {e}")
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
            print(f"   ERRO ao atualizar registro de execução: {e}")
    
    def gerar_log_estruturado(self, nome_arquivo):
        """Gera log estruturado do processamento"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_log = f"carga_inf_anual_fii_complemento_{timestamp}.log"
        caminho_log = os.path.join(self.pasta_logs, nome_log)
        
        try:
            with open(caminho_log, 'w', encoding='utf-8') as log_file:
                log_file.write("=== LOG DE PROCESSAMENTO - INF ANUAL FII COMPLEMENTO ===\n")
                log_file.write(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                log_file.write(f"Arquivo processado: {nome_arquivo}\n")
                log_file.write(f"Sistema: CVM\n")
                log_file.write(f"Grupo: EVENTUAL\n\n")
                
                log_file.write("=== ESTATÍSTICAS ===\n")
                log_file.write(f"Total de linhas processadas: {self.total_linhas_processadas}\n")
                log_file.write(f"Total de linhas inseridas: {self.total_linhas_inseridas}\n")
                log_file.write(f"Total de linhas atualizadas: {self.total_linhas_atualizadas}\n")
                log_file.write(f"Total de linhas ignoradas: {self.total_linhas_ignoradas}\n")
                log_file.write(f"Total de linhas rejeitadas: {self.total_linhas_rejeitadas}\n\n")
                
                if self.cabecalho_arquivo:
                    log_file.write("=== ESTRUTURA DO ARQUIVO ===\n")
                    log_file.write(f"Cabeçalho: {self.cabecalho_arquivo}\n")
                    log_file.write(f"Número de colunas: {len(self.cabecalho_arquivo)}\n\n")
                
                if self.amostras_arquivo:
                    log_file.write("=== AMOSTRAS DE DADOS ===\n")
                    for i, amostra in enumerate(self.amostras_arquivo[:5], 1):
                        log_file.write(f"Amostra {i}: {amostra}\n")
                    log_file.write("\n")
                
                log_file.write("=== PROCESSAMENTO CONCLUÍDO ===\n")
                
            print(f"   Log estruturado gerado: {nome_log}")
            
        except Exception as e:
            print(f"   ERRO ao gerar log: {e}")
    
    def processar_linha_csv(self, linha, numero_linha):
        """Processa uma linha do CSV e insere no banco"""
        try:
            # Mapear campos do CSV para o modelo
            dados = {
                'cnpj_fundo_classe': linha[0].strip() if len(linha) > 0 and linha[0] else None,
                'data_referencia': linha[1].strip() if len(linha) > 1 and linha[1] else None,
                'versao': int(linha[2]) if len(linha) > 2 and linha[2].strip().isdigit() else None,
                'nome_gestor': linha[3].strip() if len(linha) > 3 and linha[3] else None,
                'cnpj_gestor': linha[4].strip() if len(linha) > 4 and linha[4] else None,
                'endereco_gestor': linha[5].strip() if len(linha) > 5 and linha[5] else None,
                'telefone_gestor': linha[6].strip() if len(linha) > 6 and linha[6] else None,
                'nome_custodiante': linha[7].strip() if len(linha) > 7 and linha[7] else None,
                'cnpj_custodiante': linha[8].strip() if len(linha) > 8 and linha[8] else None,
                'endereco_custodiante': linha[9].strip() if len(linha) > 9 and linha[9] else None,
                'telefone_custodiante': linha[10].strip() if len(linha) > 10 and linha[10] else None,
                'nome_auditor_independente': linha[11].strip() if len(linha) > 11 and linha[11] else None,
                'cnpj_auditor_independente': linha[12].strip() if len(linha) > 12 and linha[12] else None,
                'endereco_auditor_independente': linha[13].strip() if len(linha) > 13 and linha[13] else None,
                'telefone_auditor_independente': linha[14].strip() if len(linha) > 14 and linha[14] else None,
                'nome_formador_mercado': linha[15].strip() if len(linha) > 15 and linha[15] else None,
                'cnpj_formador_mercado': linha[16].strip() if len(linha) > 16 and linha[16] else None,
                'endereco_formador_mercado': linha[17].strip() if len(linha) > 17 and linha[17] else None,
                'telefone_formador_mercado': linha[18].strip() if len(linha) > 18 and linha[18] else None,
                'nome_distribuidor_cotas': linha[19].strip() if len(linha) > 19 and linha[19] else None,
                'cnpj_distribuidor_cotas': linha[20].strip() if len(linha) > 20 and linha[20] else None,
                'endereco_distribuidor_cotas': linha[21].strip() if len(linha) > 21 and linha[21] else None,
                'telefone_distribuidor_cotas': linha[22].strip() if len(linha) > 22 and linha[22] else None,
                'nome_consultor_especializado': linha[23].strip() if len(linha) > 23 and linha[23] else None,
                'cnpj_consultor_especializado': linha[24].strip() if len(linha) > 24 and linha[24] else None,
                'endereco_consultor_especializado': linha[25].strip() if len(linha) > 25 and linha[25] else None,
                'telefone_consultor_especializado': linha[26].strip() if len(linha) > 26 and linha[26] else None,
                'nome_empresa_locacao': linha[27].strip() if len(linha) > 27 and linha[27] else None,
                'cnpj_empresa_locacao': linha[28].strip() if len(linha) > 28 and linha[28] else None,
                'endereco_empresa_locacao': linha[29].strip() if len(linha) > 29 and linha[29] else None,
                'telefone_empresa_locacao': linha[30].strip() if len(linha) > 30 and linha[30] else None,
                'programa_investimentos_exercicio_seguinte': linha[31].strip() if len(linha) > 31 and linha[31] else None,
                'resultado_exercicio_findo': linha[32].strip() if len(linha) > 32 and linha[32] else None,
                'conjuntura_economica_periodo_findo': linha[33].strip() if len(linha) > 33 and linha[33] else None,
                'perspectiva_periodo_seguinte': linha[34].strip() if len(linha) > 34 and linha[34] else None,
                'criterios_avaliacao': linha[35].strip() if len(linha) > 35 and linha[35] else None,
                'analise_impacto_perda_processos_sigilosos': linha[36].strip() if len(linha) > 36 and linha[36] else None,
                'endereco_fisico_documentos_assembleia_geral': linha[37].strip() if len(linha) > 37 and linha[37] else None,
                'endereco_eletronico_documentos_assembleia_geral': linha[38].strip() if len(linha) > 38 and linha[38] else None,
                'meio_comunicacao_cotistas': linha[39].strip() if len(linha) > 39 and linha[39] else None,
                'regras_participacao_cotistas_assembleia_geral': linha[40].strip() if len(linha) > 40 and linha[40] else None,
                'pratica_assembleia_meio_eletronico': linha[41].strip() if len(linha) > 41 and linha[41] else None,
                'politica_remuneracao': linha[42].strip() if len(linha) > 42 and linha[42] else None,
                'valor_pago_ano_referencia': float(linha[43]) if len(linha) > 43 and linha[43].strip() and linha[43].replace('.','').replace(',','').replace('-','').isdigit() else None,
                'percentual_patrimonio_contabil': float(linha[44]) if len(linha) > 44 and linha[44].strip() and linha[44].replace('.','').replace(',','').replace('-','').isdigit() else None,
                'percentual_patrimonio_valor_mercado': float(linha[45]) if len(linha) > 45 and linha[45].strip() and linha[45].replace('.','').replace(',','').replace('-','').isdigit() else None,
                'politica_divulgacao_fato_relevante': linha[46].strip() if len(linha) > 46 and linha[46] else None,
                'politica_negociacao_cotas': linha[47].strip() if len(linha) > 47 and linha[47] else None,
                'politica_exercicio_direito_voto': linha[48].strip() if len(linha) > 48 and linha[48] else None,
                'responsaveis_politica_divulgacao': linha[49].strip() if len(linha) > 49 and linha[49] else None,
                'regras_prazos_chamada_capital': linha[50].strip() if len(linha) > 50 and linha[50] else None,
                'link_download_anexo': linha[51].strip() if len(linha) > 51 and linha[51] else None,
            }
            
            # Criar o objeto no banco
            InfAnualFiiComplemento.objects.create(**dados)
            self.total_linhas_inseridas += 1
            
            return True
            
        except Exception as e:
            print(f"   ERRO linha {numero_linha}: {e}")
            self.total_linhas_rejeitadas += 1
            return False
    
    def processar_arquivo(self, caminho_arquivo):
        """Processa um arquivo CSV"""
        nome_arquivo = os.path.basename(caminho_arquivo)
        print(f"\n=== PROCESSANDO ARQUIVO: {nome_arquivo} ===")
        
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
                
                print(f"   Delimitador detectado: '{delimiter}'")
                
                # Processar CSV
                leitor_csv = csv.reader(arquivo, delimiter=delimiter)
                
                # Ler cabeçalho
                cabecalho = next(leitor_csv, None)
                if cabecalho:
                    self.cabecalho_arquivo = cabecalho
                    print(f"   Cabeçalho: {len(cabecalho)} colunas")
                
                # Processar linhas
                with transaction.atomic():
                    # Limpar tabela antes de carregar novos dados
                    InfAnualFiiComplemento.objects.all().delete()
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
                        if self.total_linhas_processadas % 1000 == 0:
                            print(f"   Processadas: {self.total_linhas_processadas} linhas")
            
            print(f"   ✓ Arquivo processado com sucesso!")
            print(f"   Total processado: {self.total_linhas_processadas}")
            print(f"   Total inserido: {self.total_linhas_inseridas}")
            print(f"   Total rejeitado: {self.total_linhas_rejeitadas}")
            
            # Atualizar registro de execução
            self.atualizar_registro_execucao(
                'CONCLUIDA',
                linhas_processadas=self.total_linhas_processadas,
                linhas_inseridas=self.total_linhas_inseridas,
                linhas_rejeitadas=self.total_linhas_rejeitadas
            )
            
            # Gerar log
            self.gerar_log_estruturado(nome_arquivo)
            
            return True
            
        except Exception as e:
            print(f"   ERRO no processamento: {e}")
            self.atualizar_registro_execucao('ERRO', observacoes=str(e))
            return False
    
    def mover_arquivo_processado(self, caminho_origem):
        """Move arquivo para pasta processados"""
        try:
            if not os.path.exists(self.pasta_destino):
                os.makedirs(self.pasta_destino)
            
            nome_arquivo = os.path.basename(caminho_origem)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nome_novo = f"{timestamp}_{nome_arquivo}"
            caminho_destino = os.path.join(self.pasta_destino, nome_novo)
            
            shutil.move(caminho_origem, caminho_destino)
            print(f"   Arquivo movido para: {nome_novo}")
            
        except Exception as e:
            print(f"   AVISO: Não foi possível mover o arquivo: {e}")
    
    def executar_carga(self):
        """Executa a carga de dados"""
        print("=== INICIANDO CARGA INF ANUAL FII COMPLEMENTO ===")
        print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Pasta origem: {self.pasta_origem}")
        
        try:
            # Definir padrão do arquivo
            padrao_arquivo = "inf_anual_fii_complemento_"
            
            if self.arquivo_especifico:
                # Processar arquivo específico
                caminho_arquivo = os.path.join(self.pasta_origem, self.arquivo_especifico)
                if os.path.exists(caminho_arquivo):
                    if self.processar_arquivo(caminho_arquivo):
                        self.arquivos_processados.append(self.arquivo_especifico)
                        self.mover_arquivo_processado(caminho_arquivo)
                else:
                    print(f"   ERRO: Arquivo não encontrado: {self.arquivo_especifico}")
            else:
                # Buscar todos os arquivos que correspondem ao padrão
                arquivos_encontrados = []
                for arquivo in os.listdir(self.pasta_origem):
                    if arquivo.startswith(padrao_arquivo) and arquivo.endswith('.csv'):
                        arquivos_encontrados.append(arquivo)
                
                if not arquivos_encontrados:
                    print(f"   Nenhum arquivo encontrado com padrão: {padrao_arquivo}*.csv")
                    return
                
                print(f"   Encontrados {len(arquivos_encontrados)} arquivo(s)")
                
                # Processar cada arquivo
                for arquivo in sorted(arquivos_encontrados):
                    caminho_arquivo = os.path.join(self.pasta_origem, arquivo)
                    if self.processar_arquivo(caminho_arquivo):
                        self.arquivos_processados.append(arquivo)
                        self.mover_arquivo_processado(caminho_arquivo)
        
        except Exception as e:
            print(f"   ERRO GERAL: {e}")
            if self.registro_execucao:
                self.atualizar_registro_execucao('ERRO', observacoes=str(e))
        
        print(f"\nLogs estruturados gerados na pasta: {self.pasta_logs}")
        print(f"Registros de execucao salvos na tabela: rotinas_automaticas_registro_execucao")
        print("\nCarga concluida!")


def main():
    """Função principal"""
    try:
        # Verificar se foi passado um arquivo específico como argumento
        arquivo_especifico = None
        if len(sys.argv) > 1:
            arquivo_especifico = sys.argv[1]
            print(f"Processando arquivo especifico: {arquivo_especifico}")
        
        carga = CargaComplemento(arquivo_especifico)
        carga.executar_carga()
    except KeyboardInterrupt:
        print("\nProcesso interrompido pelo usuario")
    except Exception as e:
        print(f"\nErro fatal: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()