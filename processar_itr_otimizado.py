#!/usr/bin/env python
"""
Sistema de carga otimizado para arquivos ITR e VLMO com transações atômicas
Resolve problemas de performance e memória
"""
import os
import sys
import django
import csv
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import List, Dict, Any, Generator

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from django.db import transaction, connection
from django.db.utils import IntegrityError, DataError
from rotinas_automaticas.models import *

class ProcessadorITROtimizado:
    """Processador otimizado para arquivos ITR com streaming e transações"""
    
    def __init__(self, batch_size: int = 1000):
        self.batch_size = batch_size
        self.estatisticas = {
            'arquivos_processados': 0,
            'linhas_processadas': 0,
            'linhas_inseridas': 0,
            'linhas_com_erro': 0,
            'tempo_inicio': None,
            'tempo_fim': None
        }
    
    def stream_csv_reader(self, filepath: str) -> Generator[Dict[str, str], None, None]:
        """Lê CSV em streaming para economizar memória"""
        print(f"🔄 Abrindo arquivo: {os.path.basename(filepath)}")
        try:
            with open(filepath, 'r', encoding='latin-1', newline='') as arquivo:
                reader = csv.DictReader(arquivo, delimiter=';')
                linha_num = 0
                for linha in reader:
                    linha_num += 1
                    if linha_num % 5000 == 0:
                        print(f"   📊 Lendo linha {linha_num:,}")
                    yield linha_num, linha
        except Exception as e:
            print(f"❌ Erro ao abrir arquivo {filepath}: {e}")
            return
    
    def safe_convert(self, valor: str, tipo: str):
        """Converte valores de forma segura"""
        if not valor or valor.strip() == '' or valor.strip().lower() == 'null':
            return None
        
        try:
            valor = valor.strip()
            if tipo == 'int':
                return int(float(valor))
            elif tipo == 'decimal':
                return Decimal(valor.replace(',', '.'))
            else:
                return valor
        except (ValueError, TypeError, InvalidOperation):
            return None
    
    def criar_modelo_generico_itr(self, linha: Dict[str, str], tipo_arquivo: str) -> Any:
        """Cria modelo genérico para qualquer tipo ITR"""
        
        # Campos básicos comuns a todos os ITRs
        dados_basicos = {
            'cnpj_cia': self.safe_convert(linha.get('CNPJ_CIA'), 'str'),
            'dt_refer': self.safe_convert(linha.get('DT_REFER'), 'str'),
            'versao': self.safe_convert(linha.get('VERSAO'), 'int'),
            'denom_cia': self.safe_convert(linha.get('DENOM_CIA'), 'str'),
            'cd_cvm': self.safe_convert(linha.get('CD_CVM'), 'int'),
            'grupo_dfp': self.safe_convert(linha.get('GRUPO_DFP'), 'str'),
            'moeda': self.safe_convert(linha.get('MOEDA'), 'str'),
            'escala_moeda': self.safe_convert(linha.get('ESCALA_MOEDA'), 'str'),
            'ordem_exerc': self.safe_convert(linha.get('ORDEM_EXERC'), 'str'),
            'dt_ini_exerc': self.safe_convert(linha.get('DT_INI_EXERC'), 'str'),
            'dt_fim_exerc': self.safe_convert(linha.get('DT_FIM_EXERC'), 'str')
        }
        
        # Campos específicos por tipo
        campos_especificos = {}
        for key, value in linha.items():
            if key not in dados_basicos and value and value.strip() != 'null':
                campos_especificos[key] = value.strip()
        
        # Criar modelo genérico
        try:
            modelo = FreCiaAbertaGenerico(
                **dados_basicos,
                campos_extras=str(campos_especificos) if campos_especificos else None
            )
            return modelo
        except Exception as e:
            print(f"⚠️ Erro ao criar modelo: {e}")
            return None
    
    def processar_arquivo_itr_streaming(self, filepath: str) -> Dict[str, Any]:
        """Processa arquivo ITR com streaming e transações otimizadas"""
        nome_arquivo = os.path.basename(filepath)
        tipo_arquivo = nome_arquivo.replace('.csv', '').replace('_2025', '')
        
        print(f"\n🔄 PROCESSANDO: {nome_arquivo}")
        
        estatisticas_arquivo = {
            'nome': nome_arquivo,
            'tipo': tipo_arquivo,
            'linhas_processadas': 0,
            'linhas_inseridas': 0,
            'linhas_com_erro': 0,
            'tempo_inicio': time.time(),
            'erro_fatal': None
        }
        
        batch = []
        
        try:
            for linha_num, linha in self.stream_csv_reader(filepath):
                self.estatisticas['linhas_processadas'] += 1
                estatisticas_arquivo['linhas_processadas'] += 1
                
                try:
                    # Criar modelo
                    modelo = self.criar_modelo_generico_itr(linha, tipo_arquivo)
                    
                    if modelo:
                        batch.append(modelo)
                    
                    # Inserir batch quando atingir limite
                    if len(batch) >= self.batch_size:
                        inseridos = self.inserir_batch_transacional(batch)
                        estatisticas_arquivo['linhas_inseridas'] += inseridos
                        self.estatisticas['linhas_inseridas'] += inseridos
                        batch = []
                        
                        # Feedback de progresso
                        if estatisticas_arquivo['linhas_processadas'] % 10000 == 0:
                            print(f"   📊 {estatisticas_arquivo['linhas_processadas']:,} linhas processadas")
                
                except Exception as e:
                    estatisticas_arquivo['linhas_com_erro'] += 1
                    self.estatisticas['linhas_com_erro'] += 1
                    
                    if estatisticas_arquivo['linhas_com_erro'] % 100 == 0:
                        print(f"   ⚠️ {estatisticas_arquivo['linhas_com_erro']} erros acumulados")
            
            # Inserir batch final
            if batch:
                inseridos = self.inserir_batch_transacional(batch)
                estatisticas_arquivo['linhas_inseridas'] += inseridos
                self.estatisticas['linhas_inseridas'] += inseridos
        
        except Exception as e:
            estatisticas_arquivo['erro_fatal'] = str(e)
            print(f"❌ ERRO FATAL: {e}")
        
        estatisticas_arquivo['tempo_fim'] = time.time()
        estatisticas_arquivo['duracao'] = estatisticas_arquivo['tempo_fim'] - estatisticas_arquivo['tempo_inicio']
        
        # Relatório do arquivo
        print(f"   ✅ Processadas: {estatisticas_arquivo['linhas_processadas']:,}")
        print(f"   ✅ Inseridas: {estatisticas_arquivo['linhas_inseridas']:,}")
        print(f"   ❌ Erros: {estatisticas_arquivo['linhas_com_erro']:,}")
        print(f"   ⏱️ Tempo: {estatisticas_arquivo['duracao']:.1f}s")
        
        if estatisticas_arquivo['duracao'] > 0 and estatisticas_arquivo['linhas_inseridas'] > 0:
            taxa = estatisticas_arquivo['linhas_inseridas'] / estatisticas_arquivo['duracao']
            print(f"   🚀 Taxa: {taxa:.1f} registros/segundo")
        
        return estatisticas_arquivo
    
    def inserir_batch_transacional(self, batch: List[Any]) -> int:
        """Insere batch com transação atômica e retry individual"""
        if not batch:
            return 0
        
        try:
            # Tentativa de inserção em lote (mais eficiente)
            with transaction.atomic():
                FreCiaAbertaGenerico.objects.bulk_create(batch, ignore_conflicts=True)
                return len(batch)
        
        except Exception as e:
            # Se falhar o lote, tentar individualmente
            print(f"   ⚠️ Lote falhou, tentando individualmente...")
            inseridos = 0
            
            for modelo in batch:
                try:
                    with transaction.atomic():
                        FreCiaAbertaGenerico.objects.create(
                            cnpj_cia=modelo.cnpj_cia,
                            dt_refer=modelo.dt_refer,
                            versao=modelo.versao,
                            denom_cia=modelo.denom_cia,
                            cd_cvm=modelo.cd_cvm,
                            campos_extras=modelo.campos_extras
                        )
                        inseridos += 1
                except Exception:
                    # Erro individual - continua processamento
                    pass
            
            return inseridos

def processar_todos_arquivos_itr():
    """Processa todos os arquivos ITR pendentes"""
    processador = ProcessadorITROtimizado(batch_size=2000)
    processador.estatisticas['tempo_inicio'] = time.time()
    
    print("🚀 SISTEMA DE PROCESSAMENTO ITR OTIMIZADO")
    print("=" * 60)
    
    dir_arquivos = 'static/downloadbruto'
    
    # Encontrar arquivos ITR não processados
    arquivos_itr = []
    if os.path.exists(dir_arquivos):
        for arquivo in os.listdir(dir_arquivos):
            if arquivo.startswith('itr_') and arquivo.endswith('.csv'):
                filepath = os.path.join(dir_arquivos, arquivo)
                tamanho_mb = os.path.getsize(filepath) / (1024 * 1024)
                arquivos_itr.append((arquivo, tamanho_mb))
    
    # Ordenar por tamanho (menores primeiro para teste)
    arquivos_itr.sort(key=lambda x: x[1])
    
    print(f"📁 Encontrados {len(arquivos_itr)} arquivos ITR:")
    for arquivo, tamanho in arquivos_itr:
        print(f"   {arquivo}: {tamanho:.2f} MB")
    
    if not arquivos_itr:
        print("⚠️ Nenhum arquivo ITR encontrado")
        return
    
    # Processar cada arquivo
    resultados = []
    for arquivo, tamanho_mb in arquivos_itr:
        filepath = os.path.join(dir_arquivos, arquivo)
        
        print(f"\n{'='*60}")
        print(f"📄 ARQUIVO: {arquivo} ({tamanho_mb:.2f} MB)")
        
        resultado = processador.processar_arquivo_itr_streaming(filepath)
        resultados.append(resultado)
        processador.estatisticas['arquivos_processados'] += 1
        
        # Verificar se há problemas graves
        if resultado.get('erro_fatal'):
            print(f"❌ Erro fatal em {arquivo}, continuando com próximo arquivo...")
        
        # Pequena pausa entre arquivos para não sobrecarregar
        time.sleep(1)
    
    # Relatório final
    processador.estatisticas['tempo_fim'] = time.time()
    duracao_total = processador.estatisticas['tempo_fim'] - processador.estatisticas['tempo_inicio']
    
    print(f"\n{'='*60}")
    print("🎯 RELATÓRIO FINAL")
    print(f"📁 Arquivos processados: {processador.estatisticas['arquivos_processados']}")
    print(f"📊 Linhas processadas: {processador.estatisticas['linhas_processadas']:,}")
    print(f"✅ Linhas inseridas: {processador.estatisticas['linhas_inseridas']:,}")
    print(f"❌ Linhas com erro: {processador.estatisticas['linhas_com_erro']:,}")
    print(f"⏱️ Tempo total: {duracao_total:.1f}s ({duracao_total/60:.1f} min)")
    
    if duracao_total > 0 and processador.estatisticas['linhas_inseridas'] > 0:
        taxa_geral = processador.estatisticas['linhas_inseridas'] / duracao_total
        print(f"🚀 Taxa média: {taxa_geral:.1f} registros/segundo")
        
        # Comparar com problema anterior
        if taxa_geral > 50:
            print("✅ PERFORMANCE EXCELENTE! Problema resolvido!")
        elif taxa_geral > 20:
            print("✅ PERFORMANCE BOA! Melhoria significativa!")
        else:
            print("⚠️ Performance ainda pode melhorar")
    
    return resultados

def main():
    """Função principal"""
    print(f"⚡ INÍCIO: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Verificar se modelo genérico existe
    try:
        FreCiaAbertaGenerico.objects.count()
        print("✅ Modelo FreCiaAbertaGenerico disponível")
    except Exception as e:
        print(f"❌ Problema com modelo genérico: {e}")
        return
    
    # Processar arquivos
    resultados = processar_todos_arquivos_itr()
    
    # Verificar resultado final
    print(f"\n🏁 CONCLUÍDO: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Mostrar novo total de registros
    try:
        total_fre_generico = FreCiaAbertaGenerico.objects.count()
        print(f"📊 TOTAL FreCiaAbertaGenerico: {total_fre_generico:,} registros")
    except Exception as e:
        print(f"❌ Erro ao contar registros finais: {e}")

if __name__ == '__main__':
    main()