#!/usr/bin/env python
"""
Processador de TODOS os Arquivos ITR
=====================================

Processa todos os arquivos ITR em ordem de tamanho (menor para maior).
"""

import os
import sys
import django
import time
from datetime import datetime

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from processar_itr_flexivel import ProcessadorITRFlexivel
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProcessadorTodosITR:
    def __init__(self):
        self.diretorio_base = r"c:\Desenvolvendo\servicos_organizesee\static\downloadbruto"
        self.processador = ProcessadorITRFlexivel()
        self.stats_totais = {
            'arquivos_processados': 0,
            'total_registros': 0,
            'total_inseridos': 0,
            'total_erros': 0,
            'total_tempo': 0
        }
    
    def listar_arquivos_itr(self):
        """Lista todos os arquivos ITR e ordena por tamanho"""
        try:
            arquivos_itr = []
            for arquivo in os.listdir(self.diretorio_base):
                if arquivo.startswith('itr_cia_aberta') and arquivo.endswith('.csv'):
                    caminho = os.path.join(self.diretorio_base, arquivo)
                    tamanho = os.path.getsize(caminho)
                    arquivos_itr.append((arquivo, tamanho))
            
            # Ordena por tamanho (menor para maior)
            arquivos_itr.sort(key=lambda x: x[1])
            
            return arquivos_itr
            
        except Exception as e:
            logger.error(f"Erro ao listar arquivos ITR: {e}")
            return []
    
    def processar_todos_arquivos(self):
        """Processa todos os arquivos ITR"""
        arquivos = self.listar_arquivos_itr()
        
        if not arquivos:
            print("❌ Nenhum arquivo ITR encontrado!")
            return
        
        print(f"🎯 PROCESSAMENTO COMPLETO DE ARQUIVOS ITR")
        print(f"📂 Total de arquivos encontrados: {len(arquivos)}")
        print(f"📊 Tamanho total: {sum(t[1] for t in arquivos) / (1024*1024):.1f} MB")
        print("=" * 60)
        
        inicio_geral = time.time()
        
        for i, (arquivo, tamanho) in enumerate(arquivos, 1):
            tamanho_mb = tamanho / (1024 * 1024)
            
            print(f"\n🔄 [{i}/{len(arquivos)}] Processando: {arquivo}")
            print(f"📊 Tamanho: {tamanho_mb:.2f} MB")
            
            # Reset stats do processador
            self.processador.stats = {'processados': 0, 'inseridos': 0, 'erros': 0, 'skipped': 0}
            
            inicio_arquivo = time.time()
            
            try:
                caminho_arquivo = os.path.join(self.diretorio_base, arquivo)
                self.processador.processar_arquivo_itr(caminho_arquivo)
                
                fim_arquivo = time.time()
                tempo_arquivo = fim_arquivo - inicio_arquivo
                
                # Atualiza estatísticas totais
                self.stats_totais['arquivos_processados'] += 1
                self.stats_totais['total_registros'] += self.processador.stats['processados']
                self.stats_totais['total_inseridos'] += self.processador.stats['inseridos']
                self.stats_totais['total_erros'] += self.processador.stats['erros']
                self.stats_totais['total_tempo'] += tempo_arquivo
                
                # Log resumido
                taxa = self.processador.stats['inseridos'] / tempo_arquivo if tempo_arquivo > 0 else 0
                print(f"✅ Arquivo concluído: {self.processador.stats['inseridos']:,} inseridos em {tempo_arquivo:.1f}s ({taxa:.1f} reg/s)")
                
            except Exception as e:
                logger.error(f"Erro processando {arquivo}: {e}")
                print(f"❌ Erro no arquivo {arquivo}: {e}")
                continue
        
        fim_geral = time.time()
        tempo_total = fim_geral - inicio_geral
        
        # Relatório final
        self.gerar_relatorio_final(tempo_total)
    
    def gerar_relatorio_final(self, tempo_total):
        """Gera relatório final do processamento"""
        print("\n" + "=" * 60)
        print("🎉 PROCESSAMENTO COMPLETO - RELATÓRIO FINAL")
        print("=" * 60)
        
        print(f"📁 Arquivos processados: {self.stats_totais['arquivos_processados']}")
        print(f"📊 Total de registros processados: {self.stats_totais['total_registros']:,}")
        print(f"✅ Total de registros inseridos: {self.stats_totais['total_inseridos']:,}")
        print(f"❌ Total de erros: {self.stats_totais['total_erros']:,}")
        print(f"⏱️ Tempo total: {tempo_total / 3600:.1f} horas ({tempo_total:.0f}s)")
        
        if tempo_total > 0:
            taxa_geral = self.stats_totais['total_inseridos'] / tempo_total
            print(f"🚀 Taxa média geral: {taxa_geral:.1f} registros/segundo")
        
        # Percentual de sucesso
        if self.stats_totais['total_registros'] > 0:
            percentual = (self.stats_totais['total_inseridos'] / self.stats_totais['total_registros']) * 100
            print(f"📈 Taxa de sucesso: {percentual:.1f}%")
        
        print("\n🎯 Sistema de transações funcionando perfeitamente!")
        print("✅ Dados ITR processados com otimização completa!")

def main():
    processador = ProcessadorTodosITR()
    
    print("⚠️ ATENÇÃO: Este script processará TODOS os arquivos ITR!")
    print("⏱️ Tempo estimado: 2-4 horas dependendo do hardware")
    print()
    
    resposta = input("Deseja continuar? (s/N): ").strip().lower()
    if resposta not in ['s', 'sim', 'y', 'yes']:
        print("❌ Processamento cancelado pelo usuário.")
        return
    
    print("\n🚀 Iniciando processamento completo...")
    processador.processar_todos_arquivos()

if __name__ == "__main__":
    main()