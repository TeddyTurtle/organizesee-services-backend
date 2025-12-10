#!/usr/bin/env python
"""
Sistema de Gerenciamento de Arquivos e Logs
============================================

Padroniza a movimentação de arquivos e criação de logs para todos os processadores.
"""

import os
import shutil
import time
from datetime import datetime
from pathlib import Path
import logging

class GerenciadorArquivos:
    """Classe para gerenciar arquivos processados e logs de forma padronizada"""
    
    def __init__(self, base_path: str = None):
        self.base_path = base_path or r"c:\Desenvolvendo\servicos_organizesee\static"
        self.pasta_download = os.path.join(self.base_path, "downloadbruto")
        self.pasta_processados = os.path.join(self.base_path, "processados")
        self.pasta_logs = os.path.join(self.base_path, "logs")
        
        # Garantir que as pastas existem
        self._criar_estrutura_pastas()
        
        # Logger específico
        self.logger = logging.getLogger('gerenciador_arquivos')
        
    def _criar_estrutura_pastas(self):
        """Cria a estrutura de pastas necessária"""
        for pasta in [self.pasta_download, self.pasta_processados, self.pasta_logs]:
            os.makedirs(pasta, exist_ok=True)
    
    def mover_arquivo_processado(self, nome_arquivo: str, detalhes_processamento: dict = None) -> dict:
        """
        Move arquivo da pasta download para processados com timestamp
        
        Args:
            nome_arquivo: Nome do arquivo original
            detalhes_processamento: Detalhes do processamento (registros, tempo, etc.)
        
        Returns:
            dict: Resultado da operação
        """
        try:
            # Caminhos
            origem = os.path.join(self.pasta_download, nome_arquivo)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nome_final = f"{timestamp}_{nome_arquivo}"
            destino = os.path.join(self.pasta_processados, nome_final)
            
            if not os.path.exists(origem):
                return {
                    'sucesso': False,
                    'erro': f'Arquivo origem não encontrado: {origem}',
                    'arquivo_origem': nome_arquivo
                }
            
            # Mover arquivo
            shutil.move(origem, destino)
            
            # Criar log de processamento
            if detalhes_processamento:
                self._criar_log_processamento(nome_arquivo, nome_final, detalhes_processamento)
            
            resultado = {
                'sucesso': True,
                'arquivo_origem': nome_arquivo,
                'arquivo_destino': nome_final,
                'caminho_completo': destino,
                'timestamp': timestamp,
                'tamanho_mb': round(os.path.getsize(destino) / (1024 * 1024), 2)
            }
            
            print(f"✅ Arquivo movido: {nome_arquivo} → {nome_final}")
            return resultado
            
        except Exception as e:
            erro = {
                'sucesso': False,
                'erro': str(e),
                'arquivo_origem': nome_arquivo
            }
            print(f"❌ Erro ao mover arquivo {nome_arquivo}: {e}")
            return erro
    
    def _criar_log_processamento(self, arquivo_original: str, arquivo_final: str, detalhes: dict):
        """Cria log detalhado do processamento"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nome_log = f"processamento_{arquivo_original.replace('.csv', '')}_{timestamp}.log"
            caminho_log = os.path.join(self.pasta_logs, nome_log)
            
            with open(caminho_log, 'w', encoding='utf-8') as f:
                f.write("=" * 80 + "\n")
                f.write(f"LOG DE PROCESSAMENTO - {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
                f.write("=" * 80 + "\n\n")
                
                f.write(f"📁 Arquivo Original: {arquivo_original}\n")
                f.write(f"📁 Arquivo Final: {arquivo_final}\n")
                f.write(f"⏰ Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n")
                
                f.write("📊 ESTATÍSTICAS DO PROCESSAMENTO:\n")
                f.write("-" * 40 + "\n")
                
                for chave, valor in detalhes.items():
                    if isinstance(valor, (int, float)):
                        if 'tempo' in chave.lower() or 'duracao' in chave.lower():
                            f.write(f"⏱️ {chave.replace('_', ' ').title()}: {valor:.2f}s\n")
                        else:
                            f.write(f"📈 {chave.replace('_', ' ').title()}: {valor:,}\n")
                    else:
                        f.write(f"ℹ️ {chave.replace('_', ' ').title()}: {valor}\n")
                
                f.write("\n" + "=" * 80 + "\n")
                f.write("Processamento concluído com sucesso!\n")
                f.write("=" * 80 + "\n")
            
            print(f"📝 Log criado: {nome_log}")
            
        except Exception as e:
            print(f"⚠️ Erro ao criar log: {e}")
    
    def criar_marcador_processamento(self, nome_arquivo: str, tipo_processamento: str = "PROCESSADO") -> str:
        """
        Cria arquivo marcador para indicar que arquivo foi processado
        
        Args:
            nome_arquivo: Nome do arquivo processado
            tipo_processamento: Tipo de processamento realizado
        
        Returns:
            str: Caminho do arquivo marcador criado
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = nome_arquivo.replace('.csv', '')
            nome_marcador = f"{base_name}_{timestamp}.{tipo_processamento.lower()}"
            caminho_marcador = os.path.join(self.pasta_processados, nome_marcador)
            
            with open(caminho_marcador, 'w', encoding='utf-8') as f:
                f.write(f"Arquivo: {nome_arquivo}\n")
                f.write(f"Status: {tipo_processamento}\n")
                f.write(f"Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
                f.write(f"Timestamp: {timestamp}\n")
            
            print(f"🏷️ Marcador criado: {nome_marcador}")
            return caminho_marcador
            
        except Exception as e:
            print(f"❌ Erro ao criar marcador: {e}")
            return ""
    
    def verificar_arquivo_ja_processado(self, nome_arquivo: str) -> bool:
        """
        Verifica se arquivo já foi processado baseado em marcadores
        
        Args:
            nome_arquivo: Nome do arquivo a verificar
        
        Returns:
            bool: True se já foi processado
        """
        try:
            base_name = nome_arquivo.replace('.csv', '')
            
            # Procurar por marcadores ou arquivos processados
            for arquivo in os.listdir(self.pasta_processados):
                if base_name in arquivo and (arquivo.endswith('.processado') or 
                                           arquivo.endswith('.carregado') or
                                           arquivo.startswith('20') and nome_arquivo in arquivo):
                    return True
            
            return False
            
        except Exception as e:
            print(f"⚠️ Erro ao verificar status: {e}")
            return False
    
    def listar_arquivos_pendentes(self) -> list:
        """
        Lista arquivos na pasta download que ainda não foram processados
        
        Returns:
            list: Lista de arquivos pendentes
        """
        try:
            arquivos_pendentes = []
            
            if not os.path.exists(self.pasta_download):
                return arquivos_pendentes
            
            for arquivo in os.listdir(self.pasta_download):
                if arquivo.endswith('.csv'):
                    if not self.verificar_arquivo_ja_processado(arquivo):
                        caminho = os.path.join(self.pasta_download, arquivo)
                        tamanho = os.path.getsize(caminho) / (1024 * 1024)  # MB
                        
                        arquivos_pendentes.append({
                            'nome': arquivo,
                            'tamanho_mb': round(tamanho, 2),
                            'caminho': caminho
                        })
            
            return sorted(arquivos_pendentes, key=lambda x: x['tamanho_mb'])
            
        except Exception as e:
            print(f"❌ Erro ao listar pendentes: {e}")
            return []
    
    def limpar_logs_antigos(self, dias_manter: int = 30):
        """
        Remove logs mais antigos que X dias
        
        Args:
            dias_manter: Número de dias para manter os logs
        """
        try:
            limite = time.time() - (dias_manter * 24 * 60 * 60)
            removidos = 0
            
            for arquivo in os.listdir(self.pasta_logs):
                caminho = os.path.join(self.pasta_logs, arquivo)
                if os.path.isfile(caminho) and os.path.getmtime(caminho) < limite:
                    os.remove(caminho)
                    removidos += 1
            
            if removidos > 0:
                print(f"🗑️ Removidos {removidos} logs antigos (>{dias_manter} dias)")
            
        except Exception as e:
            print(f"⚠️ Erro na limpeza de logs: {e}")
    
    def gerar_relatorio_status(self) -> dict:
        """
        Gera relatório completo do status dos arquivos
        
        Returns:
            dict: Relatório detalhado
        """
        try:
            # Contar arquivos
            arquivos_download = len([f for f in os.listdir(self.pasta_download) if f.endswith('.csv')])
            arquivos_processados = len([f for f in os.listdir(self.pasta_processados) if f.endswith('.csv')])
            marcadores = len([f for f in os.listdir(self.pasta_processados) 
                            if f.endswith(('.processado', '.carregado'))])
            logs_total = len([f for f in os.listdir(self.pasta_logs) if f.endswith('.log')])
            
            # Tamanhos das pastas
            tamanho_download = sum(os.path.getsize(os.path.join(self.pasta_download, f)) 
                                 for f in os.listdir(self.pasta_download) 
                                 if os.path.isfile(os.path.join(self.pasta_download, f)))
            
            tamanho_processados = sum(os.path.getsize(os.path.join(self.pasta_processados, f)) 
                                    for f in os.listdir(self.pasta_processados) 
                                    if os.path.isfile(os.path.join(self.pasta_processados, f)))
            
            relatorio = {
                'timestamp': datetime.now().strftime('%d/%m/%Y %H:%M:%S'),
                'pastas': {
                    'download': self.pasta_download,
                    'processados': self.pasta_processados,
                    'logs': self.pasta_logs
                },
                'estatisticas': {
                    'arquivos_download': arquivos_download,
                    'arquivos_processados': arquivos_processados,
                    'marcadores_processamento': marcadores,
                    'logs_total': logs_total,
                    'tamanho_download_mb': round(tamanho_download / (1024 * 1024), 2),
                    'tamanho_processados_mb': round(tamanho_processados / (1024 * 1024), 2)
                },
                'arquivos_pendentes': self.listar_arquivos_pendentes()
            }
            
            return relatorio
            
        except Exception as e:
            return {
                'erro': str(e),
                'timestamp': datetime.now().strftime('%d/%m/%Y %H:%M:%S')
            }

def demonstrar_uso():
    """Demonstra o uso da classe GerenciadorArquivos"""
    gerenciador = GerenciadorArquivos()
    
    print("🔍 DEMONSTRAÇÃO DO SISTEMA DE GERENCIAMENTO")
    print("=" * 60)
    
    # Gerar relatório
    relatorio = gerenciador.gerar_relatorio_status()
    
    print(f"📊 RELATÓRIO DE STATUS - {relatorio['timestamp']}")
    print("-" * 60)
    print(f"📁 Arquivos em download: {relatorio['estatisticas']['arquivos_download']}")
    print(f"✅ Arquivos processados: {relatorio['estatisticas']['arquivos_processados']}")
    print(f"🏷️ Marcadores: {relatorio['estatisticas']['marcadores_processamento']}")
    print(f"📝 Logs: {relatorio['estatisticas']['logs_total']}")
    print(f"💾 Tamanho download: {relatorio['estatisticas']['tamanho_download_mb']} MB")
    print(f"💾 Tamanho processados: {relatorio['estatisticas']['tamanho_processados_mb']} MB")
    
    print(f"\n📋 ARQUIVOS PENDENTES: {len(relatorio['arquivos_pendentes'])}")
    for arquivo in relatorio['arquivos_pendentes'][:10]:  # Mostrar apenas os primeiros 10
        print(f"   📄 {arquivo['nome']} ({arquivo['tamanho_mb']} MB)")
    
    if len(relatorio['arquivos_pendentes']) > 10:
        print(f"   ... e mais {len(relatorio['arquivos_pendentes']) - 10} arquivos")

if __name__ == "__main__":
    demonstrar_uso()