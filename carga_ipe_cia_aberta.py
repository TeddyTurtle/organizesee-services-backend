#!/usr/bin/env python3
"""
Script de carga para arquivo IPE (Informações sobre Política de Execução) - CVM
"""

import os
import sys
import django
from datetime import datetime
import pandas as pd
from django.db import transaction

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from rotinas_automaticas.models import IpeCiaAberta, RegistroExecucao

class CargaIpe:
    def __init__(self):
        self.modelo = IpeCiaAberta
        self.nome_tabela = 'IPE Cia Aberta'
        self.encoding = 'latin-1'
        self.sep = ';'
        
    def processar_arquivo(self, nome_arquivo):
        """Processa o arquivo IPE"""
        print(f"\n{'='*80}")
        print(f"🔄 PROCESSANDO ARQUIVO IPE: {nome_arquivo}")
        print(f"{'='*80}")
        
        caminho_arquivo = f'static/downloadbruto/{nome_arquivo}'
        
        if not os.path.exists(caminho_arquivo):
            print(f"❌ ERRO: Arquivo não encontrado: {caminho_arquivo}")
            return False
            
        inicio = datetime.now()
        
        try:
            # Registrar início da execução
            registro = RegistroExecucao.objects.create(
                sistema='IPE_CVM',
                tabela_destino=self.nome_tabela,
                job_arquivo_processo=nome_arquivo,
                status_execucao='INICIADO',
                dia_horario_execucao=inicio
            )
            
            # Ler arquivo CSV
            print("📖 Lendo arquivo CSV...")
            df = pd.read_csv(caminho_arquivo, 
                           encoding=self.encoding, 
                           sep=self.sep,
                           low_memory=False)
            
            print(f"📊 Total de linhas no arquivo: {len(df):,}")
            print(f"📊 Colunas encontradas: {len(df.columns)}")
            
            # Normalizar nomes das colunas para snake_case
            df.columns = [self.normalizar_nome_coluna(col) for col in df.columns]
            
            # Estatísticas antes do processamento
            registros_existentes = self.modelo.objects.count()
            print(f"📊 Registros existentes na tabela: {registros_existentes:,}")
            
            registros_novos = 0
            registros_atualizados = 0
            registros_ignorados = 0
            
            # Processar em lotes para melhor performance
            tamanho_lote = 1000
            total_lotes = (len(df) + tamanho_lote - 1) // tamanho_lote
            
            print(f"🔄 Processando em {total_lotes} lotes de {tamanho_lote} registros...")
            
            with transaction.atomic():
                for i in range(0, len(df), tamanho_lote):
                    lote = df.iloc[i:i+tamanho_lote]
                    lote_num = (i // tamanho_lote) + 1
                    
                    print(f"  📦 Processando lote {lote_num}/{total_lotes} ({len(lote)} registros)...")
                    
                    objetos_para_criar = []
                    
                    for _, row in lote.iterrows():
                        # Converter valores NaN para None
                        dados = {col: (None if pd.isna(val) else val) for col, val in row.items()}
                        
                        try:
                            # Verificar se já existe (por CNPJ + Data Referência + Protocolo)
                            filtro = {
                                'cnpj_companhia': dados.get('cnpj_companhia'),
                                'data_referencia': dados.get('data_referencia'),
                                'protocolo_entrega': dados.get('protocolo_entrega')
                            }
                            
                            # Remover campos None do filtro
                            filtro = {k: v for k, v in filtro.items() if v is not None}
                            
                            if filtro and self.modelo.objects.filter(**filtro).exists():
                                registros_ignorados += 1
                                continue
                                
                            # Criar novo objeto
                            objeto = self.modelo(**dados)
                            objetos_para_criar.append(objeto)
                            registros_novos += 1
                            
                        except Exception as e:
                            print(f"⚠️ Erro ao processar linha: {e}")
                            continue
                    
                    # Inserção em lote
                    if objetos_para_criar:
                        self.modelo.objects.bulk_create(objetos_para_criar, batch_size=500)
                
            fim = datetime.now()
            duracao = (fim - inicio).total_seconds()
            
            # Atualizar registro de execução
            registro.status_execucao = 'CONCLUIDO'
            registro.dia_horario_finalizacao = fim
            registro.duracao_segundos = int(duracao)
            registro.registros_totais_arquivo = len(df)
            registro.registros_totais_novos = registros_novos
            registro.registros_totais_atualizados = registros_atualizados
            registro.registros_totais_ignorados = registros_ignorados
            registro.save()
            
            # Mover arquivo para pasta processados
            self.mover_arquivo_processado(nome_arquivo)
            
            # Relatório final
            print(f"\n✅ PROCESSAMENTO CONCLUÍDO!")
            print(f"📊 Resumo:")
            print(f"   • Arquivo: {nome_arquivo}")
            print(f"   • Linhas processadas: {len(df):,}")
            print(f"   • Registros novos: {registros_novos:,}")
            print(f"   • Registros ignorados (duplicados): {registros_ignorados:,}")
            print(f"   • Duração: {duracao:.1f} segundos")
            print(f"   • Registros/segundo: {len(df)/duracao:.1f}")
            
            return True
            
        except Exception as e:
            print(f"❌ ERRO durante processamento: {e}")
            if 'registro' in locals():
                registro.status_execucao = 'ERRO'
                registro.erro_detalhes = str(e)
                registro.dia_horario_finalizacao = datetime.now()
                registro.save()
            return False
    
    def normalizar_nome_coluna(self, nome):
        """Converte nomes das colunas para snake_case"""
        import re
        # Converter para snake_case
        nome = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1_\2', nome)
        nome = re.sub(r'([a-z\d])([A-Z])', r'\1_\2', nome)
        return nome.lower()
    
    def mover_arquivo_processado(self, nome_arquivo):
        """Move arquivo para pasta processados"""
        try:
            import shutil
            origem = f'static/downloadbruto/{nome_arquivo}'
            destino = f'static/processados/{nome_arquivo}'
            
            os.makedirs('static/processados', exist_ok=True)
            
            if os.path.exists(origem):
                # Adicionar timestamp se arquivo já existir
                if os.path.exists(destino):
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    nome_base, ext = os.path.splitext(nome_arquivo)
                    destino = f'static/processados/{nome_base}_{timestamp}{ext}'
                
                shutil.move(origem, destino)
                print(f"📁 Arquivo movido para: {destino}")
            
        except Exception as e:
            print(f"⚠️ Erro ao mover arquivo: {e}")

def main():
    """Função principal"""
    if len(sys.argv) != 2:
        print("❌ Uso: python carga_ipe_cia_aberta.py <nome_arquivo.csv>")
        print("   Exemplo: python carga_ipe_cia_aberta.py ipe_cia_aberta_2025.csv")
        sys.exit(1)
    
    nome_arquivo = sys.argv[1]
    
    carga = CargaIpe()
    sucesso = carga.processar_arquivo(nome_arquivo)
    
    if sucesso:
        print("\n🎉 CARGA CONCLUÍDA COM SUCESSO!")
        sys.exit(0)
    else:
        print("\n💥 FALHA NA CARGA!")
        sys.exit(1)

if __name__ == "__main__":
    main()