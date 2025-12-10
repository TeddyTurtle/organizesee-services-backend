#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Download CVM - VLMO e ITR
========================

Script para download dos novos arquivos VLMO e ITR da CVM

Autor: Sistema Automatizado  
Data: 28/09/2025
"""

import os
import requests
import zipfile
from datetime import datetime

def baixar_e_extrair(url, pasta_destino):
    """Baixa e extrai arquivo ZIP"""
    nome_arquivo_zip = os.path.join(pasta_destino, url.split('/')[-1])
    
    print(f"\n[DOWNLOAD] Baixando: {url}")
    try:
        resposta = requests.get(url, timeout=300)
        resposta.raise_for_status()
        
        with open(nome_arquivo_zip, "wb") as f:
            f.write(resposta.content)
        print(f"[OK] Salvo em: {nome_arquivo_zip}")
        
        print("[EXTRACT] Extraindo arquivos...")
        with zipfile.ZipFile(nome_arquivo_zip, "r") as zip_ref:
            zip_ref.extractall(pasta_destino)
        print(f"[OK] Extraído em: {pasta_destino}")
        
        # Remove o arquivo ZIP após extração
        if os.path.exists(nome_arquivo_zip):
            os.remove(nome_arquivo_zip)
            print(f"🗑️ Zip removido: {nome_arquivo_zip}")
            
        return True
        
    except Exception as e:
        print(f"[ERROR] Erro ao processar {url}: {e}")
        return False

def main():
    """Função principal"""
    print("=== DOWNLOAD ARQUIVOS CVM - VLMO e ITR ===")
    print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Definir pasta de destino
    pasta_destino = os.path.join(os.path.dirname(__file__), 'static', 'downloadbruto')
    os.makedirs(pasta_destino, exist_ok=True)
    
    # URLs para download
    urls_download = [
        # VLMO (Valor Mobiliário)
        "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/VLMO/DADOS/vlmo_cia_aberta_2025.zip",
        
        # ITR (Informações Trimestrais) 
        "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_2025.zip"
    ]
    
    sucessos = 0
    falhas = 0
    
    for url in urls_download:
        print(f"\n{'='*60}")
        if baixar_e_extrair(url, pasta_destino):
            sucessos += 1
        else:
            falhas += 1
    
    print(f"\n{'='*60}")
    print("RESUMO DO DOWNLOAD:")
    print(f"   Sucessos: {sucessos}")
    print(f"   Falhas: {falhas}")
    print(f"   Total: {len(urls_download)}")
    
    # Listar arquivos baixados
    print(f"\nARQUIVOS NA PASTA {pasta_destino}:")
    if os.path.exists(pasta_destino):
        arquivos = [f for f in os.listdir(pasta_destino) if f.endswith('.csv')]
        novos_arquivos = [f for f in arquivos if 'vlmo_' in f or 'itr_' in f]
        
        if novos_arquivos:
            print("   NOVOS ARQUIVOS BAIXADOS:")
            for arquivo in sorted(novos_arquivos):
                print(f"   • {arquivo}")
        else:
            print("   Nenhum arquivo novo detectado")
    
    print("\\nDownload concluído!")

if __name__ == "__main__":
    main()