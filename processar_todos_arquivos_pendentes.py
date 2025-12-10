#!/usr/bin/env python
"""
Processador Completo de Todos os Arquivos CVM
==============================================

Identifica e processa TODOS os arquivos pendentes na pasta de download.
"""

import os
import sys
import django
import time
from datetime import datetime

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from rotinas_automaticas.models import FreCiaAbertaGenerico
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProcessadorCompletoArquivos:
    def __init__(self):
        self.diretorio_base = r"c:\Desenvolvendo\servicos_organizesee\static\downloadbruto"
        self.stats_totais = {
            'arquivos_encontrados': 0,
            'arquivos_processados': 0,
            'arquivos_erro': 0,
            'arquivos_ignorados': 0,
            'total_registros': 0,
            'tipos_processados': {}
        }
    
    def identificar_tipo_arquivo(self, nome_arquivo):
        """Identifica o tipo do arquivo baseado no nome"""
        nome_lower = nome_arquivo.lower()
        
        # Arquivos CVM
        if nome_lower.startswith('fca_cia_aberta'):
            return 'FCA_CVM'
        elif nome_lower.startswith('fre_cia_aberta'):
            return 'FRE_CVM'
        elif nome_lower.startswith('itr_cia_aberta'):
            return 'ITR_CVM'
        elif nome_lower.startswith('ipe_cia_aberta'):
            return 'IPE_CVM'
        elif nome_lower.startswith('vlmo_cia_aberta'):
            return 'VLMO_CVM'
        elif nome_lower.startswith('oferta_'):
            return 'OFERTA_CVM'
        
        # Arquivos FII
        elif nome_lower.startswith('inf_anual_fii'):
            return 'FII_ANUAL'
        elif nome_lower.startswith('inf_mensal_fii'):
            return 'FII_MENSAL'
        
        # Arquivos B3
        elif 'instrumentsconsolidatedfile' in nome_lower:
            return 'B3_INSTRUMENTS'
        elif 'tradeinformationconsolidatedfile' in nome_lower:
            return 'B3_TRADE'
        elif 'tradeinformationconsolidatedafterhoursfile' in nome_lower:
            return 'B3_TRADE_AFTER'
        
        return 'DESCONHECIDO'
    
    def obter_processador_para_tipo(self, tipo_arquivo):
        """Retorna o processador adequado para cada tipo"""
        processadores = {
            'ITR_CVM': 'processar_itr_flexivel.py',
            'FCA_CVM': 'otimizar_carga_transacional.py',
            'IPE_CVM': 'otimizar_carga_transacional.py', 
            'VLMO_CVM': 'otimizar_carga_transacional.py',
            'OFERTA_CVM': 'otimizar_carga_transacional.py',
            'FRE_CVM': 'otimizar_carga_transacional.py',
            'FII_ANUAL': 'processar_generico_csv.py',
            'FII_MENSAL': 'processar_generico_csv.py',
            'B3_INSTRUMENTS': 'rotinas_individuais/carga_b3_TradeInformationConsolidatedFile_sem_emoji.py',
            'B3_TRADE': 'rotinas_individuais/carga_b3_TradeInformationConsolidatedFile_sem_emoji.py',
            'B3_TRADE_AFTER': 'processar_generico_csv.py'
        }
        return processadores.get(tipo_arquivo)
    
    def verificar_se_ja_processado(self, nome_arquivo, tipo_arquivo):
        """Verifica se arquivo já foi processado baseado no tipo"""
        try:
            if tipo_arquivo.startswith('ITR_'):
                # Verificar na tabela genérica
                if FreCiaAbertaGenerico.objects.filter(
                    tipo_arquivo__icontains='ITR',
                    estrutura_original__icontains=nome_arquivo.replace('.csv', '')
                ).exists():
                    return True
            
            # Para outros tipos, assumir não processado por agora
            # (pode ser expandido conforme necessário)
            return False
            
        except Exception as e:
            logger.warning(f"Erro ao verificar status de {nome_arquivo}: {e}")
            return False
    
    def processar_arquivo_com_script(self, nome_arquivo, script_processador):
        """Executa o processamento usando o script adequado"""
        try:
            import subprocess
            import sys
            
            print(f"   🔄 Processando {nome_arquivo} com {script_processador}")
            
            # Caminho completo para o script
            if script_processador.startswith('rotinas_individuais/'):
                script_path = os.path.join(os.getcwd(), script_processador)
            else:
                script_path = os.path.join(os.getcwd(), script_processador)
            
            if not os.path.exists(script_path):
                print(f"   ❌ Script não encontrado: {script_path}")
                return False
            
            # Executar script
            inicio = time.time()
            
            if script_processador == 'processar_itr_flexivel.py':
                # Para ITR, passar nome do arquivo
                resultado = subprocess.run([
                    sys.executable, script_path, nome_arquivo
                ], capture_output=True, text=True, timeout=1800)  # 30 min timeout
            else:
                # Para outros, executar sem parâmetros específicos
                resultado = subprocess.run([
                    sys.executable, script_path
                ], capture_output=True, text=True, timeout=1800)
            
            fim = time.time()
            tempo_total = fim - inicio
            
            if resultado.returncode == 0:
                print(f"   ✅ Processado com sucesso em {tempo_total:.1f}s")
                
                # Extrair estatísticas da saída se possível
                stdout = resultado.stdout
                if 'inseridos:' in stdout.lower():
                    try:
                        # Tentar extrair número de registros inseridos
                        import re
                        match = re.search(r'inseridos:\s*(\d+)', stdout, re.IGNORECASE)
                        if match:
                            registros = int(match.group(1))
                            self.stats_totais['total_registros'] += registros
                    except:
                        pass
                
                return True
            else:
                print(f"   ❌ Erro no processamento: {resultado.stderr[:200]}...")
                return False
                
        except subprocess.TimeoutExpired:
            print(f"   ⏰ Timeout no processamento de {nome_arquivo}")
            return False
        except Exception as e:
            print(f"   ❌ Erro inesperado: {e}")
            return False
    
    def listar_arquivos_por_tipo(self):
        """Lista todos os arquivos organizados por tipo"""
        try:
            arquivos_por_tipo = {}
            
            for arquivo in os.listdir(self.diretorio_base):
                if arquivo.endswith('.csv'):
                    caminho = os.path.join(self.diretorio_base, arquivo)
                    tamanho = os.path.getsize(caminho) / (1024 * 1024)  # MB
                    
                    tipo = self.identificar_tipo_arquivo(arquivo)
                    
                    if tipo not in arquivos_por_tipo:
                        arquivos_por_tipo[tipo] = []
                    
                    arquivos_por_tipo[tipo].append({
                        'nome': arquivo,
                        'tamanho_mb': round(tamanho, 2),
                        'ja_processado': self.verificar_se_ja_processado(arquivo, tipo)
                    })
            
            return arquivos_por_tipo
            
        except Exception as e:
            logger.error(f"Erro ao listar arquivos: {e}")
            return {}
    
    def processar_todos_arquivos(self):
        """Processa todos os arquivos pendentes"""
        print("🎯 PROCESSAMENTO COMPLETO DE TODOS OS ARQUIVOS CVM")
        print("=" * 60)
        
        # Listar arquivos por tipo
        arquivos_por_tipo = self.listar_arquivos_por_tipo()
        
        if not arquivos_por_tipo:
            print("❌ Nenhum arquivo encontrado!")
            return
        
        # Mostrar resumo
        total_arquivos = sum(len(arquivos) for arquivos in arquivos_por_tipo.values())
        print(f"📂 Total de arquivos encontrados: {total_arquivos}")
        
        for tipo, arquivos in arquivos_por_tipo.items():
            pendentes = [a for a in arquivos if not a['ja_processado']]
            tamanho_total = sum(a['tamanho_mb'] for a in pendentes)
            print(f"   📄 {tipo}: {len(pendentes)} pendentes ({tamanho_total:.1f} MB)")
        
        print("\n🚀 Iniciando processamento...")
        
        # Ordem de processamento (menor para maior)
        ordem_processamento = [
            'FCA_CVM', 'VLMO_CVM', 'B3_TRADE_AFTER', 'FII_ANUAL', 'FII_MENSAL',
            'IPE_CVM', 'B3_TRADE', 'ITR_CVM', 'B3_INSTRUMENTS', 'OFERTA_CVM'
        ]
        
        inicio_geral = time.time()
        
        for tipo in ordem_processamento:
            if tipo not in arquivos_por_tipo:
                continue
            
            arquivos = arquivos_por_tipo[tipo]
            pendentes = [a for a in arquivos if not a['ja_processado']]
            
            if not pendentes:
                print(f"\n✅ {tipo}: Todos os arquivos já processados")
                continue
            
            print(f"\n🔄 Processando tipo: {tipo} ({len(pendentes)} arquivos)")
            
            script_processador = self.obter_processador_para_tipo(tipo)
            if not script_processador:
                print(f"   ⚠️ Processador não definido para tipo {tipo}")
                self.stats_totais['arquivos_ignorados'] += len(pendentes)
                continue
            
            # Processar arquivos deste tipo
            for arquivo_info in pendentes:
                nome_arquivo = arquivo_info['nome']
                
                print(f"\n   📁 {nome_arquivo} ({arquivo_info['tamanho_mb']} MB)")
                
                sucesso = self.processar_arquivo_com_script(nome_arquivo, script_processador)
                
                if sucesso:
                    self.stats_totais['arquivos_processados'] += 1
                    if tipo not in self.stats_totais['tipos_processados']:
                        self.stats_totais['tipos_processados'][tipo] = 0
                    self.stats_totais['tipos_processados'][tipo] += 1
                else:
                    self.stats_totais['arquivos_erro'] += 1
                
                self.stats_totais['arquivos_encontrados'] += 1
        
        # Processar tipos restantes não listados na ordem
        for tipo, arquivos in arquivos_por_tipo.items():
            if tipo not in ordem_processamento:
                pendentes = [a for a in arquivos if not a['ja_processado']]
                if pendentes:
                    print(f"\n⚠️ Tipo {tipo} não tem processador definido ({len(pendentes)} arquivos)")
                    self.stats_totais['arquivos_ignorados'] += len(pendentes)
        
        fim_geral = time.time()
        tempo_total = fim_geral - inicio_geral
        
        # Relatório final
        self.gerar_relatorio_final(tempo_total)
    
    def gerar_relatorio_final(self, tempo_total):
        """Gera relatório final"""
        print("\n" + "=" * 60)
        print("🎉 PROCESSAMENTO COMPLETO FINALIZADO")
        print("=" * 60)
        
        print(f"📊 Arquivos encontrados: {self.stats_totais['arquivos_encontrados']}")
        print(f"✅ Arquivos processados: {self.stats_totais['arquivos_processados']}")
        print(f"❌ Arquivos com erro: {self.stats_totais['arquivos_erro']}")
        print(f"⚠️ Arquivos ignorados: {self.stats_totais['arquivos_ignorados']}")
        print(f"📈 Total de registros estimados: {self.stats_totais['total_registros']:,}")
        print(f"⏱️ Tempo total: {tempo_total / 3600:.1f} horas ({tempo_total:.0f}s)")
        
        if self.stats_totais['tipos_processados']:
            print(f"\n📋 Tipos processados:")
            for tipo, quantidade in self.stats_totais['tipos_processados'].items():
                print(f"   ✅ {tipo}: {quantidade} arquivos")
        
        # Taxa de sucesso
        total_tentativas = self.stats_totais['arquivos_processados'] + self.stats_totais['arquivos_erro']
        if total_tentativas > 0:
            taxa = (self.stats_totais['arquivos_processados'] / total_tentativas) * 100
            print(f"\n📈 Taxa de sucesso: {taxa:.1f}%")
        
        print(f"\n📅 Processamento concluído em: {datetime.now().strftime('%d/%m/%Y às %H:%M:%S')}")

def main():
    processador = ProcessadorCompletoArquivos()
    
    print("⚠️ ATENÇÃO: Este script processará TODOS os arquivos pendentes!")
    print("⏱️ Tempo estimado: 3-6 horas dependendo do volume de dados")
    print()
    
    resposta = input("Deseja continuar? (s/N): ").strip().lower()
    if resposta not in ['s', 'sim', 'y', 'yes']:
        print("❌ Processamento cancelado pelo usuário.")
        return
    
    print("\n🚀 Iniciando processamento completo...")
    processador.processar_todos_arquivos()

if __name__ == "__main__":
    main()