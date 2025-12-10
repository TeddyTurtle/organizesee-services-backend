#!/usr/bin/env python
"""
Verificação completa do status das tabelas CVM e arquivos
"""
import os
import sys
import django

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from rotinas_automaticas.models import *
from django.db import connection

def verificar_tabelas_cvm():
    """Verifica status de todas as tabelas CVM"""
    print('🔍 VERIFICAÇÃO COMPLETA DAS TABELAS CVM')
    print('=' * 60)
    
    tabelas_status = []
    total_registros = 0
    
    # Verificar FCA
    try:
        count_fca = FcaCiaAberta.objects.count()
        print(f'✅ FcaCiaAberta: {count_fca:,} registros')
        tabelas_status.append(('FCA', count_fca, '✅'))
        total_registros += count_fca
    except Exception as e:
        print(f'❌ FcaCiaAberta: ERRO - {e}')
        tabelas_status.append(('FCA', 0, '❌'))
    
    # Verificar FRE
    try:
        count_fre = FreCiaAberta.objects.count()
        count_fre_acao = FreCiaAbertaAcaoEntregue.objects.count()
        count_fre_auditor = FreCiaAbertaAuditor.objects.count()
        count_fre_capital = FreCiaAbertaCapitalSocial.objects.count()
        count_fre_generico = FreCiaAbertaGenerico.objects.count()
        
        print(f'✅ FreCiaAberta: {count_fre:,} registros')
        print(f'✅ FreCiaAbertaAcaoEntregue: {count_fre_acao:,} registros')
        print(f'✅ FreCiaAbertaAuditor: {count_fre_auditor:,} registros')
        print(f'✅ FreCiaAbertaCapitalSocial: {count_fre_capital:,} registros')
        print(f'✅ FreCiaAbertaGenerico: {count_fre_generico:,} registros')
        
        total_fre = count_fre + count_fre_acao + count_fre_auditor + count_fre_capital + count_fre_generico
        tabelas_status.append(('FRE', total_fre, '✅'))
        total_registros += total_fre
    except Exception as e:
        print(f'❌ FRE: ERRO - {e}')
        tabelas_status.append(('FRE', 0, '❌'))
    
    # Verificar IPE
    try:
        count_ipe = IpeCiaAberta.objects.count()
        print(f'✅ IpeCiaAberta: {count_ipe:,} registros')
        tabelas_status.append(('IPE', count_ipe, '✅'))
        total_registros += count_ipe
    except Exception as e:
        print(f'❌ IpeCiaAberta: ERRO - {e}')
        tabelas_status.append(('IPE', 0, '❌'))
    
    # Verificar Ofertas
    try:
        count_oferta_dist = OfertaDistribuicao.objects.count()
        count_oferta_160 = OfertaResolucao160.objects.count()
        
        print(f'✅ OfertaDistribuicao: {count_oferta_dist:,} registros')
        print(f'✅ OfertaResolucao160: {count_oferta_160:,} registros')
        
        total_ofertas = count_oferta_dist + count_oferta_160
        tabelas_status.append(('Ofertas', total_ofertas, '✅'))
        total_registros += total_ofertas
    except Exception as e:
        print(f'❌ Ofertas: ERRO - {e}')
        tabelas_status.append(('Ofertas', 0, '❌'))
    
    # Verificar tabelas ITR (via SQL direto)
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = DATABASE() 
                AND table_name LIKE '%itr%'
            """)
            tabelas_itr = cursor.fetchall()
            print(f'\n📊 Tabelas ITR encontradas: {len(tabelas_itr)}')
            
            total_itr = 0
            for tabela in tabelas_itr:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {tabela[0]}")
                    count = cursor.fetchone()[0]
                    print(f'   {tabela[0]}: {count:,} registros')
                    total_itr += count
                except Exception as e:
                    print(f'   {tabela[0]}: ERRO - {e}')
            
            if total_itr > 0:
                tabelas_status.append(('ITR', total_itr, '✅'))
                total_registros += total_itr
            else:
                tabelas_status.append(('ITR', 0, '⚠️'))
    except Exception as e:
        print(f'❌ ITR: ERRO - {e}')
        tabelas_status.append(('ITR', 0, '❌'))
    
    # Verificar tabelas VLMO
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = DATABASE() 
                AND table_name LIKE '%vlmo%'
            """)
            tabelas_vlmo = cursor.fetchall()
            print(f'\n📊 Tabelas VLMO encontradas: {len(tabelas_vlmo)}')
            
            total_vlmo = 0
            for tabela in tabelas_vlmo:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {tabela[0]}")
                    count = cursor.fetchone()[0]
                    print(f'   {tabela[0]}: {count:,} registros')
                    total_vlmo += count
                except Exception as e:
                    print(f'   {tabela[0]}: ERRO - {e}')
            
            if total_vlmo > 0:
                tabelas_status.append(('VLMO', total_vlmo, '✅'))
                total_registros += total_vlmo
            else:
                tabelas_status.append(('VLMO', 0, '⚠️'))
    except Exception as e:
        print(f'❌ VLMO: ERRO - {e}')
        tabelas_status.append(('VLMO', 0, '❌'))
    
    print(f'\n🎯 TOTAL GERAL: {total_registros:,} registros')
    return tabelas_status, total_registros

def verificar_arquivos_baixados():
    """Verifica arquivos baixados"""
    print('\n📁 VERIFICAÇÃO DE ARQUIVOS BAIXADOS')
    print('=' * 60)
    
    dir_arquivos = 'static/downloadbruto'
    if not os.path.exists(dir_arquivos):
        print(f'❌ Diretório não encontrado: {dir_arquivos}')
        return
    
    arquivos = os.listdir(dir_arquivos)
    arquivos_csv = [a for a in arquivos if a.endswith('.csv')]
    
    print(f'📊 Total de arquivos CSV: {len(arquivos_csv)}')
    
    # Contar por tipo
    tipos_arquivo = {
        'FCA': [a for a in arquivos_csv if 'fca_' in a],
        'FRE': [a for a in arquivos_csv if 'fre_' in a],
        'ITR': [a for a in arquivos_csv if 'itr_' in a],
        'IPE': [a for a in arquivos_csv if 'ipe_' in a],
        'VLMO': [a for a in arquivos_csv if 'vlmo_' in a],
        'Ofertas': [a for a in arquivos_csv if 'oferta_' in a],
        'FII': [a for a in arquivos_csv if 'inf_' in a and 'fii' in a]
    }
    
    for tipo, arquivos_tipo in tipos_arquivo.items():
        if arquivos_tipo:
            print(f'✅ Arquivos {tipo}: {len(arquivos_tipo)}')
            # Mostrar tamanhos dos arquivos
            for arquivo in arquivos_tipo[:3]:  # Primeiros 3
                filepath = os.path.join(dir_arquivos, arquivo)
                try:
                    tamanho_mb = os.path.getsize(filepath) / (1024 * 1024)
                    print(f'   {arquivo}: {tamanho_mb:.2f} MB')
                except:
                    print(f'   {arquivo}: tamanho desconhecido')
            if len(arquivos_tipo) > 3:
                print(f'   ... e mais {len(arquivos_tipo) - 3} arquivos')
        else:
            print(f'⚠️ Arquivos {tipo}: 0')
    
    return tipos_arquivo

def detectar_problemas_performance():
    """Detecta problemas de performance baseado nos dados"""
    print('\n⚡ ANÁLISE DE PERFORMANCE')
    print('=' * 60)
    
    problemas = []
    
    # Verificar se há dados mas poucos registros (indicativo de problema)
    dir_arquivos = 'static/downloadbruto'
    if os.path.exists(dir_arquivos):
        arquivos_csv = [a for a in os.listdir(dir_arquivos) if a.endswith('.csv')]
        
        # Verificar tamanhos vs registros
        for arquivo in arquivos_csv:
            if 'itr_' in arquivo or 'fre_' in arquivo:
                filepath = os.path.join(dir_arquivos, arquivo)
                try:
                    tamanho_mb = os.path.getsize(filepath) / (1024 * 1024)
                    if tamanho_mb > 10:  # Arquivo grande
                        # Estimar linhas (aproximadamente 1KB por linha)
                        linhas_estimadas = int(tamanho_mb * 1000)
                        problemas.append({
                            'arquivo': arquivo,
                            'tamanho_mb': tamanho_mb,
                            'linhas_estimadas': linhas_estimadas,
                            'problema': 'Arquivo grande ainda não processado'
                        })
                except Exception as e:
                    problemas.append({
                        'arquivo': arquivo,
                        'problema': f'Erro ao verificar: {e}'
                    })
    
    if problemas:
        print('❌ PROBLEMAS DETECTADOS:')
        for problema in problemas:
            print(f"   📄 {problema['arquivo']}")
            if 'tamanho_mb' in problema:
                print(f"      Tamanho: {problema['tamanho_mb']:.2f} MB")
                print(f"      Linhas estimadas: {problema['linhas_estimadas']:,}")
            print(f"      Problema: {problema['problema']}")
    else:
        print('✅ Nenhum problema crítico detectado')
    
    return problemas

def main():
    print('🚀 VERIFICAÇÃO COMPLETA DO SISTEMA CVM')
    print('=' * 80)
    
    # 1. Verificar tabelas
    tabelas_status, total_registros = verificar_tabelas_cvm()
    
    # 2. Verificar arquivos
    tipos_arquivo = verificar_arquivos_baixados()
    
    # 3. Detectar problemas
    problemas = detectar_problemas_performance()
    
    # 4. Resumo final
    print('\n🎯 RESUMO EXECUTIVO')
    print('=' * 60)
    
    tabelas_ok = sum(1 for _, _, status in tabelas_status if status == '✅')
    tabelas_total = len(tabelas_status)
    
    print(f'📊 Tabelas funcionais: {tabelas_ok}/{tabelas_total}')
    print(f'📁 Total de registros: {total_registros:,}')
    print(f'⚠️ Problemas detectados: {len(problemas)}')
    
    if problemas:
        print('\n🔧 RECOMENDAÇÕES:')
        print('   1. Implementar processamento com transações atômicas')
        print('   2. Usar streaming CSV para arquivos grandes')
        print('   3. Processar em lotes para melhor performance')
        print('   4. Adicionar retry automático para falhas individuais')
    else:
        print('\n✅ Sistema funcionando corretamente!')

if __name__ == '__main__':
    main()