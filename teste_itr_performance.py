#!/usr/bin/env python
"""
Teste de performance com arquivo ITR menor
"""
import os
import sys
import django
import time

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

def teste_arquivo_menor():
    """Testa com arquivo ITR menor primeiro"""
    
    print("🧪 TESTE DE PERFORMANCE - ARQUIVO ITR MENOR")
    print("=" * 50)
    
    dir_arquivos = 'static/downloadbruto'
    
    # Encontrar arquivo ITR menor
    arquivos_itr = []
    if os.path.exists(dir_arquivos):
        for arquivo in os.listdir(dir_arquivos):
            if arquivo.startswith('itr_') and arquivo.endswith('.csv'):
                filepath = os.path.join(dir_arquivos, arquivo)
                tamanho_mb = os.path.getsize(filepath) / (1024 * 1024)
                arquivos_itr.append((arquivo, tamanho_mb))
    
    if not arquivos_itr:
        print("❌ Nenhum arquivo ITR encontrado")
        return
    
    # Ordenar por tamanho e pegar o menor
    arquivos_itr.sort(key=lambda x: x[1])
    arquivo_teste, tamanho_mb = arquivos_itr[0]
    
    print(f"📁 Arquivo de teste: {arquivo_teste}")
    print(f"📊 Tamanho: {tamanho_mb:.2f} MB")
    
    # Contar registros atuais
    from rotinas_automaticas.models import FreCiaAbertaGenerico
    count_antes = FreCiaAbertaGenerico.objects.count()
    print(f"📊 Registros antes: {count_antes:,}")
    
    # Importar e executar processador
    from processar_itr_otimizado import ProcessadorITROtimizado
    
    processador = ProcessadorITROtimizado(batch_size=500)
    filepath = os.path.join(dir_arquivos, arquivo_teste)
    
    inicio = time.time()
    resultado = processador.processar_arquivo_itr_streaming(filepath)
    fim = time.time()
    
    duracao = fim - inicio
    
    # Verificar resultado
    count_depois = FreCiaAbertaGenerico.objects.count()
    novos_registros = count_depois - count_antes
    
    print(f"\n🎯 RESULTADO DO TESTE:")
    print(f"⏱️ Tempo: {duracao:.2f}s")
    print(f"📊 Linhas processadas: {resultado['linhas_processadas']:,}")
    print(f"✅ Linhas inseridas: {resultado['linhas_inseridas']:,}")
    print(f"❌ Erros: {resultado['linhas_com_erro']:,}")
    print(f"📊 Novos registros no BD: {novos_registros:,}")
    
    if duracao > 0:
        taxa = resultado['linhas_inseridas'] / duracao
        print(f"🚀 Taxa: {taxa:.1f} registros/segundo")
        
        # Avaliar performance
        if taxa > 500:
            print("✅ EXCELENTE: Performance muito superior ao anterior!")
        elif taxa > 100:
            print("✅ MUITO BOM: Performance significativamente melhorada!")
        elif taxa > 50:
            print("✅ BOM: Performance melhorada!")
        elif taxa > 10:
            print("⚠️ REGULAR: Melhor que antes mas ainda pode otimizar")
        else:
            print("❌ BAIXA: Performance ainda problemática")
        
        print(f"\n📈 COMPARAÇÃO:")
        print(f"   Performance anterior: ~6.7 registros/segundo")
        print(f"   Performance atual: {taxa:.1f} registros/segundo")
        print(f"   Melhoria: {(taxa/6.7):.1f}x mais rápido")

if __name__ == '__main__':
    teste_arquivo_menor()