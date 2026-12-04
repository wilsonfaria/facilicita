from app.web_search import gravar_print


def test_grava_so_o_print_da_loja_escolhida(tmp_path):
    a = {'status': 'ok', '_png': b'a'}
    b = {'status': 'ok', '_png': b'b'}
    c = {'status': 'pulado: preço não encontrado na página'}
    gravar_print(b, [a, b, c], str(tmp_path), '7')
    assert [p.name for p in tmp_path.iterdir()] == ['i7_web.png']
    assert (tmp_path / 'i7_web.png').read_bytes() == b'b'
    assert b['print'] == 'comprovantes/i7_web.png'
    assert a['print'] == '' and c['print'] == ''
    assert all('_png' not in x for x in (a, b, c))


def test_sem_loja_escolhida_nao_grava_nada(tmp_path):
    a = {'status': 'ok', '_png': b'a'}
    gravar_print(None, [a], str(tmp_path), '1')
    assert list(tmp_path.iterdir()) == []
    assert a['print'] == '' and '_png' not in a
