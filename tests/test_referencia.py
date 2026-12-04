from app.matching import casa_modelo, codigos_modelo, escolher_por_referencia, referencia_lojas
from app.web_search import escolher_por_lojas


def test_codigos_modelo():
    assert codigos_modelo('Intelbras Attiv 1200VA') == ['1200va']
    assert codigos_modelo('LG 24MK430H-B') == ['24mk430hb']
    assert codigos_modelo('Intelbras Attiv') == []


def test_casa_modelo_ignora_espacos_e_hifens():
    assert casa_modelo('Nobreak Interativo Intelbras Bivolt ATTIV 1200 VA BI', 'Intelbras Attiv 1200VA')
    assert casa_modelo('Monitor LG 23,8" 24MK430H-B IPS', 'LG 24MK430H')
    assert not casa_modelo('Nobreak SMS Net4+ 1500VA', 'Intelbras Attiv 1200VA')


def test_referencia_lojas_tira_loja_fora_da_curva():
    # caso real (04/12/2026): a mesma Attiv 1200 VA em três lojas
    media, grupo = referencia_lojas([978.78, 1275.0, 4499.10], 0.5)
    assert grupo == [978.78, 1275.0]
    assert media == 1126.89


def test_escolher_por_lojas_usa_loja_mais_proxima_da_media():
    c = [{'status': 'ok', 'valor_unitario': v} for v in (978.78, 1275.0, 4499.10)]
    escolhida, media = escolher_por_lojas(c, 0.5)
    assert media == 1126.89
    assert escolhida['valor_unitario'] == 1275.0  # |1275 - 1126,89| < |978,78 - 1126,89|
    assert c[2]['status'] == 'pulado: preço fora da curva entre as lojas do modelo'


def test_escolher_por_lojas_sem_preco():
    assert escolher_por_lojas([{'status': 'pulado: preço não encontrado na página'}], 0.5) == (None, None)


def test_pncp_na_faixa_da_referencia():
    # faixa de -20% a +50% sobre 1126,89: 901,51 a 1690,34 (a amostragem do PNCP já tira 675, 773,68 e 1700)
    ref = 1126.89
    aceitas = [{'valor_unitario': v, 'data_resultado': d}
               for v, d in ((1061.0, '2026-10-15'), (1199.0, '2026-11-24'), (1487.33, '2026-09-01'))]
    escolhidas = escolher_por_referencia(aceitas, 2, ref)
    assert [a['valor_unitario'] for a in escolhidas] == [1061.0, 1199.0]


def test_amostras_item_marca_fora_da_faixa_e_continua_buscando():
    from app.pncp import PNCP

    api = PNCP(log=lambda *a: None)
    precos = {1: 675.0, 2: 1700.0, 3: 1061.0, 4: 1199.0, 5: 1487.33}
    for n in precos:
        x = {'data_publicacao_pncp': f'2026-11-{30 - n:02d}', 'orgao_nome': f'Orgao {n}', 'uf': 'MG'}
        api.acervo[('00000000000000', 2026, n)] = (x, [{'temResultado': True, 'descricao': 'NOBREAK 1200VA', 'numeroItem': 1,
                                                        'unidadeMedida': 'UN'}])
    api.resultados = lambda cnpj, ano, seq, n: [{'valorUnitarioHomologado': precos[seq]}]
    it = {'item': '1', 'obrigatorios': 'nobreak + 1200', 'excluir': '', 'unidade_aceita': '', 'fator': '1'}
    amostras, compat = api.amostras_item(it, 2, (901.51, 1690.34), 20)
    assert compat == 5
    assert [(a['valor_unitario'], a['status'] == 'ok') for a in amostras] == [
        (675.0, False), (1700.0, False), (1061.0, True), (1199.0, True)]
    assert amostras[0]['status'] == 'fora da faixa (R$ 901,51 a R$ 1.690,34)'
