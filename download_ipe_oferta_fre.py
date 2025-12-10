#!/usr/bin/env python3
"""
Script para download de dados IPE, Oferta Distribuição e FRE da CVM
"""

import os
import requests
import zipfile
from datetime import datetime

def baixar_e_extrair(url, pasta_destino):
    """Baixa e extrai um arquivo ZIP"""
    nome_arquivo_zip = os.path.join(pasta_destino, url.split('/')[-1])

    print(f"\n[DOWNLOAD] Baixando: {url}")
    try:
        resposta = requests.get(url, timeout=300)  # 5 minutos de timeout
        resposta.raise_for_status()
        
        with open(nome_arquivo_zip, "wb") as f:
            f.write(resposta.content)
        print(f"[OK] Salvo em: {nome_arquivo_zip}")

        print("[EXTRACT] Extraindo arquivos...")
        with zipfile.ZipFile(nome_arquivo_zip, "r") as zip_ref:
            # Listar arquivos antes de extrair
            arquivos_zip = zip_ref.namelist()
            print(f"[INFO] Arquivos no ZIP: {len(arquivos_zip)}")
            
            zip_ref.extractall(pasta_destino)
        print(f"[OK] Extraído em: {pasta_destino}")

        if os.path.exists(nome_arquivo_zip):
            os.remove(nome_arquivo_zip)
            print(f"🗑️ Zip removido: {nome_arquivo_zip}")
        
        return True, len(arquivos_zip)
        
    except Exception as e:
        print(f"[ERROR] Erro ao processar {url}: {e}")
        return False, 0

def main():
    """Função principal"""
    print("="*80)
    print("📥 DOWNLOAD IPE, OFERTA DISTRIBUIÇÃO E FRE - CVM")
    print("="*80)
    print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # URLs para download
    urls = [
        "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2025.zip",
        "https://dados.cvm.gov.br/dados/OFERTA/DISTRIB/DADOS/oferta_distribuicao.zip",
        "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_2025.zip"
    ]

    # Pasta de destino
    pasta_destino = 'static/downloadbruto'
    os.makedirs(pasta_destino, exist_ok=True)

    # Downloads
    total_arquivos = 0
    downloads_ok = 0
    
    for url in urls:
        sucesso, num_arquivos = baixar_e_extrair(url, pasta_destino)
        if sucesso:
            downloads_ok += 1
            total_arquivos += num_arquivos

    # Listar arquivos extraídos (novos)
    print("\n📁 ARQUIVOS EXTRAÍDOS:")
    print("-" * 50)
    
    # Filtrar arquivos recém-extraídos (últimos 5 minutos)
    import time
    tempo_limite = time.time() - 300  # 5 minutos atrás
    
    novos_arquivos = []
    for arquivo in os.listdir(pasta_destino):
        caminho_arquivo = os.path.join(pasta_destino, arquivo)
        if os.path.isfile(caminho_arquivo):
            tempo_modificacao = os.path.getmtime(caminho_arquivo)
            if tempo_modificacao > tempo_limite:
                tamanho_mb = os.path.getsize(caminho_arquivo) / (1024 * 1024)
                novos_arquivos.append((arquivo, tamanho_mb))
    
    # Exibir arquivos ordenados por nome
    novos_arquivos.sort()
    for nome, tamanho in novos_arquivos:
        print(f"   • {nome} ({tamanho:.1f} MB)")

    print("\n" + "="*80)
    print("📊 RESUMO:")
    print(f"   ✓ Downloads realizados: {downloads_ok}/{len(urls)}")
    print(f"   ✓ Total de arquivos extraídos: {len(novos_arquivos)}")
    print(f"   📂 Pasta de destino: {os.path.abspath(pasta_destino)}")
    
    if downloads_ok == len(urls):
        print("\n🎉 DOWNLOAD CONCLUÍDO COM SUCESSO!")
    else:
        print(f"\n⚠️ DOWNLOAD PARCIAL: {len(urls) - downloads_ok} falhas")
    
    print("="*80)

if __name__ == "__main__":
    main()