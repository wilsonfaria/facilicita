from app.matching import casa, escolher_pncp, fmt_brl, valor_estimado


def test_casa_ignora_acentos_e_maiusculas():
    assert casa('NOBREAK 1200VA Bivolt com bateria interna', 'nobreak + 1200', 'bateria avulsa')


def test_casa_alternativas_e_exclusao():
    assert casa('Headset USB com microfone', 'headset|fone + usb', '')
    assert not casa('Suporte para headset USB', 'headset + usb', 'suporte')


def test_casa_compara_so_o_comeco():
    desc = 'Monitor 24 polegadas ' + 'x' * 200 + ' suporte'
    assert casa(desc, 'monitor', 'suporte')
    assert not casa(desc, 'monitor', 'suporte', janela=0)


def test_escolher_pncp_descarta_fora_do_grupo():
    amostras = [{'valor_unitario': v, 'data_resultado': f'2026-11-{i + 10}'} for i, v in enumerate([890, 789, 998, 710, 784.5 * 10])]
    escolhidas, ref = escolher_pncp(amostras, 2, 0.5)
    assert len(escolhidas) == 2
    assert all(a['valor_unitario'] < 1500 for a in escolhidas)
    assert ref is not None


def test_escolher_pncp_vazio():
    assert escolher_pncp([], 2, 0.5) == ([], None)


def test_valor_estimado_regras():
    assert valor_estimado([950, 912.92, 1146.65], 'media') == 1003.19
    assert valor_estimado([1, 2, 30], 'mediana') == 2
    assert valor_estimado([5, 3, None], 'menor') == 3
    assert valor_estimado([], 'media') is None


def test_fmt_brl():
    assert fmt_brl(25079.75) == 'R$ 25.079,75'
    assert fmt_brl(None) == '—'
