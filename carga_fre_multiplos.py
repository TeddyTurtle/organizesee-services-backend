#!/usr/bin/env python3
"""
Script para carga de múltiplos arquivos FRE (Formulário de Referência) da CVM
Processa automaticamente todos os arquivos FRE encontrados na pasta downloadbruto
"""

import os
import sys
import django
import csv
import json
from datetime import datetime

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from django.db import transaction, connections
from rotinas_automaticas.models import (
    FreCiaAbertaAcaoEntregue, FreCiaAbertaAuditor, FreCiaAbertaCapitalSocial,
    FreCiaAbertaGenerico, RegistroExecucao
)


class CargaFreMultiplos:
    def __init__(self):
        self.pasta_origem = "static/downloadbruto"
        self.pasta_destino = "static/processados"
        self.encoding = 'latin-1'
        self.delimiter = ';'
        self.estatisticas = {
            'arquivos_processados': 0,
            'total_registros': 0,
            'total_novos': 0,
            'total_duplicados': 0,
            'arquivos_erro': []
        }
        
        # Mapeamento de arquivos para modelos específicos
        self.mapeamento_modelos = {
            'fre_cia_aberta_acao_entregue_2025.csv': {
                'modelo': FreCiaAbertaAcaoEntregue,
                'campos': [
                    'cnpj_companhia', 'data_referencia', 'versao', 'id_documento',
                    'nome_companhia', 'data_inicio_exercicio_social', 'data_fim_exercicio_social',
                    'orgao_administracao', 'quantidade_total_membros', 'quantidade_membros_remunerados',
                    'quantidade_acoes', 'preco_medio_ponderado_aquisicao', 'preco_medio_ponderado_mercado',
                    'valor_diferenca_aquisicao_mercado'
                ]
            },
            'fre_cia_aberta_auditor_2025.csv': {
                'modelo': FreCiaAbertaAuditor,
                'campos': [
                    'cnpj_companhia', 'data_referencia', 'versao', 'id_documento',
                    'nome_companhia', 'id_auditor', 'auditor', 'cpf_auditor', 'cnpj_auditor',
                    'codigo_cvm_auditor', 'tipo_origem_auditor', 'data_inicio_contratacao',
                    'data_fim_contratacao', 'data_inicio_prestacao_servico', 'servico_contratado',
                    'remuneracao_auditor', 'justificativa_substituicao', 'razao_apresentada'
                ]
            },
            'fre_cia_aberta_capital_social_2025.csv': {
                'modelo': FreCiaAbertaCapitalSocial,
                'campos': [
                    'cnpj_companhia', 'data_referencia', 'versao', 'id_documento',
                    'nome_companhia', 'id_capital_social', 'tipo_capital', 'data_autorizacao_aprovacao',
                    'valor_capital', 'prazo_integralizacao', 'quantidade_acoes_ordinarias',
                    'quantidade_acoes_preferenciais', 'quantidade_total_acoes'
                ]
            }
        }

    def normalizar_campo(self, valor):
        """Normaliza um campo para ser compatível com o banco"""
        if valor is None or valor == '':
            return None
        
        # Converter para string e remover espaços
        valor_str = str(valor).strip()
        
        # Se for vazio após strip, retornar None
        if not valor_str:
            return None
            
        return valor_str

    def converter_para_float(self, valor):
        """Converte valor para float, tratando diferentes formatos"""
        if valor is None or valor == '' or valor == 'None':
            return None
        
        try:
            # Remover espaços e converter vírgulas para pontos
            valor_str = str(valor).strip().replace(',', '.')
            if valor_str == '' or valor_str.lower() == 'null':
                return None
            return float(valor_str)
        except (ValueError, TypeError):
            return None

    def obter_arquivos_fre(self):
        """Obtém lista de todos os arquivos FRE na pasta de download"""
        if not os.path.exists(self.pasta_origem):
            print(f"❌ Pasta origem não encontrada: {self.pasta_origem}")
            return []
        
        arquivos_fre = []
        for arquivo in os.listdir(self.pasta_origem):
            if arquivo.startswith('fre_cia_aberta_') and arquivo.endswith('.csv'):
                arquivos_fre.append(arquivo)
        
        return sorted(arquivos_fre)

    def processar_arquivo_especifico(self, nome_arquivo):
        """Processa arquivo com modelo específico"""
        config = self.mapeamento_modelos[nome_arquivo]
        modelo = config['modelo']
        campos_esperados = config['campos']
        
        caminho_arquivo = os.path.join(self.pasta_origem, nome_arquivo)
        
        print(f"📋 Processando {nome_arquivo} com modelo específico...")
        
        with open(caminho_arquivo, 'r', encoding=self.encoding) as arquivo_csv:
            leitor = csv.DictReader(arquivo_csv, delimiter=self.delimiter)
            
            # Verificar se os campos do CSV coincidem com os esperados
            campos_csv = [campo.lower().replace(' ', '_') for campo in leitor.fieldnames]
            
            registros_lote = []
            contador_linha = 0
            novos_registros = 0
            duplicados = 0
            
            for linha in leitor:
                contador_linha += 1
                
                try:
                    # Criar dicionário de dados para o modelo
                    dados = {}
                    
                    for i, campo_esperado in enumerate(campos_esperados):
                        if i < len(leitor.fieldnames):
                            campo_csv = leitor.fieldnames[i]
                            valor = linha.get(campo_csv, '')
                            
                            # Aplicar conversão baseada no tipo do campo
                            if campo_esperado in ['quantidade_total_membros', 'quantidade_membros_remunerados',
                                                'quantidade_acoes', 'preco_medio_ponderado_aquisicao',
                                                'preco_medio_ponderado_mercado', 'valor_diferenca_aquisicao_mercado',
                                                'valor_capital', 'quantidade_acoes_ordinarias',
                                                'quantidade_acoes_preferenciais', 'quantidade_total_acoes']:
                                dados[campo_esperado] = self.converter_para_float(valor)
                            else:
                                dados[campo_esperado] = self.normalizar_campo(valor)
                    
                    # Verificar duplicata (usando campos chave)
                    filtro_duplicata = {
                        'cnpj_companhia': dados.get('cnpj_companhia'),
                        'data_referencia': dados.get('data_referencia'),
                        'id_documento': dados.get('id_documento')
                    }
                    
                    # Adicionar campo específico dependendo do modelo
                    if modelo == FreCiaAbertaAuditor:
                        filtro_duplicata['id_auditor'] = dados.get('id_auditor')
                    elif modelo == FreCiaAbertaCapitalSocial:
                        filtro_duplicata['id_capital_social'] = dados.get('id_capital_social')
                    elif modelo == FreCiaAbertaAcaoEntregue:
                        filtro_duplicata['orgao_administracao'] = dados.get('orgao_administracao')
                    
                    # Verificar se já existe
                    if modelo.objects.filter(**{k: v for k, v in filtro_duplicata.items() if v is not None}).exists():
                        duplicados += 1
                        continue
                    
                    registros_lote.append(modelo(**dados))
                    novos_registros += 1
                    
                    # Processar lote a cada 1000 registros
                    if len(registros_lote) >= 1000:
                        modelo.objects.bulk_create(registros_lote, ignore_conflicts=True)
                        registros_lote = []
                
                except Exception as e:
                    print(f"⚠️ Erro na linha {contador_linha}: {e}")
            
            # Processar último lote
            if registros_lote:
                modelo.objects.bulk_create(registros_lote, ignore_conflicts=True)
        
        return {
            'total_linhas': contador_linha,
            'novos_registros': novos_registros,
            'duplicados': duplicados
        }

    def processar_arquivo_generico(self, nome_arquivo):
        """Processa arquivo com modelo genérico"""
        caminho_arquivo = os.path.join(self.pasta_origem, nome_arquivo)
        tipo_arquivo = nome_arquivo.replace('fre_cia_aberta_', '').replace('_2025.csv', '')
        
        print(f"📋 Processando {nome_arquivo} com modelo genérico...")
        
        with open(caminho_arquivo, 'r', encoding=self.encoding) as arquivo_csv:
            leitor = csv.DictReader(arquivo_csv, delimiter=self.delimiter)
            
            # Mapear estrutura do arquivo
            estrutura_original = {
                'campos': leitor.fieldnames,
                'total_campos': len(leitor.fieldnames)
            }
            
            registros_lote = []
            contador_linha = 0
            novos_registros = 0
            duplicados = 0
            
            for linha in leitor:
                contador_linha += 1
                
                try:
                    # Dados básicos
                    dados = {
                        'tipo_arquivo': tipo_arquivo,
                        'estrutura_original': json.dumps(estrutura_original, ensure_ascii=False)
                    }
                    
                    # Mapear campos básicos
                    if 'CNPJ_Companhia' in linha:
                        dados['cnpj_companhia'] = self.normalizar_campo(linha['CNPJ_Companhia'])
                    if 'Data_Referencia' in linha:
                        dados['data_referencia'] = self.normalizar_campo(linha['Data_Referencia'])
                    if 'Versao' in linha:
                        dados['versao'] = self.normalizar_campo(linha['Versao'])
                    if 'ID_Documento' in linha:
                        dados['id_documento'] = self.normalizar_campo(linha['ID_Documento'])
                    if 'Nome_Companhia' in linha:
                        dados['nome_companhia'] = self.normalizar_campo(linha['Nome_Companhia'])
                    
                    # Mapear outros campos para campo_1, campo_2, etc.
                    campos_adicionais = [campo for campo in leitor.fieldnames 
                                       if campo not in ['CNPJ_Companhia', 'Data_Referencia', 'Versao', 
                                                       'ID_Documento', 'Nome_Companhia']]
                    
                    for i, campo in enumerate(campos_adicionais[:20]):  # Máximo 20 campos adicionais
                        valor = linha.get(campo, '')
                        dados[f'campo_{i+1}'] = self.normalizar_campo(valor)
                        
                        # Tentar converter para valor numérico se possível
                        if i < 5:  # Primeiros 5 campos podem ser valores
                            valor_numerico = self.converter_para_float(valor)
                            if valor_numerico is not None:
                                dados[f'valor_{i+1}'] = valor_numerico
                    
                    # Verificar duplicata
                    filtro_duplicata = {
                        'tipo_arquivo': tipo_arquivo,
                        'cnpj_companhia': dados.get('cnpj_companhia'),
                        'data_referencia': dados.get('data_referencia'),
                        'id_documento': dados.get('id_documento')
                    }
                    
                    if FreCiaAbertaGenerico.objects.filter(**{k: v for k, v in filtro_duplicata.items() if v is not None}).exists():
                        duplicados += 1
                        continue
                    
                    registros_lote.append(FreCiaAbertaGenerico(**dados))
                    novos_registros += 1
                    
                    # Processar lote a cada 1000 registros
                    if len(registros_lote) >= 1000:
                        FreCiaAbertaGenerico.objects.bulk_create(registros_lote, ignore_conflicts=True)
                        registros_lote = []
                
                except Exception as e:
                    print(f"⚠️ Erro na linha {contador_linha}: {e}")
            
            # Processar último lote
            if registros_lote:
                FreCiaAbertaGenerico.objects.bulk_create(registros_lote, ignore_conflicts=True)
        
        return {
            'total_linhas': contador_linha,
            'novos_registros': novos_registros,
            'duplicados': duplicados
        }

    def processar_arquivo(self, nome_arquivo):
        """Processa um arquivo FRE específico"""
        inicio = datetime.now()
        
        try:
            if nome_arquivo in self.mapeamento_modelos:
                resultado = self.processar_arquivo_especifico(nome_arquivo)
            else:
                resultado = self.processar_arquivo_generico(nome_arquivo)
            
            # Mover arquivo para pasta processados
            origem = os.path.join(self.pasta_origem, nome_arquivo)
            destino = os.path.join(self.pasta_destino, nome_arquivo)
            
            os.makedirs(self.pasta_destino, exist_ok=True)
            
            if os.path.exists(destino):
                os.remove(destino)
            
            os.rename(origem, destino)
            print(f"📁 Arquivo movido para: {destino}")
            
            # Atualizar estatísticas
            self.estatisticas['arquivos_processados'] += 1
            self.estatisticas['total_registros'] += resultado['total_linhas']
            self.estatisticas['total_novos'] += resultado['novos_registros']
            self.estatisticas['total_duplicados'] += resultado['duplicados']
            
            duracao = (datetime.now() - inicio).total_seconds()
            
            print(f"✅ {nome_arquivo} processado:")
            print(f"   • Linhas: {resultado['total_linhas']}")
            print(f"   • Novos: {resultado['novos_registros']}")
            print(f"   • Duplicados: {resultado['duplicados']}")
            print(f"   • Duração: {duracao:.1f}s")
            
            return True
            
        except Exception as e:
            print(f"❌ Erro ao processar {nome_arquivo}: {e}")
            self.estatisticas['arquivos_erro'].append(nome_arquivo)
            return False

    def executar_carga_completa(self):
        """Executa carga de todos os arquivos FRE encontrados"""
        inicio_geral = datetime.now()
        
        print("=" * 80)
        print("🔄 PROCESSAMENTO MÚLTIPLOS ARQUIVOS FRE")
        print("=" * 80)
        
        # Obter lista de arquivos FRE
        arquivos_fre = self.obter_arquivos_fre()
        
        if not arquivos_fre:
            print("❌ Nenhum arquivo FRE encontrado!")
            return
        
        print(f"📂 Encontrados {len(arquivos_fre)} arquivos FRE:")
        for i, arquivo in enumerate(arquivos_fre, 1):
            tipo = "ESPECÍFICO" if arquivo in self.mapeamento_modelos else "GENÉRICO"
            print(f"   {i:2d}. {arquivo} ({tipo})")
        
        print("\n" + "=" * 80)
        
        # Processar cada arquivo
        for i, nome_arquivo in enumerate(arquivos_fre, 1):
            print(f"\n📦 [{i}/{len(arquivos_fre)}] Processando: {nome_arquivo}")
            print("-" * 60)
            
            sucesso = self.processar_arquivo(nome_arquivo)
            
            if not sucesso:
                print(f"⚠️ Arquivo {nome_arquivo} teve problemas no processamento")
        
        # Registrar execução
        try:
            registro = RegistroExecucao(
                rotina='Carga FRE Múltiplos',
                tipo='CARGA_FRE_MULTIPLOS',
                arquivo_origem=f"{len(arquivos_fre)} arquivos FRE",
                linhas_processadas=self.estatisticas['total_registros'],
                registros_inseridos=self.estatisticas['total_novos'],
                sucesso=len(self.estatisticas['arquivos_erro']) == 0,
                duracao_segundos=(datetime.now() - inicio_geral).total_seconds(),
                observacoes=f"Processados {self.estatisticas['arquivos_processados']} arquivos de {len(arquivos_fre)} encontrados"
            )
            registro.save()
        except Exception as e:
            print(f"⚠️ Erro ao registrar execução: {e}")
        
        # Relatório final
        duracao_total = (datetime.now() - inicio_geral).total_seconds()
        
        print("\n" + "=" * 80)
        print("📊 RELATÓRIO FINAL - CARGA FRE MÚLTIPLOS")
        print("=" * 80)
        print(f"📂 Arquivos encontrados: {len(arquivos_fre)}")
        print(f"✅ Arquivos processados: {self.estatisticas['arquivos_processados']}")
        print(f"❌ Arquivos com erro: {len(self.estatisticas['arquivos_erro'])}")
        print(f"📊 Total de registros processados: {self.estatisticas['total_registros']:,}")
        print(f"🆕 Registros novos inseridos: {self.estatisticas['total_novos']:,}")
        print(f"🔄 Registros duplicados ignorados: {self.estatisticas['total_duplicados']:,}")
        print(f"⏱️ Duração total: {duracao_total:.1f} segundos")
        
        if self.estatisticas['total_registros'] > 0:
            velocidade = self.estatisticas['total_registros'] / duracao_total
            print(f"🚀 Velocidade média: {velocidade:.1f} registros/segundo")
        
        if self.estatisticas['arquivos_erro']:
            print(f"\n❌ Arquivos com erro:")
            for arquivo_erro in self.estatisticas['arquivos_erro']:
                print(f"   • {arquivo_erro}")
        
        print("\n🎉 PROCESSAMENTO DE MÚLTIPLOS FRE CONCLUÍDO!")


def main():
    try:
        carga = CargaFreMultiplos()
        carga.executar_carga_completa()
    except Exception as e:
        print(f"❌ Erro geral no processamento: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()