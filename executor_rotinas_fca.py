#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Executador de Todas as Rotinas FCA
=================================

Este script executa todas as rotinas FCA de Companhias Abertas em sequência
para processos schedulados automatizados.

Requisitos:
- Executar todas as rotinas FCA em ordem
- Manter logs centralizados
- Registrar tempos de execução
- Tratamento de erros individual por rotina

Autor: Sistema Automatizado
Data: 27/09/2025
"""

import os
import sys
import subprocess
import time
from datetime import datetime

# Configuração do Django
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')

import django
django.setup()

from rotinas_automaticas.models import RegistroExecucao


class ExecutorRotinasFca:
    """Classe para executar todas as rotinas FCA em sequência"""
    
    def __init__(self):
        self.pasta_rotinas = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'rotinas_individuais')
        self.pasta_logs = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'logs')
        self.python_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.venv', 'Scripts', 'python.exe')
        
        # Lista de rotinas FCA na ordem de execução
        self.rotinas_fca = [
            'carga_fca_cia_aberta_auditor.py',
            'carga_fca_cia_aberta_canal_divulgacao.py', 
            'carga_fca_cia_aberta_departamento_acionistas.py',
            'carga_fca_cia_aberta_dri.py',
            'carga_fca_cia_aberta_endereco.py',
            'carga_fca_cia_aberta_escriturador.py',
            'carga_fca_cia_aberta_geral.py',
            'carga_fca_cia_aberta_pais_estrangeiro_negociacao.py',
            'carga_fca_cia_aberta_valor_mobiliario.py'
        ]
        
        self.resultados = []
        self.tempo_total_inicio = None
        self.registro_execucao_principal = None
        
        # Criar pasta de logs se não existir
        os.makedirs(self.pasta_logs, exist_ok=True)
    
    def criar_registro_execucao_principal(self):
        """Cria registro de execução principal para o conjunto de rotinas"""
        try:
            self.registro_execucao_principal = RegistroExecucao.objects.create(
                job_arquivo_processo="executor_rotinas_fca_completo",
                tabela_destino="multiplas_tabelas_fca",
                status_execucao='EXECUTANDO',
                sistema='CVM',
                grupo='EVENTUAL'
            )
            print(f"Registro de execução principal criado - ID: {self.registro_execucao_principal.id}")
        except Exception as e:
            print(f"ERRO ao criar registro de execução principal: {e}")
            self.registro_execucao_principal = None
    
    def atualizar_registro_execucao_principal(self, status, **kwargs):
        """Atualiza registro de execução principal"""
        if not self.registro_execucao_principal:
            return
            
        try:
            self.registro_execucao_principal.status_execucao = status
            
            # Atualizar campos específicos
            for campo, valor in kwargs.items():
                if hasattr(self.registro_execucao_principal, campo):
                    setattr(self.registro_execucao_principal, campo, valor)
            
            # Se for finalização, marcar data/hora
            if status in ['CONCLUIDA', 'ERRO', 'CANCELADO']:
                self.registro_execucao_principal.dia_horario_finalizacao = datetime.now()
            
            self.registro_execucao_principal.save()
            
        except Exception as e:
            print(f"ERRO ao atualizar registro de execução principal: {e}")
    
    def executar_rotina(self, nome_rotina):
        """Executa uma rotina individual"""
        inicio = time.time()
        caminho_rotina = os.path.join(self.pasta_rotinas, nome_rotina)
        
        print(f"\n=== EXECUTANDO: {nome_rotina} ===")
        print(f"Início: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        try:
            # Executar a rotina
            resultado = subprocess.run(
                [self.python_path, caminho_rotina],
                cwd=os.path.dirname(self.pasta_rotinas),
                capture_output=True,
                text=True,
                timeout=1800  # 30 minutos timeout
            )
            
            fim = time.time()
            duracao = fim - inicio
            
            if resultado.returncode == 0:
                status = 'SUCESSO'
                print(f"✓ {nome_rotina} executada com SUCESSO")
                print(f"Tempo de execução: {duracao:.2f} segundos")
                
                # Extrair estatísticas do output se possível
                output = resultado.stdout
                linhas_processadas = 0
                linhas_inseridas = 0
                
                for linha in output.split('\n'):
                    if 'Total processado:' in linha:
                        try:
                            linhas_processadas = int(linha.split(':')[1].strip())
                        except:
                            pass
                    if 'Total inserido:' in linha:
                        try:
                            linhas_inseridas = int(linha.split(':')[1].strip())
                        except:
                            pass
                
            else:
                status = 'ERRO'
                print(f"✗ {nome_rotina} executada com ERRO")
                print(f"Código de saída: {resultado.returncode}")
                print(f"Erro: {resultado.stderr[:500]}")
                linhas_processadas = 0
                linhas_inseridas = 0
            
            self.resultados.append({
                'rotina': nome_rotina,
                'status': status,
                'duracao': duracao,
                'linhas_processadas': linhas_processadas,
                'linhas_inseridas': linhas_inseridas,
                'codigo_saida': resultado.returncode,
                'erro': resultado.stderr if resultado.returncode != 0 else None
            })
            
            return status == 'SUCESSO'
            
        except subprocess.TimeoutExpired:
            fim = time.time()
            duracao = fim - inicio
            print(f"✗ {nome_rotina} TIMEOUT após {duracao:.2f} segundos")
            
            self.resultados.append({
                'rotina': nome_rotina,
                'status': 'TIMEOUT',
                'duracao': duracao,
                'linhas_processadas': 0,
                'linhas_inseridas': 0,
                'codigo_saida': -1,
                'erro': 'Timeout de 30 minutos excedido'
            })
            
            return False
            
        except Exception as e:
            fim = time.time()
            duracao = fim - inicio
            print(f"✗ {nome_rotina} ERRO FATAL: {e}")
            
            self.resultados.append({
                'rotina': nome_rotina,
                'status': 'ERRO_FATAL',
                'duracao': duracao,
                'linhas_processadas': 0,
                'linhas_inseridas': 0,
                'codigo_saida': -1,
                'erro': str(e)
            })
            
            return False
    
    def gerar_relatorio_final(self):
        """Gera relatório final consolidado"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_log = f"executor_rotinas_fca_completo_{timestamp}.log"
        caminho_log = os.path.join(self.pasta_logs, nome_log)
        
        tempo_total = time.time() - self.tempo_total_inicio if self.tempo_total_inicio else 0
        
        sucessos = [r for r in self.resultados if r['status'] == 'SUCESSO']
        erros = [r for r in self.resultados if r['status'] != 'SUCESSO']
        
        total_linhas_processadas = sum(r['linhas_processadas'] for r in self.resultados)
        total_linhas_inseridas = sum(r['linhas_inseridas'] for r in self.resultados)
        
        try:
            with open(caminho_log, 'w', encoding='utf-8') as log_file:
                log_file.write("=== RELATÓRIO CONSOLIDADO - EXECUTOR ROTINAS FCA ===\\n")
                log_file.write(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\\n")
                log_file.write(f"Tempo total de execução: {tempo_total:.2f} segundos\\n")
                log_file.write(f"Sistema: CVM\\n")
                log_file.write(f"Grupo: EVENTUAL\\n\\n")
                
                log_file.write("=== ESTATÍSTICAS GERAIS ===\\n")
                log_file.write(f"Total de rotinas executadas: {len(self.resultados)}\\n")
                log_file.write(f"Sucessos: {len(sucessos)}\\n")
                log_file.write(f"Erros: {len(erros)}\\n")
                log_file.write(f"Total de linhas processadas: {total_linhas_processadas}\\n")
                log_file.write(f"Total de linhas inseridas: {total_linhas_inseridas}\\n\\n")
                
                log_file.write("=== DETALHAMENTO POR ROTINA ===\\n")
                for resultado in self.resultados:
                    log_file.write(f"\\n{resultado['rotina']}:\\n")
                    log_file.write(f"  Status: {resultado['status']}\\n")
                    log_file.write(f"  Duração: {resultado['duracao']:.2f}s\\n")
                    log_file.write(f"  Linhas processadas: {resultado['linhas_processadas']}\\n")
                    log_file.write(f"  Linhas inseridas: {resultado['linhas_inseridas']}\\n")
                    
                    if resultado['erro']:
                        log_file.write(f"  Erro: {resultado['erro'][:200]}...\\n")
                
                if erros:
                    log_file.write("\\n=== ROTINAS COM ERRO ===\\n")
                    for erro in erros:
                        log_file.write(f"{erro['rotina']}: {erro['status']} - {erro['erro'][:100]}...\\n")
                
                log_file.write("\\n=== EXECUÇÃO CONCLUÍDA ===\\n")
                
            print(f"\\nRelatório consolidado gerado: {nome_log}")
            
        except Exception as e:
            print(f"ERRO ao gerar relatório: {e}")
    
    def executar_todas(self):
        """Executa todas as rotinas FCA"""
        print("=== EXECUTOR DE ROTINAS FCA - INÍCIO ===")
        print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Total de rotinas: {len(self.rotinas_fca)}")
        
        self.tempo_total_inicio = time.time()
        self.criar_registro_execucao_principal()
        
        sucessos = 0
        erros = 0
        
        try:
            for rotina in self.rotinas_fca:
                if self.executar_rotina(rotina):
                    sucessos += 1
                else:
                    erros += 1
                    
                # Pequena pausa entre execuções
                time.sleep(2)
            
            tempo_total = time.time() - self.tempo_total_inicio
            
            # Status final
            if erros == 0:
                status_final = 'CONCLUIDA'
                print(f"\\n=== TODAS AS ROTINAS EXECUTADAS COM SUCESSO ===")
            else:
                status_final = 'CONCLUIDA_COM_ERROS'
                print(f"\\n=== EXECUÇÃO CONCLUÍDA COM {erros} ERRO(S) ===")
            
            print(f"Sucessos: {sucessos}")
            print(f"Erros: {erros}")
            print(f"Tempo total: {tempo_total:.2f} segundos")
            
            # Atualizar registro principal
            total_processadas = sum(r['linhas_processadas'] for r in self.resultados)
            total_inseridas = sum(r['linhas_inseridas'] for r in self.resultados)
            
            observacoes = f"Sucessos: {sucessos}, Erros: {erros}, Tempo: {tempo_total:.2f}s"
            
            self.atualizar_registro_execucao_principal(
                status_final,
                linhas_processadas=total_processadas,
                linhas_inseridas=total_inseridas,
                observacoes=observacoes
            )
            
            # Gerar relatório final
            self.gerar_relatorio_final()
            
        except KeyboardInterrupt:
            print("\\nExecutor interrompido pelo usuário")
            self.atualizar_registro_execucao_principal('CANCELADO', observacoes='Interrompido pelo usuário')
        except Exception as e:
            print(f"\\nERRO FATAL no executor: {e}")
            self.atualizar_registro_execucao_principal('ERRO', observacoes=str(e))
        
        print("\\n=== EXECUTOR DE ROTINAS FCA - FIM ===")


def main():
    """Função principal"""
    try:
        executor = ExecutorRotinasFca()
        executor.executar_todas()
    except Exception as e:
        print(f"\\nErro fatal no main: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()