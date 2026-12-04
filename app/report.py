"""Comprovantes do PNCP (PNG) e planilha final (Excel)."""
import html
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .matching import fmt_brl

COMPROVANTE = """<html><head><meta charset="utf-8"><style>
body{font-family:Arial,sans-serif;margin:24px;color:#222;width:900px}
h1{font-size:18px;color:#0B4F8A;margin:0 0 4px} .sub{font-size:12px;color:#555;margin-bottom:14px}
table{border-collapse:collapse;width:100%;font-size:13px} td{border:1px solid #bbb;padding:6px 8px;vertical-align:top}
td:first-child{background:#EEF3FA;font-weight:bold;width:210px} .v{font-size:16px;font-weight:bold;color:#0B4F8A}
.rod{font-size:11px;color:#555;margin-top:10px;word-break:break-all}
</style></head><body><div id="c">
<h1>Comprovante de consulta de preço — PNCP</h1>
<div class="sub">Portal Nacional de Contratações Públicas (pncp.gov.br) — dados da API pública oficial do portal</div>
<table>{linhas}</table>
<div class="rod">Consulta realizada em {quando}.<br>Endereço consultado: {api}<br>Página da contratação: {link}</div>
</div></body></html>"""


def comprovante_pncp(page, a, pasta, quando, n):
    """Gera um PNG com os dados oficiais da amostra. As páginas de detalhe do PNCP pedem CAPTCHA a navegadores
    automatizados; por isso o comprovante é montado a partir da resposta da API, com data, hora e endereço."""
    campos = [('Item pesquisado', f"{a['item']}"), ('Órgão', a['orgao']), ('CNPJ do órgão', a['cnpj_orgao']),
              ('Município / UF', f"{a['municipio']} / {a['uf']}"), ('Nº de controle PNCP', a['controle_pncp']),
              ('Item na contratação', a['item_pncp']), ('Descrição do item', a['descricao_fonte']),
              ('Unidade', a['unidade_fonte']), ('Quantidade homologada', a['quantidade_fonte']),
              ('Fornecedor', a['fornecedor']), ('Data do resultado', a['data_resultado'])]
    linhas = ''.join(f'<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>' for k, v in campos)
    linhas += f'<tr><td>Valor unitário homologado</td><td class="v">{fmt_brl(a["valor_original"])}</td></tr>'
    if a.get('fator', 1) != 1:
        linhas += f'<tr><td>Valor ajustado (x {a["fator"]:g})</td><td class="v">{fmt_brl(a["valor_unitario"])}</td></tr>'
    page.set_content(COMPROVANTE.replace('{linhas}', linhas).replace('{quando}', a.get('consultado_em') or quando.strftime('%d/%m/%Y %H:%M:%S'))
                     .replace('{api}', html.escape(a['api'])).replace('{link}', html.escape(a['link'])))
    nome = f"i{a['item']}_pncp_{n}.png"
    with open(os.path.join(pasta, nome), 'wb') as f:
        f.write(page.locator('#c').screenshot())
    return f'comprovantes/{nome}'


AZUL = PatternFill('solid', fgColor='0B4F8A')
BRANCO = Font(bold=True, color='FFFFFF')
MOEDA = 'R$ #,##0.00'


def _cabecalho(ws, linha):
    for c in ws[linha]:
        c.font = BRANCO; c.fill = AZUL; c.alignment = Alignment(wrap_text=True, vertical='center')


def planilha(caminho, itens, resultados, parametros, quando):
    wb = Workbook()
    ws = wb.active; ws.title = 'Mapa de preços'
    ws.append([f'Pesquisa de preços — {quando:%d/%m/%Y %H:%M} — {parametros}'])
    ws.append([])
    ws.append(['Item', 'Descrição', 'Unid.', 'Qtd.',
               'PNCP 1 — valor', 'PNCP 1 — órgão / data', 'PNCP 1 — link',
               'PNCP 2 — valor', 'PNCP 2 — órgão / data', 'PNCP 2 — link',
               'Internet — valor', 'Internet — site / data e hora do acesso', 'Internet — link',
               'Referência — média das lojas do modelo', 'Valor unitário estimado', 'Valor total estimado', 'Observação'])
    _cabecalho(ws, 3)
    for it in itens:
        r = resultados.get(it['item'], {})
        p = r.get('pncp', []) + [None, None]
        w = r.get('web')
        try:
            qtd = float(str(it.get('quantidade') or '').replace(',', '.'))
        except ValueError:
            qtd = None
        est = r.get('estimado')
        linha = [it['item'], it.get('descricao', ''), it.get('unidade', ''), it.get('quantidade', '')]
        for a in p[:2]:
            linha += [a['valor_unitario'], f"{a['orgao']} ({a['uf']}) — {a['data_resultado']}", a['link']] if a else [None, '', '']
        linha += [w['valor_unitario'], f"{w['site']} — {w['data_hora_acesso']}", w['link']] if w else [None, '', '']
        linha += [r.get('ref_lojas'), est, (est * qtd) if (est and qtd) else None, r.get('obs', '')]
        ws.append(linha)
    for row in ws.iter_rows(min_row=4):
        for i in (4, 7, 10, 13, 14, 15):
            row[i].number_format = MOEDA
        for i in (6, 9, 12):
            if row[i].value:
                row[i].hyperlink = row[i].value
        row[1].alignment = Alignment(wrap_text=True, vertical='top')
    for i, w in enumerate([6, 40, 7, 7, 13, 30, 30, 13, 30, 30, 13, 32, 30, 16, 14, 15, 40], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'C4'

    wa = wb.create_sheet('Fontes consultadas')
    cols = ['fonte', 'item', 'status', 'usada', 'valor_unitario', 'valor_original', 'fator', 'unidade_fonte', 'quantidade_fonte',
            'descricao_fonte', 'orgao', 'uf', 'data_resultado', 'fornecedor', 'controle_pncp', 'site', 'data_hora_acesso',
            'origem_preco', 'top3', 'link', 'print']
    wa.append(cols); _cabecalho(wa, 1)
    for r in resultados.values():
        for a in r.get('todas', []):
            wa.append([a.get(k, '') for k in cols])
    for row in wa.iter_rows(min_row=2):
        row[4].number_format = MOEDA; row[5].number_format = MOEDA
        if row[19].value:
            row[19].hyperlink = row[19].value
    for i, w in enumerate([9, 6, 30, 7, 12, 12, 6, 10, 10, 50, 30, 5, 12, 28, 26, 22, 18, 11, 6, 40, 30], 1):
        wa.column_dimensions[get_column_letter(i)].width = w
    wa.freeze_panes = 'D2'
    wb.save(caminho)
