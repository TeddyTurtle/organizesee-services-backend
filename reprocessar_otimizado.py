#!/usr/bin/env python
"""
Script para reprocessar arquivos com a nova engine otimizada
Foca nos arquivos que apresentaram problemas de performance
"""
import os
import sys
import django
import time
from datetime import datetime

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from otimizar_carga_transacional import ProcessadorCSVOtimizado
from rotinas_automaticas.models import *

def verificar_status_atual():
    """Verifica status atual das tabelas"""
    print("=== STATUS ATUAL DAS TABELAS ===")
    
    tabelas = [
        ('FreCiaAberta', FreCiaAberta),
        ('FreCiaAbertaAcaoEntregue', FreCiaAbertaAcaoEntregue),
        ('FreCiaAbertaAuditor', FreCiaAbertaAuditor),
        ('FreCiaAbertaCapitalSocial', FreCiaAbertaCapitalSocial),
        ('FreCiaAbertaGenerico', FreCiaAbertaGenerico),
        ('IpeCiaAberta', IpeCiaAberta),
        ('OfertaDistribuicao', OfertaDistribuicao),
        ('OfertaResolucao160', OfertaResolucao160)
    ]
    
    total_registros = 0
    for nome, modelo in tabelas:
        count = modelo.objects.count()
        print(f"  {nome}: {count:,} registros")
        total_registros += count
    
    print(f"\n  TOTAL GERAL: {total_registros:,} registros")
    return total_registros

def processar_novos_arquivos():
    """Processa apenas arquivos que não foram processados ou que precisam de reprocessamento"""
    
    print("=== PROCESSAMENTO OTIMIZADO DE ARQUIVOS PENDENTES ===")
    
    # Inicializar processador com configurações otimizadas
    processador = ProcessadorCSVOtimizado(batch_size=2000, max_errors=100)
    processador.estatisticas['tempo_inicio'] = time.time()
    
    dir_arquivos = r'C:\Desenvolvendo\servicos_organizesee\static\downloadbruto'
    
    # Mapear apenas arquivos críticos que precisam de reprocessamento
    arquivos_prioritarios = [
        # IPE (se tiver novos arquivos)
        ('ipe_cia_aberta_2025.csv', IpeCiaAberta, 'ipe'),
        # Ofertas (se tiver novos)
        ('oferta_distribuicao_2025.csv', OfertaDistribuicao, 'oferta_distribuicao'),
        ('oferta_resolucao_160_2025.csv', OfertaResolucao160, 'oferta_resolucao_160'),
    ]
    
    # Verificar quais arquivos existem e precisam de processamento
    arquivos_para_processar = []
    
    for nome_arquivo, modelo_class, tipo in arquivos_prioritarios:
        filepath = os.path.join(dir_arquivos, nome_arquivo)
        if os.path.exists(filepath):
            arquivos_para_processar.append((nome_arquivo, modelo_class, tipo))
            print(f"✓ Encontrado: {nome_arquivo}")
        else:
            print(f"⚠️ Não encontrado: {nome_arquivo}")
    
    # Processar arquivos encontrados
    if not arquivos_para_processar:
        print("ℹ️ Nenhum arquivo prioritário encontrado para reprocessamento")
        return
    
    print(f"\n🔄 Processando {len(arquivos_para_processar)} arquivos...")
    
    for nome_arquivo, modelo_class, tipo in arquivos_para_processar:
        filepath = os.path.join(dir_arquivos, nome_arquivo)
        
        print(f"\n--- PROCESSANDO: {nome_arquivo} ---")
        
        # Verificar se já tem dados
        count_atual = modelo_class.objects.count()
        print(f"Registros atuais: {count_atual:,}")
        
        if count_atual > 0:
            print("⚠️ Tabela já possui dados. Pular? (s/N): ", end="")
            # Para automação, assume que não pula
            pular = False
            if pular:
                print("⏭️ Pulando arquivo")
                continue
        
        # Processar arquivo
        inicio = time.time()
        
        if tipo == 'ipe':
            stats = processar_ipe_otimizado(processador, filepath)
        elif tipo.startswith('oferta'):
            stats = processar_oferta_otimizado(processador, filepath, tipo)
        else:
            stats = processador.processar_arquivo_com_transacao(
                filepath, modelo_class, 'generico'
            )
        
        fim = time.time()
        duracao = fim - inicio
        
        if duracao > 0:
            taxa = stats['linhas_inseridas'] / duracao
            print(f"📊 Performance: {taxa:.1f} registros/segundo")
        
        processador.estatisticas['arquivos_processados'] += 1
    
    # Relatório final
    processador.estatisticas['tempo_fim'] = time.time()
    duracao_total = processador.estatisticas['tempo_fim'] - processador.estatisticas['tempo_inicio']
    
    print(f"\n=== RELATÓRIO FINAL ===")
    print(f"⏱️ Tempo total: {duracao_total:.2f}s")
    print(f"📁 Arquivos processados: {processador.estatisticas['arquivos_processados']}")

def processar_ipe_otimizado(processador, filepath):
    """Processa IPE com modelo específico"""
    return processador.processar_arquivo_com_transacao(filepath, IpeCiaAberta, 'ipe')

def processar_oferta_otimizado(processador, filepath, tipo):
    """Processa ofertas com modelo específico"""
    if tipo == 'oferta_distribuicao':
        return processador.processar_arquivo_com_transacao(filepath, OfertaDistribuicao, 'oferta_distribuicao')
    elif tipo == 'oferta_resolucao_160':
        return processador.processar_arquivo_com_transacao(filepath, OfertaResolucao160, 'oferta_resolucao_160')

def main():
    print("🚀 SISTEMA DE REPROCESSAMENTO OTIMIZADO")
    print(f"Início: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Verificar status atual
    total_antes = verificar_status_atual()
    
    # Processar arquivos pendentes
    processar_novos_arquivos()
    
    # Verificar status final
    print("\n" + "="*50)
    total_depois = verificar_status_atual()
    
    diferenca = total_depois - total_antes
    if diferenca > 0:
        print(f"✅ Novos registros inseridos: {diferenca:,}")
    else:
        print("ℹ️ Nenhum novo registro inserido")
    
    print(f"\n✨ Concluído: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == '__main__':
    main()