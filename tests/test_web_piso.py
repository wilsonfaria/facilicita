from app.web_search import aplicar_piso


def _cands(*valores):
    return [{'status': 'ok', 'valor_unitario': v} for v in valores]


def test_descarta_preco_mensal_de_licenca_anual():
    c = _cands(83.5, 1002.79, 1146.65)
    aplicar_piso(c, 931.46, 0.5)
    assert c[0]['status'].startswith('pulado: abaixo de 50% da mediana do PNCP (R$ 465,73)')
    assert [x['status'] for x in c[1:]] == ['ok', 'ok']


def test_sem_pncp_ou_desligado_nao_filtra():
    c = _cands(1.0)
    aplicar_piso(c, None, 0.5)
    aplicar_piso(c, 1000, 0)
    assert c[0]['status'] == 'ok'


def test_nao_mexe_em_candidata_ja_pulada():
    c = [{'status': 'pulado: preço não encontrado na página'}]
    aplicar_piso(c, 1000, 0.5)
    assert c[0]['status'] == 'pulado: preço não encontrado na página'


def test_teto_descarta_preco_excessivo():
    from app.web_search import aplicar_teto
    # caso real (04/12/2026): nobreak 1200 VA a R$ 4.499,10 com mediana do PNCP de R$ 1.130,00
    c = _cands(978.78, 1275.0, 4499.10)
    aplicar_teto(c, 1130.0, 2)
    assert [x['status'] for x in c[:2]] == ['ok', 'ok']
    assert c[2]['status'] == 'pulado: acima de 2× a mediana do PNCP (R$ 2.260,00)'


def test_teto_desligado_ou_sem_pncp():
    from app.web_search import aplicar_teto
    c = _cands(99999.0)
    aplicar_teto(c, None, 2)
    aplicar_teto(c, 100, 0)
    assert c[0]['status'] == 'ok'
