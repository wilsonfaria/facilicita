"""Configuração lida de variáveis de ambiente (arquivo .env no Docker)."""
import os


def _int(nome, padrao):
    try:
        return int(os.getenv(nome, padrao))
    except ValueError:
        return padrao

def _float(nome, padrao):
    try:
        return float(os.getenv(nome, padrao))
    except ValueError:
        return padrao

DATA_DIR = os.getenv('DATA_DIR', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data'))
PUBLIC_URL = os.getenv('PUBLIC_URL', 'http://localhost:8000').rstrip('/')
APP_USER = os.getenv('APP_USER', '')            # login da página e da API (vazio = sem login, só para teste local)
APP_PASS = os.getenv('APP_PASS', '')
VALIDADE_DIAS = _int('VALIDADE_DIAS', 7)        # validade do link de download
MANUTENCAO = os.getenv('MAINTENANCE_MODE', '')    # true = página e API respondem 503; /api/health continua 200

# PNCP
PNCP_MODO = os.getenv('PNCP_MODO', 'auto')       # auto | direto | navegador
PNCP_MESES = _int('PNCP_MESES', 12)
PNCP_AMOSTRAS = _int('PNCP_AMOSTRAS', 6)         # amostras lidas por item
PNCP_ORCAMENTOS = _int('PNCP_ORCAMENTOS', 2)     # amostras usadas como orçamento
PNCP_MAX_GERAL = _int('PNCP_MAX_GERAL', 80)      # contratações lidas por consulta geral
PNCP_MAX_ITEM = _int('PNCP_MAX_ITEM', 25)        # contratações lidas pela busca de cada item
PNCP_PAUSA = _float('PNCP_PAUSA', 0.4)
PNCP_FAIXA = _float('PNCP_FAIXA', 0.5)
# Com modelo de referência: preço do PNCP aceito entre (1 - TOL_ABAIXO) e (1 + TOL_ACIMA) × preço de referência das lojas
PNCP_TOL_ABAIXO = _float('PNCP_TOL_ABAIXO', 0.2)
PNCP_TOL_ACIMA = _float('PNCP_TOL_ACIMA', 0.5)
PNCP_MAX_CONSULTAS = _int('PNCP_MAX_CONSULTAS', 20)  # contratações consultadas por item até achar as amostras na faixa
# Cache das respostas do PNCP (0 em PNCP_CACHE desliga; prazos em dias/horas por tipo de consulta)
PNCP_CACHE = os.getenv('PNCP_CACHE', '1').strip().lower() not in ('0', 'false', 'off', 'nao', 'não')
PNCP_CACHE_ITENS_DIAS = _float('PNCP_CACHE_ITENS_DIAS', 30)
PNCP_CACHE_RESULTADOS_DIAS = _float('PNCP_CACHE_RESULTADOS_DIAS', 7)
PNCP_CACHE_BUSCA_HORAS = _float('PNCP_CACHE_BUSCA_HORAS', 24)
PNCP_CONSULTAS = os.getenv('PNCP_CONSULTAS', 'equipamentos de informática; material de informática; suprimentos de informática; '
                           'periféricos de informática; aquisição de computadores; licença de software; material de rede; nobreak')

# Busca na internet (3º orçamento)
SEARXNG_URL = os.getenv('SEARXNG_URL', '').rstrip('/')
WEB_REGRA = os.getenv('WEB_REGRA', 'maior')      # maior | mediana
WEB_MAX_PAGINAS = _int('WEB_MAX_PAGINAS', 8)     # páginas abertas por item
WEB_PISO = _float('WEB_PISO', 0.5)               # descarta preço da internet abaixo desta fração da mediana do PNCP (0 = desliga)
WEB_TETO = _float('WEB_TETO', 2.0)               # descarta preço da internet acima deste múltiplo da mediana do PNCP (0 = desliga)
WEB_DOMINIOS_BLOQUEADOS = [d.strip() for d in os.getenv(
    'WEB_DOMINIOS_BLOQUEADOS', 'pncp.gov.br,gov.br,youtube.com,facebook.com,instagram.com,wikipedia.org,reclameaqui.com.br').split(',') if d.strip()]

# Valor estimado a partir dos 3 orçamentos
VALOR_ESTIMADO = os.getenv('VALOR_ESTIMADO', 'media')   # media | mediana | menor

# Integrações
FORMATADOR_URL = os.getenv('FORMATADOR_URL', '')        # webhook (n8n/OpenClaw) que transforma texto em itens
FORMATADOR_HEADER = os.getenv('FORMATADOR_HEADER', 'X-Facilicita-Token')  # cabeçalho que leva o token
FORMATADOR_TOKEN = os.getenv('FORMATADOR_TOKEN', '')
CALLBACK_URL = os.getenv('CALLBACK_URL', '')            # webhook avisado quando a pesquisa termina
