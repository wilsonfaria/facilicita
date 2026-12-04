"""Consulta ao PNCP (Portal Nacional de Contratações Públicas).

Modo 'direto' usa a API pública por HTTP. Alguns ambientes têm a conexão direta recusada pelo
portal; nesse caso o modo 'navegador' faz as mesmas chamadas de dentro de uma página do portal
aberta num Chromium (Playwright). 'auto' tenta direto e muda para navegador se falhar.
"""
import datetime as dt
import json
import os
import time
import urllib.parse

import httpx

from . import cache as cache_pncp
from . import config
from .matching import casa, fmt_brl

BASE = 'https://pncp.gov.br'
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'


class PNCP:
    def __init__(self, navegador=None, log=print, cache=None):
        self.navegador = navegador      # função que devolve uma página Playwright (aberta só se precisar)
        self.log = log
        self.modo = config.PNCP_MODO
        self.page = None
        self.http = httpx.Client(timeout=60, headers={'User-Agent': UA, 'Accept': 'application/json'}, follow_redirects=True)
        self.acervo = {}                # (cnpj, ano, seq) -> (dados da contratação, itens)
        self.cache = cache if cache is not None else self._abrir_cache()
        self.lido_em = None             # momento em que a última resposta foi lida do PNCP (do cache: quando foi gravada)
        self.do_cache = self.da_rede = 0

    def _abrir_cache(self):
        if not config.PNCP_CACHE:
            return None
        try:
            os.makedirs(config.DATA_DIR, exist_ok=True)
            c = cache_pncp.Cache(os.path.join(config.DATA_DIR, 'cache_pncp.sqlite3'))
            c.limpar(max(config.PNCP_CACHE_ITENS_DIAS, config.PNCP_CACHE_RESULTADOS_DIAS) * 86400)
            return c
        except Exception as e:  # cache é otimização: sem ele a pesquisa segue
            self.log(f'PNCP: cache indisponível ({e.__class__.__name__}); consultando tudo na rede')
            return None

    def get(self, path):
        segundos = cache_pncp.validade(path) if self.cache else 0
        guardado = self.cache.ler(path, segundos) if segundos else None
        if guardado:
            self.do_cache += 1
            self.lido_em = dt.datetime.fromtimestamp(guardado[1])
            return guardado[0]
        dados = self._get_rede(path)
        self.da_rede += 1
        self.lido_em = dt.datetime.now()
        if segundos and dados:          # erro e resposta vazia não vão para o cache
            self.cache.gravar(path, dados)
        return dados

    # ---------------------------------------------------------------- transporte
    def _get_direto(self, path):
        r = self.http.get(BASE + path)
        return r.status_code, r.text

    def _get_navegador(self, path):
        if self.page is None:
            self.page = self.navegador()
            self.page.goto(f'{BASE}/app/editais?q=&pagina=1', wait_until='domcontentloaded', timeout=60000)
        r = self.page.evaluate("""async (u) => { try { const r = await fetch(u, {headers: {Accept: 'application/json'}});
                                  return [r.status, await r.text()] } catch (e) { return [0, String(e)] } }""", path)
        return r[0], r[1]

    def _get_rede(self, path):
        for tentativa in range(4):
            try:
                if self.modo == 'navegador':
                    s, t = self._get_navegador(path)
                else:
                    s, t = self._get_direto(path)
            except (httpx.TransportError, httpx.TimeoutException) as e:
                if self.modo == 'auto' and self.navegador:
                    self.log(f'PNCP: conexão direta recusada ({e.__class__.__name__}); usando o navegador')
                    self.modo = 'navegador'
                    continue
                s, t = 0, str(e)
            time.sleep(config.PNCP_PAUSA)
            if s == 200:
                if self.modo == 'auto':
                    self.modo = 'direto'
                return json.loads(t) if t.strip() else []
            if s in (204, 404):
                return []
            time.sleep(3 * (tentativa + 1))
        self.log(f'PNCP: falhou {path}')
        return []

    # ---------------------------------------------------------------- consultas
    def buscar(self, texto, pagina, tamanho=50):
        q = urllib.parse.quote(texto)
        return self.get(f'/api/search/?q={q}&tipos_documento=edital&ordenacao=-data&pagina={pagina}&tam_pagina={tamanho}&status=todos')

    def itens(self, cnpj, ano, seq):
        out, pag = [], 1
        while pag <= 10:
            lote = self.get(f'/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina={pag}&tamanhoPagina=100')
            if not lote:
                break
            out += lote
            if len(lote) < 100:
                break
            pag += 1
        return out

    def resultados(self, cnpj, ano, seq, n):
        return self.get(f'/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{n}/resultados')

    # ---------------------------------------------------------------- acervo
    def montar_acervo(self, consultas, maximo, limite_data, cancelado=lambda: False):
        """Lê as contratações com resultado publicadas desde limite_data e guarda os itens de cada uma."""
        for q in consultas:
            lidas, pagina = 0, 1
            while lidas < maximo and not cancelado():
                res = self.buscar(q, pagina)
                lista = res.get('items', []) if isinstance(res, dict) else []
                if not lista:
                    break
                # a ordenação do portal não é estritamente pela data de publicação:
                # pula as antigas e só para quando a página inteira for antiga
                antigas = 0
                for x in lista:
                    data = (x.get('data_publicacao_pncp') or '')[:10]
                    if data and data < limite_data:
                        antigas += 1
                        continue
                    if not x.get('tem_resultado') or x.get('cancelado'):
                        continue
                    chave = (x['orgao_cnpj'], x['ano'], x['numero_sequencial'])
                    if chave in self.acervo:
                        continue
                    self.acervo[chave] = (x, self.itens(*chave))
                    lidas += 1
                    if lidas >= maximo:
                        break
                if antigas == len(lista) or pagina >= 20:
                    break
                pagina += 1
            self.log(f'PNCP: "{q}" -> {lidas} contratações novas (acervo {len(self.acervo)}; '
                     f'{self.do_cache} respostas do cache, {self.da_rede} da rede)')

    def amostras_item(self, it, quantas, faixa=None, max_consultas=None):
        """Preços homologados de itens compatíveis, um por contratação, mais recentes primeiro.
        faixa: (minimo, maximo) aceito; as amostras fora dela voltam com status 'fora da faixa' e não contam.
        Para quando juntar `quantas` amostras aceitas ou consultar `max_consultas` contratações."""
        candidatos = []
        for chave, (x, itens_compra) in self.acervo.items():
            for i in itens_compra:
                if i.get('temResultado') and casa(i.get('descricao', ''), it.get('obrigatorios', ''), it.get('excluir', '')) \
                        and (not it.get('unidade_aceita') or casa(i.get('unidadeMedida', ''), it['unidade_aceita'], '')):
                    candidatos.append((x.get('data_publicacao_pncp') or '', chave, x, i))
                    break
        candidatos.sort(key=lambda c: c[0], reverse=True)
        try:
            fator = float(str(it.get('fator') or 1).replace(',', '.'))
        except ValueError:
            fator = 1.0
        amostras, aceitas, consultas = [], 0, 0
        for data, chave, x, i in candidatos:
            if aceitas >= quantas or (max_consultas and consultas >= max_consultas):
                break
            consultas += 1
            res = self.resultados(*chave, i['numeroItem'])
            lido_em = (self.lido_em or dt.datetime.now()).strftime('%d/%m/%Y %H:%M:%S')
            for r in res:
                v = r.get('valorUnitarioHomologado')
                if not v or r.get('dataCancelamento'):
                    continue
                amostras.append({
                    'fonte': 'PNCP', 'item': it['item'], 'valor_unitario': round(float(v) * fator, 2), 'valor_original': float(v),
                    'fator': fator, 'unidade_fonte': i.get('unidadeMedida', ''), 'quantidade_fonte': r.get('quantidadeHomologada'),
                    'descricao_fonte': (i.get('descricao') or '')[:500], 'orgao': x.get('orgao_nome', ''),
                    'municipio': x.get('municipio_nome', ''), 'uf': x.get('uf', ''),
                    'data_resultado': r.get('dataResultado') or data[:10], 'fornecedor': r.get('nomeRazaoSocialFornecedor', ''),
                    'controle_pncp': x.get('numero_controle_pncp', ''), 'item_pncp': i['numeroItem'],
                    'link': f'{BASE}/app/editais/{chave[0]}/{chave[1]}/{chave[2]}',
                    'api': f'{BASE}/api/pncp/v1/orgaos/{chave[0]}/compras/{chave[1]}/{chave[2]}/itens/{i["numeroItem"]}/resultados',
                    'cnpj_orgao': chave[0], 'consultado_em': lido_em, 'data_hora_acesso': lido_em, 'status': 'ok'})
                v = amostras[-1]['valor_unitario']
                if faixa and not (faixa[0] <= v <= faixa[1]):
                    amostras[-1]['status'] = (f'fora da faixa ({fmt_brl(faixa[0])} a {fmt_brl(faixa[1])})')
                else:
                    aceitas += 1
                break
        return amostras, len(candidatos)
