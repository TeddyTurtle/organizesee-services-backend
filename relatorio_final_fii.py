#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Relatório Final - Implementação FII
==================================

Gera relatório completo dos dados FCA e FII processados

Autor: Sistema Automatizado
Data: 28/09/2025
"""

import os
import sys
from datetime import datetime

# Configuração do Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')

import django
django.setup()

from django.db import connection
from rotinas_automaticas.models import *


def contar_registros_tabela(nome_tabela):
    """Conta registros em uma tabela específica"""
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) FROM {nome_tabela}")
            return cursor.fetchone()[0]
    except Exception as e:
        print(f"   ERRO ao contar {nome_tabela}: {e}")
        return 0


def gerar_relatorio_completo():
    """Gera relatório completo de implementação"""
    print("="*80)
    print("📊 RELATÓRIO FINAL - IMPLEMENTAÇÃO FCA + FII")
    print("="*80)
    print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Definir tabelas e modelos
    tabelas_fca = {
        'FCA Cia Aberta': 'rotinas_automaticas_fca_cia_aberta',
        'FCA Cia Aberta Auditor': 'rotinas_automaticas_fca_cia_aberta_auditor',
        'FCA Cia Aberta Canal Divulgação': 'rotinas_automaticas_fca_cia_aberta_canal_divulgacao',
        'FCA Cia Aberta Departamento Acionistas': 'rotinas_automaticas_fca_cia_aberta_departamento_acionistas',
        'FCA Cia Aberta Diretor': 'rotinas_automaticas_fca_cia_aberta_diretor',
        'FCA Cia Aberta Diretor Responsável': 'rotinas_automaticas_fca_cia_aberta_diretor_responsavel',
        'FCA Cia Aberta Operação Divulgação': 'rotinas_automaticas_fca_cia_aberta_operacao_divulgacao',
        'FCA Cia Aberta Valor Mobiliário': 'rotinas_automaticas_fca_cia_aberta_valor_mobiliario',
        'FCA Cia Aberta Pessoa Relacionada': 'rotinas_automaticas_fca_cia_aberta_pessoa_relacionada',
        'FCA Cia Aberta Intercompanhia': 'rotinas_automaticas_fca_cia_aberta_intercompanhia'
    }
    
    tabelas_fii = {
        'INF Anual FII Ativo Adquirido': 'rotinas_automaticas_inf_anual_fii_ativo_adquirido',
        'INF Anual FII Ativo Transação': 'rotinas_automaticas_inf_anual_fii_ativo_transacao',
        'INF Anual FII Complemento': 'rotinas_automaticas_inf_anual_fii_complemento',
        'INF Anual FII Diretor Responsável': 'rotinas_automaticas_inf_anual_fii_diretor_responsavel',
        'INF Anual FII Prestador Serviço': 'rotinas_automaticas_inf_anual_fii_prestador_servico',
        'INF Anual FII Processo': 'rotinas_automaticas_inf_anual_fii_processo',
        'INF Anual FII Processo Semelhante': 'rotinas_automaticas_inf_anual_fii_processo_semelhante',
        'INF Anual FII Representante Cotista': 'rotinas_automaticas_inf_anual_fii_representante_cotista',
        'INF Anual FII Ativo Valor Contábil': 'rotinas_automaticas_inf_anual_fii_ativo_valor_contabil',
        'INF Anual FII Experiência Profissional': 'rotinas_automaticas_inf_anual_fii_experiencia_profissional'
    }
    
    print("\n📋 DADOS FCA PROCESSADOS:")
    print("-" * 50)
    total_fca = 0
    for nome, tabela in tabelas_fca.items():
        count = contar_registros_tabela(tabela)
        total_fca += count
        status = "✓" if count > 0 else "⚠"
        print(f"{status} {nome:<40} | {count:>8} registros")
    
    print("\n📋 DADOS FII PROCESSADOS:")
    print("-" * 50)
    total_fii = 0
    for nome, tabela in tabelas_fii.items():
        count = contar_registros_tabela(tabela)
        total_fii += count
        status = "✓" if count > 0 else "⚠"
        print(f"{status} {nome:<40} | {count:>8} registros")
    
    print("\n📊 RESUMO CONSOLIDADO:")
    print("-" * 40)
    print(f"Total FCA: {total_fca:>15} registros")
    print(f"Total FII: {total_fii:>15} registros")
    print(f"TOTAL GERAL: {total_fca + total_fii:>11} registros")
    
    # Verificar registros de execução
    try:
        total_execucoes = RegistroExecucao.objects.count()
        execucoes_hoje = RegistroExecucao.objects.filter(
            dia_horario_inicio__date=datetime.now().date()
        ).count()
        
        print(f"\n📝 CONTROLE DE EXECUÇÃO:")
        print("-" * 40)
        print(f"Total de execuções registradas: {total_execucoes}")
        print(f"Execuções hoje: {execucoes_hoje}")
        
    except Exception as e:
        print(f"\nERRO ao consultar registros de execução: {e}")
    
    # Arquivos restantes
    pasta_origem = os.path.join(os.path.dirname(__file__), 'static', 'downloadbruto')
    
    if os.path.exists(pasta_origem):
        arquivos_restantes = []
        for arquivo in os.listdir(pasta_origem):
            if arquivo.endswith('.csv'):
                arquivos_restantes.append(arquivo)
        
        print(f"\n📁 ARQUIVOS RESTANTES PARA PROCESSAMENTO:")
        print("-" * 50)
        
        if arquivos_restantes:
            for arquivo in sorted(arquivos_restantes):
                print(f"   • {arquivo}")
            print(f"\nTotal: {len(arquivos_restantes)} arquivos")
        else:
            print("   ✓ Todos os arquivos foram processados!")
    
    print("\n" + "="*80)
    print("🎯 IMPLEMENTAÇÃO CONCLUÍDA COM SUCESSO!")
    print("="*80)
    print("\n💡 PRÓXIMOS PASSOS SUGERIDOS:")
    print("   1. Criar rotinas para arquivos FII restantes")
    print("   2. Implementar rotinas mensais FII")
    print("   3. Configurar scheduler para execução automática")
    print("   4. Criar APIs de consulta para os dados")
    print("   5. Implementar relatórios e dashboards")


if __name__ == "__main__":
    gerar_relatorio_completo()