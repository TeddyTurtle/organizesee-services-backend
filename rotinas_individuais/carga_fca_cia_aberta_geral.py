#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Rotina de Carga: FCA Cia Aberta Geral
=======================================================

Este script processa arquivos FCA de Geral de Companhias Abertas da CVM 
e carrega os dados na tabela 'rotinas_automaticas_fca_cia_aberta_geral'.

Requisitos:
- Processar arquivos CSV com separador ';'
- Mover arquivos processados para pasta 'processados'
- Manter logs detalhados de processamento
- Registrar execução na tabela de controle

Autor: Sistema Automatizado
Data: 27/09/2025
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
from rotinas_automaticas.models import FcaCiaAbertaGeral, RegistroExecucao


class CargaGeral:
    """Classe para processar arquivos FCA Cia Aberta Geral"""
    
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
                job_arquivo_processo=f"carga_fca_cia_aberta_geral - {nome_arquivo}",
                tabela_destino="rotinas_automaticas_fca_cia_aberta_geral",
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
        nome_log = f"carga_fca_geral_{timestamp}.log"
        caminho_log = os.path.join(self.pasta_logs, nome_log)
        
        try:
            with open(caminho_log, 'w', encoding='utf-8') as log_file:
                log_file.write("=== LOG DE PROCESSAMENTO - FCA CIA ABERTA GERAL ===\n")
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
                'cnpj_companhia': linha[0].strip() if len(linha) > 0 and linha[0] else None,
                'data_referencia': linha[1].strip() if len(linha) > 1 and linha[1] else None,
                'versao': int(linha[2]) if len(linha) > 2 and linha[2].strip().isdigit() else None,
                'id_documento': int(linha[3]) if len(linha) > 3 and linha[3].strip().isdigit() else None,
                'nome_empresarial': linha[4].strip() if len(linha) > 4 and linha[4] else None,
                'data_nome_empresarial': linha[5].strip() if len(linha) > 5 and linha[5] else None,
                'nome_empresarial_anterior': linha[6].strip() if len(linha) > 6 and linha[6] else None,
                'data_constituicao': linha[7].strip() if len(linha) > 7 and linha[7] else None,
                'codigo_cvm': int(linha[8]) if len(linha) > 8 and linha[8].strip().isdigit() else None,
                'data_registro_cvm': linha[9].strip() if len(linha) > 9 and linha[9] else None,
                'categoria_registro_cvm': linha[10].strip() if len(linha) > 10 and linha[10] else None,
                'data_categoria_registro_cvm': linha[11].strip() if len(linha) > 11 and linha[11] else None,
                'situacao_registro_cvm': linha[12].strip() if len(linha) > 12 and linha[12] else None,
                'data_situacao_registro_cvm': linha[13].strip() if len(linha) > 13 and linha[13] else None,
                'pais_origem': linha[14].strip() if len(linha) > 14 and linha[14] else None,
                'pais_custodia_valores_mobiliarios': linha[15].strip() if len(linha) > 15 and linha[15] else None,
                'setor_atividade': linha[16].strip() if len(linha) > 16 and linha[16] else None,
                'descricao_atividade': linha[17].strip() if len(linha) > 17 and linha[17] else None,
                'situacao_emissor': linha[18].strip() if len(linha) > 18 and linha[18] else None,
                'data_situacao_emissor': linha[19].strip() if len(linha) > 19 and linha[19] else None,
                'especie_controle_acionario': linha[20].strip() if len(linha) > 20 and linha[20] else None,
                'data_especie_controle_acionario': linha[21].strip() if len(linha) > 21 and linha[21] else None,
                'dia_encerramento_exercicio_social': int(linha[22]) if len(linha) > 22 and linha[22].strip().isdigit() else None,
                'mes_encerramento_exercicio_social': int(linha[23]) if len(linha) > 23 and linha[23].strip().isdigit() else None,
                'data_alteracao_exercicio_social': linha[24].strip() if len(linha) > 24 and linha[24] else None,
                'pagina_web': linha[25].strip() if len(linha) > 25 and linha[25] else None,
            }
            
            # Criar o objeto no banco
            FcaCiaAbertaGeral.objects.create(**dados)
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
                    FcaCiaAbertaGeral.objects.all().delete()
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
        print("=== INICIANDO CARGA FCA CIA ABERTA GERAL ===")
        print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Pasta origem: {self.pasta_origem}")
        
        try:
            # Definir padrão do arquivo
            padrao_arquivo = "fca_cia_aberta_geral_"
            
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
        
        carga = CargaGeral(arquivo_especifico)
        carga.executar_carga()
    except KeyboardInterrupt:
        print("\nProcesso interrompido pelo usuario")
    except Exception as e:
        print(f"\nErro fatal: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()