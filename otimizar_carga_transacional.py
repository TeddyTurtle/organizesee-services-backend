#!/usr/bin/env python
"""
Sistema otimizado de carga com transações e streaming
Resolve problemas de performance e permite falha de linhas individuais
"""
import os
import sys
import django
import csv
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import List, Dict, Any, Generator, Tuple

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicos.settings')
django.setup()

from django.db import transaction, connection
from django.db.utils import IntegrityError, DataError
from rotinas_automaticas.models import *

class ProcessadorCSVOtimizado:
    """Processador CSV com streaming e transações otimizadas"""
    
    def __init__(self, batch_size: int = 500, max_errors: int = 100):
        self.batch_size = batch_size
        self.max_errors = max_errors
        self.estatisticas = {
            'linhas_processadas': 0,
            'linhas_inseridas': 0,
            'linhas_com_erro': 0,
            'tempo_inicio': None,
            'tempo_fim': None,
            'arquivos_processados': 0,
            'erros_detalhados': []
        }
    
    def stream_csv_reader(self, filepath: str, encoding: str = 'latin-1') -> Generator[Dict[str, str], None, None]:
        """Lê CSV em streaming para evitar carregar tudo na memória"""
        try:
            with open(filepath, 'r', encoding=encoding, newline='') as arquivo:
                reader = csv.DictReader(arquivo, delimiter=';')
                for linha_num, linha in enumerate(reader, start=2):  # Linha 1 é header
                    yield linha_num, linha
        except Exception as e:
            print(f"ERRO ao abrir arquivo {filepath}: {e}")
            return
    
    def processar_linha_fre_generica(self, linha: Dict[str, str]) -> FreCiaAbertaGenerico:
        """Processa uma linha FRE para modelo genérico"""
        dados = {}
        
        # Campos básicos sempre presentes
        campos_basicos = [
            'CNPJ_CIA', 'DT_REFER', 'VERSAO', 'DENOM_CIA', 'CD_CVM',
            'CATEG_REG', 'DT_REG', 'DT_CONST', 'DT_CANCEL', 'MOTIVO_CANCEL',
            'SIT', 'DT_INI_SIT', 'CD_SETOR_ATIV', 'SETOR_ATIV', 'TPMERC',
            'CATEG_REG_NICE', 'DT_INI_CATEG', 'SIT_EMISSOR', 'DT_INI_SIT_EMISSOR',
            'CONTROLE_ACIONARIO', 'TP_ENDER', 'LOGRADOURO', 'COMPL',
            'BAIRRO', 'MUNIC', 'UF', 'PAIS', 'CEP', 'DDD_TEL', 'TEL',
            'DDD_FAX', 'FAX', 'EMAIL', 'TP_RESP', 'RESP', 'DT_INI_RESP',
            'LOGRADOURO_RESP', 'COMPL_RESP', 'BAIRRO_RESP', 'MUNIC_RESP',
            'UF_RESP', 'PAIS_RESP', 'CEP_RESP', 'DDD_TEL_RESP', 'TEL_RESP',
            'DDD_FAX_RESP', 'FAX_RESP', 'EMAIL_RESP', 'CNPJ_AUDITOR',
            'AUDITOR'
        ]
        
        # Processar campos básicos
        for campo in campos_basicos:
            valor = linha.get(campo, '').strip()
            if valor and valor != 'null':
                dados[campo] = valor
        
        # Processar campos extras (dinâmicos)
        campos_extras = {}
        for key, value in linha.items():
            if key not in campos_basicos and value and value.strip() != '' and value.strip() != 'null':
                campos_extras[key] = value.strip()
        
        if campos_extras:
            dados['campos_extras'] = str(campos_extras)
        
        return FreCiaAbertaGenerico(**dados)
    
    def processar_linha_fre_especifica(self, linha: Dict[str, str], tipo_arquivo: str) -> Any:
        """Processa linha para modelos específicos FRE, IPE e Ofertas"""
        try:
            if tipo_arquivo == 'fre_cia_aberta':
                return FreCiaAberta(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    categ_reg=linha.get('CATEG_REG', '').strip() or None,
                    dt_reg=linha.get('DT_REG', '').strip() or None,
                    dt_const=linha.get('DT_CONST', '').strip() or None,
                    dt_cancel=linha.get('DT_CANCEL', '').strip() or None,
                    motivo_cancel=linha.get('MOTIVO_CANCEL', '').strip() or None,
                    sit=linha.get('SIT', '').strip() or None,
                    dt_ini_sit=linha.get('DT_INI_SIT', '').strip() or None,
                    cd_setor_ativ=self.safe_int(linha.get('CD_SETOR_ATIV')),
                    setor_ativ=linha.get('SETOR_ATIV', '').strip() or None
                )
            elif tipo_arquivo == 'fre_cia_aberta_acao_entregue':
                return FreCiaAbertaAcaoEntregue(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    isin=linha.get('ISIN', '').strip() or None,
                    cd_acao=linha.get('CD_ACAO', '').strip() or None,
                    especie_acao=linha.get('ESPECIE_ACAO', '').strip() or None,
                    classe_acao_pref=linha.get('CLASSE_ACAO_PREF', '').strip() or None,
                    dt_entrega_acao=linha.get('DT_ENTREGA_ACAO', '').strip() or None,
                    qtd_acao_entregue=self.safe_decimal(linha.get('QTD_ACAO_ENTREGUE'))
                )
            elif tipo_arquivo == 'fre_cia_aberta_auditor':
                return FreCiaAbertaAuditor(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    cnpj_auditor=linha.get('CNPJ_AUDITOR', '').strip() or None,
                    auditor=linha.get('AUDITOR', '').strip() or None,
                    dt_ini_aud=linha.get('DT_INI_AUD', '').strip() or None,
                    dt_fim_aud=linha.get('DT_FIM_AUD', '').strip() or None,
                    tp_auditor=linha.get('TP_AUDITOR', '').strip() or None
                )
            elif tipo_arquivo == 'fre_cia_aberta_capital_social':
                return FreCiaAbertaCapitalSocial(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    dt_deliberacao=linha.get('DT_DELIBERACAO', '').strip() or None,
                    vl_cap_social_deliberado=self.safe_decimal(linha.get('VL_CAP_SOCIAL_DELIBERADO')),
                    vl_cap_social_integralizado=self.safe_decimal(linha.get('VL_CAP_SOCIAL_INTEGRALIZADO')),
                    vl_cap_social_aumento=self.safe_decimal(linha.get('VL_CAP_SOCIAL_AUMENTO')),
                    tp_aumento_cap_social=linha.get('TP_AUMENTO_CAP_SOCIAL', '').strip() or None,
                    origem_recurso=linha.get('ORIGEM_RECURSO', '').strip() or None,
                    moeda_cap_social=linha.get('MOEDA_CAP_SOCIAL', '').strip() or None
                )
            elif tipo_arquivo == 'ipe':
                return IpeCiaAberta(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    categ_reg=linha.get('CATEG_REG', '').strip() or None,
                    dt_reg=linha.get('DT_REG', '').strip() or None,
                    dt_const=linha.get('DT_CONST', '').strip() or None,
                    dt_cancel=linha.get('DT_CANCEL', '').strip() or None,
                    motivo_cancel=linha.get('MOTIVO_CANCEL', '').strip() or None,
                    sit=linha.get('SIT', '').strip() or None,
                    dt_ini_sit=linha.get('DT_INI_SIT', '').strip() or None,
                    cd_setor_ativ=self.safe_int(linha.get('CD_SETOR_ATIV')),
                    setor_ativ=linha.get('SETOR_ATIV', '').strip() or None,
                    tpmerc=linha.get('TPMERC', '').strip() or None,
                    categ_reg_nice=linha.get('CATEG_REG_NICE', '').strip() or None,
                    dt_ini_categ=linha.get('DT_INI_CATEG', '').strip() or None,
                    sit_emissor=linha.get('SIT_EMISSOR', '').strip() or None,
                    dt_ini_sit_emissor=linha.get('DT_INI_SIT_EMISSOR', '').strip() or None,
                    controle_acionario=linha.get('CONTROLE_ACIONARIO', '').strip() or None,
                    tp_ender=linha.get('TP_ENDER', '').strip() or None,
                    logradouro=linha.get('LOGRADOURO', '').strip() or None,
                    compl=linha.get('COMPL', '').strip() or None,
                    bairro=linha.get('BAIRRO', '').strip() or None,
                    munic=linha.get('MUNIC', '').strip() or None,
                    uf=linha.get('UF', '').strip() or None,
                    pais=linha.get('PAIS', '').strip() or None,
                    cep=linha.get('CEP', '').strip() or None,
                    ddd_tel=linha.get('DDD_TEL', '').strip() or None,
                    tel=linha.get('TEL', '').strip() or None,
                    ddd_fax=linha.get('DDD_FAX', '').strip() or None,
                    fax=linha.get('FAX', '').strip() or None,
                    email=linha.get('EMAIL', '').strip() or None,
                    tp_resp=linha.get('TP_RESP', '').strip() or None,
                    resp=linha.get('RESP', '').strip() or None,
                    dt_ini_resp=linha.get('DT_INI_RESP', '').strip() or None,
                    logradouro_resp=linha.get('LOGRADOURO_RESP', '').strip() or None,
                    compl_resp=linha.get('COMPL_RESP', '').strip() or None,
                    bairro_resp=linha.get('BAIRRO_RESP', '').strip() or None,
                    munic_resp=linha.get('MUNIC_RESP', '').strip() or None,
                    uf_resp=linha.get('UF_RESP', '').strip() or None,
                    pais_resp=linha.get('PAIS_RESP', '').strip() or None,
                    cep_resp=linha.get('CEP_RESP', '').strip() or None,
                    ddd_tel_resp=linha.get('DDD_TEL_RESP', '').strip() or None,
                    tel_resp=linha.get('TEL_RESP', '').strip() or None,
                    ddd_fax_resp=linha.get('DDD_FAX_RESP', '').strip() or None,
                    fax_resp=linha.get('FAX_RESP', '').strip() or None,
                    email_resp=linha.get('EMAIL_RESP', '').strip() or None,
                    cnpj_auditor=linha.get('CNPJ_AUDITOR', '').strip() or None,
                    auditor=linha.get('AUDITOR', '').strip() or None
                )
            elif tipo_arquivo == 'oferta_distribuicao':
                return OfertaDistribuicao(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    tp_oferta=linha.get('TP_OFERTA', '').strip() or None,
                    dt_autorizacao=linha.get('DT_AUTORIZACAO', '').strip() or None,
                    dt_inicio_distribuicao=linha.get('DT_INICIO_DISTRIBUICAO', '').strip() or None,
                    dt_fim_distribuicao=linha.get('DT_FIM_DISTRIBUICAO', '').strip() or None,
                    valor_oferta=self.safe_decimal(linha.get('VALOR_OFERTA')),
                    qtd_total_valores_mobiliarios=self.safe_decimal(linha.get('QTD_TOTAL_VALORES_MOBILIARIOS')),
                    preco_unitario=self.safe_decimal(linha.get('PRECO_UNITARIO')),
                    sit_oferta=linha.get('SIT_OFERTA', '').strip() or None,
                    observacoes=linha.get('OBSERVACOES', '').strip() or None
                )
            elif tipo_arquivo == 'oferta_resolucao_160':
                return OfertaResolucao160(
                    cnpj_cia=linha.get('CNPJ_CIA', '').strip() or None,
                    dt_refer=linha.get('DT_REFER', '').strip() or None,
                    versao=self.safe_int(linha.get('VERSAO')),
                    denom_cia=linha.get('DENOM_CIA', '').strip() or None,
                    cd_cvm=self.safe_int(linha.get('CD_CVM')),
                    tp_oferta=linha.get('TP_OFERTA', '').strip() or None,
                    dt_protocolo=linha.get('DT_PROTOCOLO', '').strip() or None,
                    dt_inicio_oferta=linha.get('DT_INICIO_OFERTA', '').strip() or None,
                    dt_fim_oferta=linha.get('DT_FIM_OFERTA', '').strip() or None,
                    valor_maximo_oferta=self.safe_decimal(linha.get('VALOR_MAXIMO_OFERTA')),
                    qtd_valores_mobiliarios=self.safe_decimal(linha.get('QTD_VALORES_MOBILIARIOS')),
                    preco_maximo_unitario=self.safe_decimal(linha.get('PRECO_MAXIMO_UNITARIO')),
                    sit_protocolo=linha.get('SIT_PROTOCOLO', '').strip() or None,
                    observacoes=linha.get('OBSERVACOES', '').strip() or None
                )
            else:
                return None
        except Exception as e:
            print(f"Erro ao processar linha específica: {e}")
            return None
    
    def safe_int(self, valor: str) -> int:
        """Converte string para int de forma segura"""
        if not valor or valor.strip() == '' or valor.strip().lower() == 'null':
            return None
        try:
            return int(float(valor.strip()))
        except (ValueError, TypeError):
            return None
    
    def safe_decimal(self, valor: str) -> Decimal:
        """Converte string para Decimal de forma segura"""
        if not valor or valor.strip() == '' or valor.strip().lower() == 'null':
            return None
        try:
            return Decimal(valor.strip().replace(',', '.'))
        except (InvalidOperation, ValueError, TypeError):
            return None
    
    def processar_arquivo_com_transacao(self, filepath: str, modelo_class, tipo_processamento: str = 'generico') -> Dict[str, Any]:
        """Processa arquivo com transações otimizadas e controle de erro por linha"""
        nome_arquivo = os.path.basename(filepath)
        print(f"\n=== PROCESSANDO: {nome_arquivo} ===")
        
        estatisticas_arquivo = {
            'nome': nome_arquivo,
            'linhas_processadas': 0,
            'linhas_inseridas': 0,
            'linhas_com_erro': 0,
            'tempo_inicio': time.time(),
            'erros': []
        }
        
        batch = []
        linha_atual = 0
        
        try:
            for linha_num, linha in self.stream_csv_reader(filepath):
                linha_atual = linha_num
                self.estatisticas['linhas_processadas'] += 1
                estatisticas_arquivo['linhas_processadas'] += 1
                
                try:
                    # Processar linha conforme tipo
                    if tipo_processamento == 'generico':
                        objeto = self.processar_linha_fre_generica(linha)
                    else:
                        objeto = self.processar_linha_fre_especifica(linha, tipo_processamento)
                    
                    if objeto:
                        batch.append(objeto)
                    
                    # Inserir batch quando atingir tamanho limite
                    if len(batch) >= self.batch_size:
                        inseridos = self.inserir_batch_com_transacao(batch, modelo_class)
                        estatisticas_arquivo['linhas_inseridas'] += inseridos
                        self.estatisticas['linhas_inseridas'] += inseridos
                        batch = []
                        
                        # Feedback de progresso
                        if estatisticas_arquivo['linhas_processadas'] % 1000 == 0:
                            print(f"  Processadas: {estatisticas_arquivo['linhas_processadas']} linhas")
                
                except Exception as e:
                    erro_msg = f"Linha {linha_num}: {str(e)}"
                    estatisticas_arquivo['erros'].append(erro_msg)
                    estatisticas_arquivo['linhas_com_erro'] += 1
                    self.estatisticas['linhas_com_erro'] += 1
                    self.estatisticas['erros_detalhados'].append({
                        'arquivo': nome_arquivo,
                        'linha': linha_num,
                        'erro': str(e)
                    })
                    
                    if estatisticas_arquivo['linhas_com_erro'] > self.max_errors:
                        print(f"ATENÇÃO: Muitos erros no arquivo {nome_arquivo}. Interrompendo.")
                        break
            
            # Inserir batch final
            if batch:
                inseridos = self.inserir_batch_com_transacao(batch, modelo_class)
                estatisticas_arquivo['linhas_inseridas'] += inseridos
                self.estatisticas['linhas_inseridas'] += inseridos
        
        except Exception as e:
            print(f"ERRO FATAL no arquivo {nome_arquivo}: {e}")
            estatisticas_arquivo['erro_fatal'] = str(e)
        
        estatisticas_arquivo['tempo_fim'] = time.time()
        estatisticas_arquivo['duracao'] = estatisticas_arquivo['tempo_fim'] - estatisticas_arquivo['tempo_inicio']
        
        # Relatório do arquivo
        print(f"  ✓ Processadas: {estatisticas_arquivo['linhas_processadas']} linhas")
        print(f"  ✓ Inseridas: {estatisticas_arquivo['linhas_inseridas']} linhas")
        print(f"  ✗ Erros: {estatisticas_arquivo['linhas_com_erro']} linhas")
        print(f"  ⏱️ Tempo: {estatisticas_arquivo['duracao']:.2f}s")
        if estatisticas_arquivo['duracao'] > 0:
            taxa = estatisticas_arquivo['linhas_inseridas'] / estatisticas_arquivo['duracao']
            print(f"  📊 Taxa: {taxa:.1f} registros/segundo")
        
        return estatisticas_arquivo
    
    def inserir_batch_com_transacao(self, batch: List[Any], modelo_class) -> int:
        """Insere batch com transação atômica e retry individual em caso de erro"""
        if not batch:
            return 0
        
        try:
            # Tentar inserção em lote primeiro (mais eficiente)
            with transaction.atomic():
                modelo_class.objects.bulk_create(batch, ignore_conflicts=True)
                return len(batch)
        
        except (IntegrityError, DataError) as e:
            # Se falhar o lote, tentar inserir individualmente
            print(f"    Erro no lote, tentando inserção individual: {str(e)[:100]}")
            inseridos = 0
            
            for objeto in batch:
                try:
                    with transaction.atomic():
                        modelo_class.objects.create(**objeto.__dict__ if hasattr(objeto, '__dict__') else {})
                        inseridos += 1
                except Exception as e_individual:
                    # Log do erro individual mas continua processamento
                    pass
            
            return inseridos
        
        except Exception as e:
            print(f"    Erro inesperado no batch: {e}")
            return 0
    
    def processar_arquivo_unico(self, nome_arquivo: str) -> bool:
        """Processa um único arquivo específico"""
        try:
            print(f"🎯 Processando arquivo único: {nome_arquivo}")
            
            dir_arquivos = r'C:\Desenvolvendo\servicos_organizesee\static\downloadbruto'
            filepath = os.path.join(dir_arquivos, nome_arquivo)
            
            if not os.path.exists(filepath):
                print(f"❌ Arquivo não encontrado: {nome_arquivo}")
                return False
            
            # Determinar tipo de arquivo e modelo
            if 'fre_cia_aberta_2025' in nome_arquivo:
                modelo_class = FreCiaAberta
                tipo = 'fre_cia_aberta'
            elif 'fca_cia_aberta_2025' in nome_arquivo:
                modelo_class = FcaCiaAberta
                tipo = 'fca_cia_aberta'
            elif 'itr_cia_aberta' in nome_arquivo:
                modelo_class = ItrCiaAberta
                tipo = 'itr_cia_aberta'
            elif 'ipe_cia_aberta' in nome_arquivo:
                modelo_class = IpeCiaAberta
                tipo = 'ipe_cia_aberta'
            elif 'vlmo_cia_aberta' in nome_arquivo:
                modelo_class = VlmoCiaAberta
                tipo = 'vlmo_cia_aberta'
            else:
                # Usar processamento genérico
                modelo_class = FreCiaAbertaGenerico
                tipo = nome_arquivo.split('_')[0].lower()
            
            self.estatisticas['tempo_inicio'] = time.time()
            stats = self.processar_arquivo_com_transacao(filepath, modelo_class, tipo)
            self.estatisticas['tempo_fim'] = time.time()
            
            if stats and stats['inseridos'] > 0:
                print(f"✅ Sucesso: {stats['inseridos']} registros inseridos")
                return True
            else:
                print(f"❌ Falha: nenhum registro inserido")
                return False
                
        except Exception as e:
            print(f"❌ Erro ao processar arquivo único {nome_arquivo}: {e}")
            return False
    
    def processar_todos_arquivos(self):
        """Processa todos os arquivos FRE encontrados"""
        print("🔄 PROCESSANDO TODOS OS ARQUIVOS...")
        
        # Diretório dos arquivos
        dir_arquivos = r'C:\Desenvolvendo\servicos_organizesee\static\downloadbruto'
        
        # Mapear arquivos FRE para processamento híbrido
        arquivos_fre = [
            ('fre_cia_aberta_2025.csv', FreCiaAberta, 'fre_cia_aberta'),
            ('fre_cia_aberta_acao_entregue_2025.csv', FreCiaAbertaAcaoEntregue, 'fre_cia_aberta_acao_entregue'),
            ('fre_cia_aberta_auditor_2025.csv', FreCiaAbertaAuditor, 'fre_cia_aberta_auditor'),
            ('fre_cia_aberta_capital_social_2025.csv', FreCiaAbertaCapitalSocial, 'fre_cia_aberta_capital_social')
        ]
        
        # Processar arquivos específicos primeiro
        print("\n🔄 PROCESSANDO ARQUIVOS FRE ESPECÍFICOS...")
        for nome_arquivo, modelo_class, tipo in arquivos_fre:
            filepath = os.path.join(dir_arquivos, nome_arquivo)
            if os.path.exists(filepath):
                stats = self.processar_arquivo_com_transacao(filepath, modelo_class, tipo)
                self.estatisticas['arquivos_processados'] += 1
            else:
                print(f"⚠️ Arquivo não encontrado: {nome_arquivo}")
        
        # Processar outros arquivos genericamente
        print(f"\n📊 ESTATÍSTICAS FINAIS:")
        self.imprimir_estatisticas()

def main():
    """Função principal otimizada"""
    processador = ProcessadorCSVOtimizado(batch_size=1000, max_errors=50)
    processador.estatisticas['tempo_inicio'] = time.time()
    
    print("=== SISTEMA DE CARGA OTIMIZADO ===")
    print(f"Início: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Diretório dos arquivos
    dir_arquivos = r'C:\Desenvolvendo\servicos_organizesee\static\downloadbruto'
    
    # Mapear arquivos FRE para processamento híbrido
    arquivos_fre = [
        ('fre_cia_aberta_2025.csv', FreCiaAberta, 'fre_cia_aberta'),
        ('fre_cia_aberta_acao_entregue_2025.csv', FreCiaAbertaAcaoEntregue, 'fre_cia_aberta_acao_entregue'),
        ('fre_cia_aberta_auditor_2025.csv', FreCiaAbertaAuditor, 'fre_cia_aberta_auditor'),
        ('fre_cia_aberta_capital_social_2025.csv', FreCiaAbertaCapitalSocial, 'fre_cia_aberta_capital_social')
    ]
    
    # Processar arquivos específicos primeiro
    print("\n🔄 PROCESSANDO ARQUIVOS FRE ESPECÍFICOS...")
    for nome_arquivo, modelo_class, tipo in arquivos_fre:
        filepath = os.path.join(dir_arquivos, nome_arquivo)
        if os.path.exists(filepath):
            stats = processador.processar_arquivo_com_transacao(filepath, modelo_class, tipo)
            processador.estatisticas['arquivos_processados'] += 1
        else:
            print(f"⚠️ Arquivo não encontrado: {nome_arquivo}")
    
    # Processar demais arquivos FRE como genéricos
    print("\n🔄 PROCESSANDO DEMAIS ARQUIVOS FRE COMO GENÉRICOS...")
    for arquivo in os.listdir(dir_arquivos):
        if arquivo.startswith('fre_') and arquivo.endswith('.csv'):
            # Pular arquivos já processados
            if arquivo not in [item[0] for item in arquivos_fre]:
                filepath = os.path.join(dir_arquivos, arquivo)
                stats = processador.processar_arquivo_com_transacao(
                    filepath, FreCiaAbertaGenerico, 'generico'
                )
                processador.estatisticas['arquivos_processados'] += 1
    
    processador.estatisticas['tempo_fim'] = time.time()
    
    # Relatório final
    duracao_total = processador.estatisticas['tempo_fim'] - processador.estatisticas['tempo_inicio']
    print(f"\n=== RELATÓRIO FINAL ===")
    print(f"📁 Arquivos processados: {processador.estatisticas['arquivos_processados']}")
    print(f"📊 Linhas processadas: {processador.estatisticas['linhas_processadas']:,}")
    print(f"✅ Linhas inseridas: {processador.estatisticas['linhas_inseridas']:,}")
    print(f"❌ Linhas com erro: {processador.estatisticas['linhas_com_erro']:,}")
    print(f"⏱️ Tempo total: {duracao_total:.2f}s ({duracao_total/60:.1f} min)")
    
    if duracao_total > 0:
        taxa_geral = processador.estatisticas['linhas_inseridas'] / duracao_total
        print(f"🚀 Taxa média: {taxa_geral:.1f} registros/segundo")
    
    print(f"✨ Concluído em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Log de erros se houver
    if processador.estatisticas['erros_detalhados']:
        print(f"\n⚠️ ERROS ENCONTRADOS ({len(processador.estatisticas['erros_detalhados'])}):")
        for erro in processador.estatisticas['erros_detalhados'][:10]:  # Mostrar apenas os primeiros 10
            print(f"  {erro['arquivo']} linha {erro['linha']}: {erro['erro'][:100]}")
        
        if len(processador.estatisticas['erros_detalhados']) > 10:
            print(f"  ... e mais {len(processador.estatisticas['erros_detalhados']) - 10} erros")

def main():
    import sys
    
    # Verificar se foi passado um arquivo específico
    if len(sys.argv) > 1:
        arquivo_especifico = sys.argv[1]
        print(f"🎯 Processando arquivo específico: {arquivo_especifico}")
        
        # Verificar se arquivo existe
        diretorio_base = r"c:\Desenvolvendo\servicos_organizesee\static\downloadbruto"
        caminho_arquivo = os.path.join(diretorio_base, arquivo_especifico)
        
        if not os.path.exists(caminho_arquivo):
            print(f"❌ Arquivo não encontrado: {arquivo_especifico}")
            return
        
        # Processar apenas este arquivo
        processador = ProcessadorCSVOtimizado()
        resultado = processador.processar_arquivo_unico(arquivo_especifico)
        
        if resultado:
            print(f"✅ Arquivo {arquivo_especifico} processado com sucesso!")
        else:
            print(f"❌ Falha ao processar {arquivo_especifico}")
            sys.exit(1)
    else:
        # Comportamento original - processar todos os arquivos
        print("🔄 Processando todos os arquivos CVM...")
        processador = ProcessadorCSVOtimizado()
        processador.processar_todos_arquivos()

if __name__ == '__main__':
    main()