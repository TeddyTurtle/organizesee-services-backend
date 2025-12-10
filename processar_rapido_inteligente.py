#!/usr/bin/env python
"""
Processador Inteligente e Rápido
=================================

Processa arquivos de forma inteligente, detectando o tipo automaticamente
e usando o processador mais adequado.
"""

import os
import sys
import django
import csv
import time
from datetime import datetime

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from django.db import transaction
from rotinas_automaticas.models import FreCiaAbertaGenerico
from gerenciador_arquivos import GerenciadorArquivos
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProcessadorInteligente:
    def __init__(self):
        self.diretorio_base = r"c:\Desenvolvendo\servicos_organizesee\static\downloadbruto"
        self.batch_size = 2000  # Aumentar batch para mais velocidade
        self.gerenciador = GerenciadorArquivos()  # Adicionar gerenciador
        self.stats = {
            'arquivos_processados': 0,
            'arquivos_erro': 0,
            'total_registros': 0,
            'arquivos_movidos': 0,
            'logs_criados': 0
        }
    
    def detectar_delimitador(self, arquivo_path):
        """Detecta automaticamente o delimitador do CSV"""
        with open(arquivo_path, 'r', encoding='utf-8', errors='ignore') as f:
            sample = f.read(2048)
            if ';' in sample:
                return ';'
            elif ',' in sample:
                return ','
            elif '\t' in sample:
                return '\t'
            return ';'  # Default
    
    def processar_arquivo_csv_rapido(self, nome_arquivo):
        """Processa arquivo CSV de forma otimizada e rápida"""
        arquivo_path = os.path.join(self.diretorio_base, nome_arquivo)
        
        if not os.path.exists(arquivo_path):
            print(f"❌ Arquivo não encontrado: {nome_arquivo}")
            return False
        
        print(f"🔄 Processando: {nome_arquivo}")
        inicio = time.time()
        
        try:
            # Detectar delimitador
            delimiter = self.detectar_delimitador(arquivo_path)
            
            registros_inseridos = 0
            registros_batch = []
            
            # Ler arquivo
            with open(arquivo_path, 'r', encoding='utf-8', errors='ignore') as arquivo:
                reader = csv.DictReader(arquivo, delimiter=delimiter)
                
                for linha_num, linha in enumerate(reader, 1):
                    # Limpar dados vazios
                    dados = {k: v.strip() if v else None for k, v in linha.items() if k and v and v.strip()}
                    
                    if not dados:
                        continue
                    
                    # Criar registro usando campos corretos do modelo
                    registro = FreCiaAbertaGenerico(
                        tipo_arquivo=nome_arquivo.split('_')[0].upper(),
                        cnpj_companhia=dados.get('CNPJ_COMPANHIA', ''),
                        data_referencia=dados.get('DT_REFER', ''),
                        versao=dados.get('VERSAO', ''),
                        id_documento=dados.get('ID_DOC', ''),
                        nome_companhia=dados.get('NOME_COMPANHIA', dados.get('DENOM_SOCIAL', '')),
                        estrutura_original=str(linha)  # Salvar linha original como string
                    )
                    
                    # Mapear campos dinâmicos (primeiros 20 campos)
                    campo_keys = list(dados.keys())[:20]
                    for i, key in enumerate(campo_keys, 1):
                        if i <= 20:
                            setattr(registro, f'campo_{i}', dados[key])
                    
                    registros_batch.append(registro)
                    
                    # Inserir em lotes para performance
                    if len(registros_batch) >= self.batch_size:
                        inseridos = self.inserir_batch_otimizado(registros_batch)
                        registros_inseridos += inseridos
                        registros_batch = []
                        
                        # Progress
                        if linha_num % 10000 == 0:
                            print(f"   📈 Processadas {linha_num:,} linhas...")
            
            # Inserir registros restantes
            if registros_batch:
                inseridos = self.inserir_batch_otimizado(registros_batch)
                registros_inseridos += inseridos
            
            fim = time.time()
            tempo_total = fim - inicio
            
            if registros_inseridos > 0:
                velocidade = registros_inseridos / tempo_total
                print(f"✅ {nome_arquivo}: {registros_inseridos:,} registros em {tempo_total:.1f}s ({velocidade:.0f} reg/s)")
                self.stats['total_registros'] += registros_inseridos
                
                # Mover arquivo para pasta processados e criar logs
                detalhes = {
                    'registros_inseridos': registros_inseridos,
                    'tempo_processamento': tempo_total,
                    'velocidade_reg_seg': velocidade,
                    'status': 'SUCESSO',
                    'tipo_processamento': 'PROCESSAMENTO_INTELIGENTE'
                }
                
                resultado_movimento = self.gerenciador.mover_arquivo_processado(nome_arquivo, detalhes)
                if resultado_movimento['sucesso']:
                    self.stats['arquivos_movidos'] += 1
                    self.stats['logs_criados'] += 1
                    
                    # Criar marcador adicional
                    self.gerenciador.criar_marcador_processamento(nome_arquivo, "PROCESSADO")
                
                return True
            else:
                print(f"⚠️ {nome_arquivo}: Nenhum registro inserido")
                return False
                
        except Exception as e:
            print(f"❌ Erro em {nome_arquivo}: {e}")
            return False
    
    def inserir_batch_otimizado(self, registros):
        """Insere batch com otimizações"""
        try:
            # Tentar inserção em massa primeiro
            with transaction.atomic():
                FreCiaAbertaGenerico.objects.bulk_create(
                    registros, 
                    batch_size=1000,
                    ignore_conflicts=True
                )
                return len(registros)
                
        except Exception as e:
            # Fallback: inserir um por um (apenas os que funcionam)
            inseridos = 0
            for registro in registros:
                try:
                    registro.save()
                    inseridos += 1
                except:
                    pass  # Silenciosamente ignora erros
            return inseridos
    
    def processar_arquivo_especifico(self, nome_arquivo):
        """Processa um arquivo específico"""
        print(f"🎯 PROCESSAMENTO ESPECÍFICO: {nome_arquivo}")
        print("=" * 50)
        
        inicio_geral = time.time()
        sucesso = self.processar_arquivo_csv_rapido(nome_arquivo)
        fim_geral = time.time()
        
        print(f"\n📊 RESULTADO:")
        print(f"   ✅ Sucesso: {'Sim' if sucesso else 'Não'}")
        print(f"   📈 Registros: {self.stats['total_registros']:,}")
        print(f"   ⏱️ Tempo: {fim_geral - inicio_geral:.1f}s")
        
        return sucesso
    
    def processar_arquivos_por_prioridade(self):
        """Processa arquivos por ordem de prioridade (menor para maior)"""
        print("🚀 PROCESSAMENTO INTELIGENTE POR PRIORIDADE")
        print("=" * 60)
        
        # Usar o gerenciador para listar apenas arquivos não processados
        arquivos_pendentes = self.gerenciador.listar_arquivos_pendentes()
        
        if not arquivos_pendentes:
            print("✅ Todos os arquivos já foram processados!")
            return
        
        print(f"📂 {len(arquivos_pendentes)} arquivos pendentes encontrados")
        
        inicio_geral = time.time()
        
        for i, arquivo_info in enumerate(arquivos_pendentes, 1):
            nome_arquivo = arquivo_info['nome']
            tamanho_mb = arquivo_info['tamanho_mb']
            
            print(f"\n📄 [{i}/{len(arquivos_pendentes)}] {nome_arquivo} ({tamanho_mb} MB)")
            
            sucesso = self.processar_arquivo_csv_rapido(nome_arquivo)
            
            if sucesso:
                self.stats['arquivos_processados'] += 1
            else:
                self.stats['arquivos_erro'] += 1
        
        fim_geral = time.time()
        tempo_total = fim_geral - inicio_geral
        
        # Relatório final
        print("\n" + "=" * 60)
        print("🎉 PROCESSAMENTO CONCLUÍDO")
        print("=" * 60)
        print(f"📊 Arquivos processados: {self.stats['arquivos_processados']}")
        print(f"📊 Arquivos movidos: {self.stats['arquivos_movidos']}")
        print(f"❌ Arquivos com erro: {self.stats['arquivos_erro']}")
        print(f"📈 Total de registros: {self.stats['total_registros']:,}")
        print(f"📝 Logs criados: {self.stats['logs_criados']}")
        print(f"⏱️ Tempo total: {tempo_total / 60:.1f} minutos")
        
        if self.stats['total_registros'] > 0:
            velocidade = self.stats['total_registros'] / tempo_total
            print(f"🚀 Velocidade média: {velocidade:.0f} registros/segundo")
        
        # Gerar relatório final do sistema
        print(f"\n📋 RELATÓRIO FINAL DO SISTEMA:")
        relatorio = self.gerenciador.gerar_relatorio_status()
        print(f"   📁 Arquivos ainda em download: {relatorio['estatisticas']['arquivos_download']}")
        print(f"   ✅ Total processados: {relatorio['estatisticas']['arquivos_processados']}")
        print(f"   📝 Total de logs: {relatorio['estatisticas']['logs_total']}")

def main():
    processador = ProcessadorInteligente()
    
    # Verificar se foi passado um arquivo específico
    if len(sys.argv) > 1:
        nome_arquivo = sys.argv[1]
        sucesso = processador.processar_arquivo_especifico(nome_arquivo)
        sys.exit(0 if sucesso else 1)
    else:
        # Processar todos os arquivos por prioridade
        print("⚠️ Processamento de TODOS os arquivos por ordem de tamanho")
        resposta = input("Continuar? (s/N): ").strip().lower()
        if resposta not in ['s', 'sim', 'y', 'yes']:
            print("❌ Cancelado.")
            return
        
        processador.processar_arquivos_por_prioridade()

if __name__ == "__main__":
    main()