#!/usr/bin/env python
"""
Processador ITR Flexível e Corrigido
====================================

Processa arquivos ITR com diferentes estruturas usando mapeamento dinâmico.
"""

import os
import sys
import django
import csv
import time
from datetime import datetime, timezone

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from rotinas_automaticas.models import FreCiaAbertaGenerico
from django.db import transaction
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProcessadorITRFlexivel:
    def __init__(self):
        self.diretorio_base = r"c:\Desenvolvendo\servicos_organizesee\static\downloadbruto"
        self.stats = {
            'processados': 0,
            'inseridos': 0,
            'erros': 0,
            'skipped': 0
        }
    
    def mapear_campos_dinamico(self, row, cabecalho, tipo_arquivo):
        """
        Mapeia campos do CSV ITR para FreCiaAbertaGenerico dinamicamente
        """
        try:
            # Campos básicos sempre presentes
            dados = {
                'tipo_arquivo': f'ITR_{tipo_arquivo}',
                'cnpj_companhia': row.get('CNPJ_CIA', ''),
                'data_referencia': row.get('DT_REFER', ''),
                'nome_companhia': row.get('DENOM_CIA', ''),
                'versao': row.get('VERSAO', ''),
                'estrutura_original': ','.join(cabecalho)
            }
            
            # Campos que tentamos mapear para campos específicos
            campos_prioritarios = {
                'CD_CVM': 'campo_1',
                'GRUPO_DFP': 'campo_2',
                'MOEDA': 'campo_3',
                'ESCALA_MOEDA': 'campo_4',
                'ORDEM_EXERC': 'campo_5',
                'DT_INI_EXERC': 'campo_6', 
                'DT_FIM_EXERC': 'campo_7',
                'CD_CONTA': 'campo_8',
                'DS_CONTA': 'campo_9',
                'ST_CONTA_FIXA': 'campo_10'
            }
            
            # Aplica mapeamento prioritário
            for campo_csv, campo_model in campos_prioritarios.items():
                if campo_csv in cabecalho:
                    dados[campo_model] = row.get(campo_csv, '')
            
            # Campos de valor - tenta detectar automaticamente
            campos_valor = [col for col in cabecalho if any(palavra in col.upper() for palavra in ['VL_', 'QT_', 'VALOR', 'QUANTIDADE'])]
            
            for i, campo_valor in enumerate(campos_valor[:5]):  # Máximo 5 valores
                campo_destino = f'valor_{i+1}'
                valor = row.get(campo_valor, '')
                if valor:
                    try:
                        # Tenta converter para float
                        valor_num = valor.replace(',', '.').strip()
                        if valor_num and valor_num != '':
                            dados[campo_destino] = float(valor_num)
                        else:
                            dados[campo_destino] = None
                    except (ValueError, TypeError):
                        dados[campo_destino] = None
                else:
                    dados[campo_destino] = None
            
            # Mapeia campos restantes para campos genéricos
            campos_usados = set(['CNPJ_CIA', 'DT_REFER', 'DENOM_CIA', 'VERSAO'] + 
                               list(campos_prioritarios.keys()) + campos_valor)
            
            campos_extras = [col for col in cabecalho if col not in campos_usados]
            
            # Usa campos genéricos restantes
            campos_disponiveis = [f'campo_{i}' for i in range(11, 21)]
            for i, campo_extra in enumerate(campos_extras):
                if i < len(campos_disponiveis):
                    campo_destino = campos_disponiveis[i]
                    dados[campo_destino] = row.get(campo_extra, '')
            
            return dados
            
        except Exception as e:
            logger.error(f"Erro no mapeamento dinâmico: {e}")
            return None
    
    def detectar_tipo_arquivo(self, nome_arquivo):
        """Detecta tipo de arquivo ITR baseado no nome"""
        nome_lower = nome_arquivo.lower()
        if 'composicao_capital' in nome_lower:
            return 'COMPOSICAO_CAPITAL'
        elif 'dra_con' in nome_lower:
            return 'DRA_CONSOLIDADO'
        elif 'dra_ind' in nome_lower:
            return 'DRA_INDIVIDUAL'
        elif 'dfc_md_con' in nome_lower:
            return 'DFC_MD_CONSOLIDADO'
        elif 'dfc_md_ind' in nome_lower:
            return 'DFC_MD_INDIVIDUAL'
        elif 'dmpl_con' in nome_lower:
            return 'DMPL_CONSOLIDADO'
        elif 'dmpl_ind' in nome_lower:
            return 'DMPL_INDIVIDUAL'
        else:
            return 'GERAL'
    
    def stream_csv_reader(self, caminho_arquivo):
        """Lê CSV usando streaming para arquivos grandes"""
        try:
            nome_arquivo = os.path.basename(caminho_arquivo)
            tipo_arquivo = self.detectar_tipo_arquivo(nome_arquivo)
            
            with open(caminho_arquivo, 'r', encoding='latin-1') as arquivo:
                reader = csv.DictReader(arquivo, delimiter=';')
                cabecalho = reader.fieldnames
                
                if not cabecalho:
                    logger.error(f"Cabeçalho não encontrado em {caminho_arquivo}")
                    return
                
                logger.info(f"📋 Tipo: {tipo_arquivo}")
                logger.info(f"📋 Campos: {', '.join(cabecalho[:8])}...")
                
                batch = []
                batch_size = 1000
                
                for linha_num, row in enumerate(reader, 1):
                    if linha_num % 2000 == 0:
                        print(f"   📊 Processando linha {linha_num:,}...")
                    
                    self.stats['processados'] += 1
                    
                    # Mapeia campos dinamicamente
                    dados_mapeados = self.mapear_campos_dinamico(row, cabecalho, tipo_arquivo)
                    if not dados_mapeados:
                        self.stats['erros'] += 1
                        continue
                    
                    batch.append(dados_mapeados)
                    
                    # Processa batch
                    if len(batch) >= batch_size:
                        yield batch
                        batch = []
                
                # Processa último batch
                if batch:
                    yield batch
                    
        except Exception as e:
            logger.error(f"Erro ao ler arquivo {caminho_arquivo}: {e}")
    
    def processar_batch_atomico(self, batch):
        """Processa batch com transação atômica"""
        try:
            with transaction.atomic():
                objetos = []
                for dados in batch:
                    try:
                        # Verifica duplicata mais simples
                        if FreCiaAbertaGenerico.objects.filter(
                            cnpj_companhia=dados['cnpj_companhia'],
                            data_referencia=dados['data_referencia'],
                            tipo_arquivo=dados['tipo_arquivo'],
                            versao=dados.get('versao', '')
                        ).exists():
                            self.stats['skipped'] += 1
                            continue
                        
                        obj = FreCiaAbertaGenerico(**dados)
                        objetos.append(obj)
                        
                    except Exception as e:
                        logger.warning(f"Erro na preparação do objeto: {e}")
                        self.stats['erros'] += 1
                        continue
                
                if objetos:
                    FreCiaAbertaGenerico.objects.bulk_create(objetos, ignore_conflicts=True)
                    self.stats['inseridos'] += len(objetos)
                    print(f"   ✅ Batch inserido: {len(objetos)} registros")
                else:
                    print(f"   ⚠️ Batch vazio - todos duplicados ou com erro")
                    
        except Exception as e:
            logger.error(f"Erro no batch: {e}")
            # Fallback: processamento individual
            self.processar_individualmente(batch)
    
    def processar_individualmente(self, batch):
        """Fallback: processa registros individualmente"""
        print(f"   🔄 Fallback: processamento individual de {len(batch)} registros")
        for dados in batch:
            try:
                if not FreCiaAbertaGenerico.objects.filter(
                    cnpj_companhia=dados['cnpj_companhia'],
                    data_referencia=dados['data_referencia'],
                    tipo_arquivo=dados['tipo_arquivo'],
                    versao=dados.get('versao', '')
                ).exists():
                    FreCiaAbertaGenerico.objects.create(**dados)
                    self.stats['inseridos'] += 1
                else:
                    self.stats['skipped'] += 1
            except Exception as e:
                logger.warning(f"Erro individual: {e}")
                self.stats['erros'] += 1
    
    def processar_arquivo_itr(self, caminho_arquivo):
        """Processa um arquivo ITR específico"""
        nome_arquivo = os.path.basename(caminho_arquivo)
        tamanho_mb = os.path.getsize(caminho_arquivo) / (1024 * 1024)
        
        print(f"\n🔄 Processando: {nome_arquivo}")
        print(f"📊 Tamanho: {tamanho_mb:.2f} MB")
        
        inicio = time.time()
        
        try:
            # Processa arquivo em batches
            for batch in self.stream_csv_reader(caminho_arquivo):
                self.processar_batch_atomico(batch)
            
            fim = time.time()
            tempo_total = fim - inicio
            
            # Estatísticas
            print(f"\n✅ CONCLUÍDO: {nome_arquivo}")
            print(f"⏱️ Tempo: {tempo_total:.1f}s")
            print(f"📊 Processados: {self.stats['processados']:,}")
            print(f"✅ Inseridos: {self.stats['inseridos']:,}")
            print(f"⚠️ Duplicados: {self.stats['skipped']:,}")
            print(f"❌ Erros: {self.stats['erros']:,}")
            
            if tempo_total > 0 and self.stats['inseridos'] > 0:
                taxa = self.stats['inseridos'] / tempo_total
                print(f"🚀 Taxa: {taxa:.1f} registros/segundo")
            
        except Exception as e:
            logger.error(f"Erro fatal processando {nome_arquivo}: {e}")
    
    def processar_arquivo_teste(self, nome_arquivo=None):
        """Processa um arquivo específico para teste"""
        if not nome_arquivo:
            # Pega arquivo ITR menor para teste
            arquivos_itr = [f for f in os.listdir(self.diretorio_base) 
                           if f.startswith('itr_cia_aberta') and f.endswith('.csv')]
            
            if not arquivos_itr:
                print("❌ Nenhum arquivo ITR encontrado!")
                return
            
            # Ordena por tamanho (menor primeiro)
            arquivos_itr.sort(key=lambda x: os.path.getsize(os.path.join(self.diretorio_base, x)))
            nome_arquivo = arquivos_itr[0]
        
        caminho_arquivo = os.path.join(self.diretorio_base, nome_arquivo)
        
        if not os.path.exists(caminho_arquivo):
            print(f"❌ Arquivo não encontrado: {nome_arquivo}")
            return
        
        # Reset stats
        self.stats = {'processados': 0, 'inseridos': 0, 'erros': 0, 'skipped': 0}
        
        print(f"🧪 TESTE DE PERFORMANCE - ITR FLEXÍVEL")
        print(f"📁 Arquivo: {nome_arquivo}")
        
        self.processar_arquivo_itr(caminho_arquivo)

def main():
    processador = ProcessadorITRFlexivel()
    
    if len(sys.argv) > 1:
        nome_arquivo = sys.argv[1]
        processador.processar_arquivo_teste(nome_arquivo)
    else:
        processador.processar_arquivo_teste()

if __name__ == "__main__":
    main()