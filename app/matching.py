"""Comparação de descrições e estatísticas de preço."""
import re
import statistics
import unicodedata


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', s)


def casa(desc, obrigatorios, excluir, janela=160):
    """True se o começo da descrição tem todos os grupos obrigatórios e nenhum termo excluído.
    obrigatorios: grupos separados por ' + '; alternativas dentro do grupo separadas por '|'.
    Só o começo da descrição é comparado: descrições longas citam outros produtos."""
    d = norm(desc)[:janela] if janela else norm(desc)
    for grupo in [g for g in (obrigatorios or '').split(' + ') if g.strip()]:
        if not any(norm(a).strip() in d for a in grupo.split('|') if a.strip()):
            return False
    return not any(norm(x).strip() in d for x in (excluir or '').split('|') if x.strip())


def grupo_denso(valores, faixa):
    """Maior grupo de valores a ±faixa entre si (no empate, o de menor média)."""
    melhor = []
    for v in valores:
        g = [w for w in valores if v * (1 - faixa) <= w <= v * (1 + faixa)]
        if len(g) > len(melhor) or (len(g) == len(melhor) and g and statistics.mean(g) < statistics.mean(melhor)):
            melhor = g
    return melhor


def escolher_pncp(amostras, quantos, faixa):
    """Escolhe as `quantos` amostras mais próximas da mediana do grupo de preços mais frequente.
    No empate, a mais recente. Devolve (escolhidas, mediana_do_grupo)."""
    if not amostras:
        return [], None
    g = grupo_denso([a['valor_unitario'] for a in amostras], faixa)
    ref = statistics.median(g)
    def data_num(a):
        d = re.sub(r'\D', '', str(a.get('data_resultado') or ''))[:8]
        return int(d) if d else 0
    ordem = sorted(amostras, key=lambda a: (abs(a['valor_unitario'] - ref), -data_num(a)))
    return ordem[:quantos], ref


def codigos_modelo(referencia):
    """Termos da referência que têm dígitos (códigos de modelo), sem espaços nem hífens.
    Ex.: 'Intelbras Attiv 1200VA' -> ['1200va']; 'LG 24MK430H-B' -> ['24mk430hb']."""
    return [re.sub(r'[\s\-_/.]', '', t) for t in norm(referencia).split() if re.search(r'\d', t)]


def casa_modelo(nome, referencia):
    """True se o nome do produto na loja traz todos os códigos de modelo da referência."""
    codigos = codigos_modelo(referencia)
    compacto = re.sub(r'[\s\-_/.]', '', norm(nome))
    return all(c in compacto for c in codigos)


def referencia_lojas(valores, faixa):
    """Preço de referência do modelo: média das lojas do grupo de preços mais frequente
    (tira as lojas fora da curva). Devolve (media, grupo)."""
    if not valores:
        return None, []
    g = grupo_denso(valores, faixa)
    return round(statistics.mean(g), 2), g


def escolher_por_referencia(amostras, quantos, ref):
    """As `quantos` amostras mais próximas do preço de referência; no empate, a mais recente."""
    def data_num(a):
        d = re.sub(r'\D', '', str(a.get('data_resultado') or ''))[:8]
        return int(d) if d else 0
    return sorted(amostras, key=lambda a: (abs(a['valor_unitario'] - ref), -data_num(a)))[:quantos]


def valor_estimado(valores, regra):
    valores = [v for v in valores if v]
    if not valores:
        return None
    if regra == 'mediana':
        return round(statistics.median(valores), 2)
    if regra == 'menor':
        return round(min(valores), 2)
    return round(statistics.mean(valores), 2)


def fmt_brl(v):
    if v is None:
        return '—'
    return 'R$ ' + f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
