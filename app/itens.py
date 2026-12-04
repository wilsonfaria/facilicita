"""Leitura dos itens: CSV no formato padrão ou texto livre (formatado por um serviço externo: n8n / OpenClaw)."""
import csv
import io

import httpx

from . import config

COLUNAS = ['item', 'descricao', 'unidade', 'quantidade', 'busca', 'obrigatorios', 'excluir', 'unidade_aceita', 'fator',
           'busca_web', 'fator_web', 'referencia']
OBRIGATORIAS = ['item', 'descricao', 'obrigatorios']


def validar(itens):
    if not isinstance(itens, list) or not itens:
        raise ValueError('nenhum item recebido')
    out = []
    for n, it in enumerate(itens, 1):
        if not isinstance(it, dict):
            raise ValueError(f'item {n}: formato inválido')
        it = {k: ('' if it.get(k) is None else str(it.get(k)).strip()) for k in COLUNAS}
        it['item'] = it['item'] or str(n)
        faltam = [c for c in OBRIGATORIAS if not it[c]]
        if faltam:
            raise ValueError(f'item {it["item"]}: faltam {", ".join(faltam)}')
        it['busca'] = it['busca'] or it['descricao']
        it['fator'] = it['fator'] or '1'
        out.append(it)
    if len(out) > 200:
        raise ValueError('máximo de 200 itens por pesquisa')
    return out


def de_csv(conteudo: bytes):
    texto = conteudo.decode('utf-8-sig', errors='replace')
    sep = ';' if texto.count(';') >= texto.count(',') else ','
    linhas = list(csv.DictReader(io.StringIO(texto), delimiter=sep))
    return validar([{k.strip().lower(): v for k, v in linha.items() if k} for linha in linhas])


def de_texto(texto: str):
    """Envia o texto do descritivo ao formatador (webhook do n8n, que usa o OpenClaw ou um modelo de IA)
    e recebe a lista de itens no formato padrão."""
    if not config.FORMATADOR_URL:
        raise ValueError('formatador de texto não configurado (FORMATADOR_URL); envie um CSV no formato padrão')
    h = {config.FORMATADOR_HEADER: config.FORMATADOR_TOKEN} if config.FORMATADOR_TOKEN else {}
    r = httpx.post(config.FORMATADOR_URL, json={'texto': texto[:60000]}, headers=h, timeout=180)
    r.raise_for_status()
    d = r.json()
    itens = d.get('itens') if isinstance(d, dict) else d
    return validar(itens)
