#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Verificar Códigos de Ativos
==========================

Script para verificar quais códigos de ativos existem na tabela de preços

Autor: Sistema Automatizado
Data: 28/09/2025
"""

import os
import sys

# Configuração do Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')

import django
django.setup()

from rotinas_automaticas.models import AtivosPrecosBruto

def verificar_codigos_ativos():
    """Verifica códigos de ativos únicos na tabela de preços"""
    print("=== CÓDIGOS DE ATIVOS NA TABELA DE PREÇOS ===")
    
    try:
        # Contar total de registros
        total_registros = AtivosPrecosBruto.objects.count()
        print(f"Total de registros na tabela: {total_registros:,}")
        
        # Códigos únicos
        codigos = AtivosPrecosBruto.objects.values_list('codigo_ativo', flat=True).distinct()
        total_codigos = codigos.count()
        print(f"Total de códigos únicos: {total_codigos:,}")
        
        # Mostrar alguns exemplos
        print(f"\nPrimeiros 20 códigos:")
        for i, codigo in enumerate(list(codigos)[:20]):
            print(f"  {i+1:2d}. {codigo}")
        
        # Verificar se há códigos vazios
        vazios = AtivosPrecosBruto.objects.filter(codigo_ativo__isnull=True).count()
        if vazios > 0:
            print(f"\nAVISO: {vazios} registros com código_ativo vazio")
        
        # Salvar lista completa em arquivo para referência
        with open('codigos_ativos_precos.txt', 'w', encoding='utf-8') as f:
            f.write(f"# Códigos de Ativos na Tabela de Preços\n")
            f.write(f"# Total: {total_codigos} códigos únicos\n")
            f.write(f"# Data: {django.utils.timezone.now()}\n\n")
            
            for codigo in codigos.order_by('codigo_ativo'):
                f.write(f"{codigo}\n")
        
        print(f"\nLista completa salva em: codigos_ativos_precos.txt")
        
    except Exception as e:
        print(f"ERRO: {e}")

if __name__ == "__main__":
    verificar_codigos_ativos()