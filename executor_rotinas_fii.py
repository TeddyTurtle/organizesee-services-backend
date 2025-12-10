#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Executor de Rotinas FII
=====================

Este script executa sequencialmente todas as rotinas de carga FII disponíveis.
Ideal para uso com scheduler (Heroku Scheduler, cron, etc.)

Rotinas FII executadas:
- INF Anual FII Ativo Adquirido
- INF Anual FII Ativo Transação  
- INF Anual FII Complemento
- INF Anual FII Diretor Responsável
- INF Anual FII Prestador Serviço
- INF Anual FII Processo
- INF Anual FII Processo Semelhante
- INF Anual FII Representante Cotista

Autor: Sistema Automatizado
Data: 28/09/2025
"""

import os
import sys
import time
import traceback
from datetime import datetime

# Configuração do Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')

import django
django.setup()

from django.db import connection
from rotinas_automaticas.models import RegistroExecucao

# Importar todas as classes de carga FII
sys.path.append(os.path.join(os.path.dirname(__file__), 'rotinas_individuais'))

try:
    from carga_inf_anual_fii_ativo_adquirido import CargaAtivoAdquirido
    from carga_inf_anual_fii_ativo_transacao import CargaAtivoTransacao  
    from carga_inf_anual_fii_complemento import CargaComplemento
    from carga_inf_anual_fii_diretor_responsavel import CargaDiretorResponsavel
    from carga_inf_anual_fii_prestador_servico import CargaPrestadorServico
    from carga_inf_anual_fii_processo import CargaProcesso
    from carga_inf_anual_fii_processo_semelhante import CargaProcessoSemelhante
    from carga_inf_anual_fii_representante_cotista import CargaRepresentanteCotista
    
    IMPORTACAO_SUCESSO = True
except ImportError as e:
    print(f"AVISO: Erro na importação de algumas rotinas: {e}")
    IMPORTACAO_SUCESSO = False


class ExecutorRotinasFii:
    """Classe para executar todas as rotinas FII sequencialmente"""
    
    def __init__(self):
        self.rotinas_disponiveis = self.descobrir_rotinas()
        self.resultados_execucao = []
        self.inicio_execucao = datetime.now()
        self.registro_principal = None
    
    def descobrir_rotinas(self):
        """Descobre quais rotinas FII estão disponíveis"""
        rotinas = []
        
        if not IMPORTACAO_SUCESSO:
            print("ERRO: Nem todas as rotinas foram importadas com sucesso")
            return rotinas
        
        # Lista das rotinas FII disponíveis
        rotinas_config = [
            {
                'nome': 'INF Anual FII Ativo Adquirido',
                'classe': CargaAtivoAdquirido,
                'padrao_arquivo': 'inf_anual_fii_ativo_adquirido_',
                'prioridade': 1
            },
            {
                'nome': 'INF Anual FII Ativo Transação', 
                'classe': CargaAtivoTransacao,
                'padrao_arquivo': 'inf_anual_fii_ativo_transacao_',
                'prioridade': 2
            },
            {
                'nome': 'INF Anual FII Complemento',
                'classe': CargaComplemento, 
                'padrao_arquivo': 'inf_anual_fii_complemento_',
                'prioridade': 3
            },
            {
                'nome': 'INF Anual FII Diretor Responsável',
                'classe': CargaDiretorResponsavel,
                'padrao_arquivo': 'inf_anual_fii_diretor_responsavel_',
                'prioridade': 4
            },
            {
                'nome': 'INF Anual FII Prestador Serviço',
                'classe': CargaPrestadorServico,
                'padrao_arquivo': 'inf_anual_fii_prestador_servico_',
                'prioridade': 5
            },
            {
                'nome': 'INF Anual FII Processo',
                'classe': CargaProcesso,
                'padrao_arquivo': 'inf_anual_fii_processo_',
                'prioridade': 6
            },
            {
                'nome': 'INF Anual FII Processo Semelhante',
                'classe': CargaProcessoSemelhante,
                'padrao_arquivo': 'inf_anual_fii_processo_semelhante_',
                'prioridade': 7
            },
            {
                'nome': 'INF Anual FII Representante Cotista',
                'classe': CargaRepresentanteCotista,
                'padrao_arquivo': 'inf_anual_fii_representante_cotista_',
                'prioridade': 8
            }
        ]
        
        # Verificar disponibilidade dos arquivos
        pasta_origem = os.path.join(os.path.dirname(__file__), 'static', 'downloadbruto')
        
        for config in rotinas_config:
            # Verificar se existem arquivos para esta rotina
            arquivos_encontrados = []
            if os.path.exists(pasta_origem):
                for arquivo in os.listdir(pasta_origem):
                    if arquivo.startswith(config['padrao_arquivo']) and arquivo.endswith('.csv'):
                        arquivos_encontrados.append(arquivo)
            
            config['arquivos_disponiveis'] = len(arquivos_encontrados)
            config['arquivos'] = arquivos_encontrados
            rotinas.append(config)
        
        return sorted(rotinas, key=lambda x: x['prioridade'])
    
    def criar_registro_principal(self):
        """Cria registro principal de execução"""
        try:
            self.registro_principal = RegistroExecucao.objects.create(
                job_arquivo_processo="executor_rotinas_fii_completo",
                tabela_destino="multiplas_tabelas_fii",
                status_execucao='EXECUTANDO',
                sistema='CVM',
                grupo='EVENTUAL',
                observacoes=f"Executando {len(self.rotinas_disponiveis)} rotinas FII"
            )
            print(f"Registro principal criado - ID: {self.registro_principal.id}")
        except Exception as e:
            print(f"ERRO ao criar registro principal: {e}")
            self.registro_principal = None
    
    def atualizar_registro_principal(self, status, **kwargs):
        """Atualiza registro principal"""
        if not self.registro_principal:
            return
        
        try:
            self.registro_principal.status_execucao = status
            
            for campo, valor in kwargs.items():
                if hasattr(self.registro_principal, campo):
                    setattr(self.registro_principal, campo, valor)
            
            if status in ['CONCLUIDA', 'ERRO']:
                self.registro_principal.dia_horario_finalizacao = datetime.now()
            
            self.registro_principal.save()
            
        except Exception as e:
            print(f"ERRO ao atualizar registro principal: {e}")
    
    def executar_rotina(self, config_rotina):
        """Executa uma rotina específica"""
        nome_rotina = config_rotina['nome']
        print(f"\n--- EXECUTANDO: {nome_rotina} ---")
        
        if config_rotina['arquivos_disponiveis'] == 0:
            print(f"   AVISO: Nenhum arquivo disponível para {nome_rotina}")
            return {
                'rotina': nome_rotina,
                'status': 'SEM_ARQUIVOS',
                'tempo_execucao': 0,
                'arquivos_processados': 0,
                'registros_inseridos': 0,
                'erro': None
            }
        
        inicio_rotina = time.time()
        
        try:
            # Instanciar a classe da rotina
            instancia_carga = config_rotina['classe']()
            
            # Executar a carga
            instancia_carga.executar_carga()
            
            # Calcular estatísticas
            tempo_execucao = time.time() - inicio_rotina
            
            resultado = {
                'rotina': nome_rotina,
                'status': 'SUCESSO',
                'tempo_execucao': round(tempo_execucao, 2),
                'arquivos_processados': len(instancia_carga.arquivos_processados),
                'registros_inseridos': instancia_carga.total_linhas_inseridas,
                'registros_rejeitados': instancia_carga.total_linhas_rejeitadas,
                'erro': None
            }
            
            print(f"   ✓ Sucesso - {resultado['arquivos_processados']} arquivo(s), {resultado['registros_inseridos']} registro(s)")
            return resultado
            
        except Exception as e:
            tempo_execucao = time.time() - inicio_rotina
            print(f"   ✗ ERRO: {e}")
            traceback.print_exc()
            
            return {
                'rotina': nome_rotina,
                'status': 'ERRO',
                'tempo_execucao': round(tempo_execucao, 2),
                'arquivos_processados': 0,
                'registros_inseridos': 0,
                'erro': str(e)
            }
    
    def gerar_relatorio_final(self):
        """Gera relatório final da execução"""
        print("\n" + "="*80)
        print("RELATÓRIO FINAL - EXECUTOR ROTINAS FII")
        print("="*80)
        
        tempo_total = (datetime.now() - self.inicio_execucao).total_seconds()
        print(f"Tempo total de execução: {tempo_total:.2f} segundos")
        print(f"Início: {self.inicio_execucao.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Fim: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Estatísticas por status
        status_count = {}
        total_arquivos = 0
        total_registros = 0
        total_rejeitados = 0
        
        print(f"\nRESULTADOS POR ROTINA:")
        print("-" * 80)
        
        for resultado in self.resultados_execucao:
            status = resultado['status']
            status_count[status] = status_count.get(status, 0) + 1
            total_arquivos += resultado['arquivos_processados']
            total_registros += resultado['registros_inseridos']
            total_rejeitados += resultado.get('registros_rejeitados', 0)
            
            status_symbol = "✓" if status == "SUCESSO" else "⚠" if status == "SEM_ARQUIVOS" else "✗"
            
            print(f"{status_symbol} {resultado['rotina']:<45} | "
                  f"Status: {status:<12} | "
                  f"Tempo: {resultado['tempo_execucao']:>6.2f}s | "
                  f"Arqs: {resultado['arquivos_processados']:>3} | "
                  f"Regs: {resultado['registros_inseridos']:>6}")
        
        print(f"\nRESUMO GERAL:")
        print("-" * 40)
        print(f"Total de rotinas executadas: {len(self.resultados_execucao)}")
        print(f"Sucessos: {status_count.get('SUCESSO', 0)}")
        print(f"Sem arquivos: {status_count.get('SEM_ARQUIVOS', 0)}")
        print(f"Erros: {status_count.get('ERRO', 0)}")
        print(f"Total de arquivos processados: {total_arquivos}")
        print(f"Total de registros inseridos: {total_registros}")
        print(f"Total de registros rejeitados: {total_rejeitados}")
        
        # Mostrar erros se houver
        erros = [r for r in self.resultados_execucao if r['status'] == 'ERRO']
        if erros:
            print(f"\nERROS ENCONTRADOS:")
            print("-" * 40)
            for erro in erros:
                print(f"- {erro['rotina']}: {erro['erro']}")
        
        print("\n" + "="*80)
    
    def executar_todas_rotinas(self):
        """Executa todas as rotinas FII disponíveis"""
        print("=== EXECUTOR DE ROTINAS FII ===")
        print(f"Data/Hora: {self.inicio_execucao.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Rotinas descobertas: {len(self.rotinas_disponiveis)}")
        
        # Criar registro principal
        self.criar_registro_principal()
        
        # Mostrar rotinas disponíveis
        print("\nROTINAS DISPONÍVEIS:")
        print("-" * 60)
        for rotina in self.rotinas_disponiveis:
            print(f"- {rotina['nome']:<45} | Arquivos: {rotina['arquivos_disponiveis']:>2}")
        
        try:
            # Executar cada rotina
            for config_rotina in self.rotinas_disponiveis:
                resultado = self.executar_rotina(config_rotina)
                self.resultados_execucao.append(resultado)
                
                # Pausa entre execuções (para não sobrecarregar)
                time.sleep(1)
            
            # Gerar relatório final
            self.gerar_relatorio_final()
            
            # Atualizar registro principal
            total_sucesso = len([r for r in self.resultados_execucao if r['status'] == 'SUCESSO'])
            total_erros = len([r for r in self.resultados_execucao if r['status'] == 'ERRO'])
            
            if total_erros == 0:
                status_final = 'CONCLUIDA'
                observacoes = f"Todas as {total_sucesso} rotinas executadas com sucesso"
            else:
                status_final = 'CONCLUIDA_COM_ERROS' if total_sucesso > 0 else 'ERRO'
                observacoes = f"{total_sucesso} sucessos, {total_erros} erros"
            
            self.atualizar_registro_principal(
                status_final,
                observacoes=observacoes,
                linhas_inseridas=sum(r['registros_inseridos'] for r in self.resultados_execucao)
            )
            
        except Exception as e:
            print(f"\nERRO CRÍTICO no executor: {e}")
            traceback.print_exc()
            self.atualizar_registro_principal('ERRO', observacoes=f"Erro crítico: {str(e)}")
        
        print("\\n=== EXECUÇÃO FINALIZADA ===")


def main():
    """Função principal"""
    try:
        executor = ExecutorRotinasFii()
        executor.executar_todas_rotinas()
    except KeyboardInterrupt:
        print("\\nProcesso interrompido pelo usuário")
    except Exception as e:
        print(f"\\nErro fatal: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    main()