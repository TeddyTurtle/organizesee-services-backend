#!/usr/bin/env python
"""
Processador Genérico CSV
========================

Processa arquivos CSV genéricos que não têm processador específico.
"""

import os
import sys
import django
import csv
from django.db import transaction
import time

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from rotinas_automaticas.models import FreCiaAbertaGenerico
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProcessadorGenericoCSV:
    def __init__(self):
        self.diretorio_base = r"c:\Desenvolvendo\servicos_organizesee\static\downloadbruto"
        self.batch_size = 5000
    
    def detectar_delimitador(self, arquivo_path):
        """Detecta automaticamente o delimitador do CSV"""
        import csv
        
        with open(arquivo_path, 'r', encoding='utf-8', errors='ignore') as f:
            sample = f.read(1024)
            sniffer = csv.Sniffer()
            delimiter = sniffer.sniff(sample).delimiter
            return delimiter
    
    def processar_arquivo_generico(self, nome_arquivo):
        """Processa um arquivo CSV genérico"""
        arquivo_path = os.path.join(self.diretorio_base, nome_arquivo)
        
        if not os.path.exists(arquivo_path):
            print(f"❌ Arquivo não encontrado: {nome_arquivo}")
            return False
        
        print(f"🔄 Processando arquivo genérico: {nome_arquivo}")
        
        try:
            # Detectar delimitador
            delimiter = self.detectar_delimitador(arquivo_path)
            print(f"   📋 Delimitador detectado: '{delimiter}'")
            
            # Ler arquivo linha por linha
            registros_inseridos = 0
            inicio = time.time()
            
            with open(arquivo_path, 'r', encoding='utf-8', errors='ignore') as arquivo:
                reader = csv.DictReader(arquivo, delimiter=delimiter)
                
                # Obter nomes das colunas
                colunas = reader.fieldnames
                print(f"   📊 Colunas encontradas: {len(colunas)}")
                
                registros = []
                
                for linha_num, linha in enumerate(reader, 1):
                    # Limpar valores vazios
                    dados = {k: v for k, v in linha.items() if v and v.strip()}
                    
                    if not dados:  # Pular linhas vazias
                        continue
                    
                    # Criar registro
                    registro = FreCiaAbertaGenerico(
                        tipo_arquivo=nome_arquivo.split('_')[0].upper(),
                        dados_estruturados=dados,
                        estrutura_original=linha,
                        arquivo_origem=nome_arquivo,
                        numero_linha=linha_num
                    )
                    registros.append(registro)
                    
                    # Inserir em lotes
                    if len(registros) >= self.batch_size:
                        sucesso_lote = self.inserir_lote(registros, linha_num)
                        if sucesso_lote:
                            registros_inseridos += len(registros)
                        registros = []
                
                # Inserir registros restantes
                if registros:
                    sucesso_lote = self.inserir_lote(registros, linha_num)
                    if sucesso_lote:
                        registros_inseridos += len(registros)
            
            fim = time.time()
            tempo_total = fim - inicio
            
            if registros_inseridos > 0:
                velocidade = registros_inseridos / tempo_total
                print(f"✅ {nome_arquivo} processado com sucesso!")
                print(f"   📈 Registros inseridos: {registros_inseridos:,}")
                print(f"   ⏱️ Tempo total: {tempo_total:.1f}s")
                print(f"   🚀 Velocidade: {velocidade:.1f} registros/segundo")
                return True
            else:
                print(f"⚠️ Nenhum registro inserido para {nome_arquivo}")
                return False
                
        except Exception as e:
            print(f"❌ Erro ao processar {nome_arquivo}: {e}")
            return False
    
    def inserir_lote(self, registros, linha_atual):
        """Insere um lote de registros com fallback individual"""
        try:
            with transaction.atomic():
                FreCiaAbertaGenerico.objects.bulk_create(
                    registros, 
                    batch_size=1000,
                    ignore_conflicts=True
                )
                print(f"   ✅ Lote inserido até linha {linha_atual}: {len(registros)} registros")
                return True
                
        except Exception as e:
            print(f"   ❌ Erro no lote até linha {linha_atual}: {e}")
            
            # Fallback: inserir um por um
            inseridos = 0
            for registro in registros:
                try:
                    registro.save()
                    inseridos += 1
                except Exception as e2:
                    print(f"      ⚠️ Erro no registro linha {registro.numero_linha}: {str(e2)[:100]}")
            
            if inseridos > 0:
                print(f"   🔄 Fallback: {inseridos}/{len(registros)} registros salvos individualmente")
                return True
            
            return False

def main():
    try:
        if len(sys.argv) < 2:
            print("❌ Uso: python processar_generico_csv.py <nome_arquivo.csv>")
            return
        
        nome_arquivo = sys.argv[1]
        print(f"🎯 Processando arquivo: {nome_arquivo}")
        
        processador = ProcessadorGenericoCSV()
        
        sucesso = processador.processar_arquivo_generico(nome_arquivo)
        
        if sucesso:
            print("\n🎉 Processamento concluído com sucesso!")
        else:
            print("\n❌ Falha no processamento!")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()