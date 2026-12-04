from app import jobs, pipeline
from tests.test_api import cliente  # noqa: F401  (fixture)

ITENS = [{'item': '1', 'descricao': 'a'}, {'item': '2', 'descricao': 'b'}, {'item': '3', 'descricao': 'c'}]


def _falsos(monkeypatch, chamadas):
    def pesquisar(itens, pendentes, resultados, pasta, *resto):
        chamadas.append([it['item'] for it in pendentes])
        for it in pendentes:
            resultados[it['item']] = {'estimado': 1.0}
            pipeline.gravar_parciais(pasta, resultados)
    monkeypatch.setattr(pipeline, '_pesquisar', pesquisar)
    monkeypatch.setattr(pipeline, '_montar_zip', lambda itens, resultados, *resto: sorted(resultados))


def test_retomada_pula_os_itens_ja_pesquisados(tmp_path, monkeypatch):
    chamadas, progresso = [], []
    _falsos(monkeypatch, chamadas)
    pipeline.gravar_parciais(str(tmp_path), {'1': {'estimado': 5.0}})
    (tmp_path / 'comprovantes').mkdir()
    feitos = pipeline.executar(ITENS, str(tmp_path), log=lambda m: None, progresso=lambda f, t: progresso.append((f, t)))
    assert chamadas == [['2', '3']]
    assert progresso[0] == (1, 3)
    assert feitos == ['1', '2', '3']
    assert pipeline.ler_parciais(str(tmp_path))['1'] == {'estimado': 5.0}   # o item pronto não foi refeito


def test_tudo_pronto_so_monta_o_zip(tmp_path, monkeypatch):
    chamadas = []
    _falsos(monkeypatch, chamadas)
    pipeline.gravar_parciais(str(tmp_path), {i['item']: {'estimado': 1.0} for i in ITENS})
    assert pipeline.executar(ITENS, str(tmp_path), log=lambda m: None) == ['1', '2', '3']
    assert chamadas == []


def test_parciais_corrompido_recomeca(tmp_path):
    (tmp_path / pipeline.PARCIAIS).write_text('{quebrado', encoding='utf-8')
    assert pipeline.ler_parciais(str(tmp_path)) == {}


def test_api_retomar(cliente, monkeypatch):  # noqa: F811
    filas = []
    monkeypatch.setattr(jobs._fila, 'put', filas.append)
    job_id = cliente.post('/api/pesquisas', auth=('u', 'p'), json={'itens': [{'descricao': 'Monitor', 'obrigatorios': 'monitor'}]}).json()['id']
    url = f'/api/pesquisas/{job_id}/retomar'
    assert cliente.post(url, auth=('u', 'p')).status_code == 409          # na fila: não há o que retomar
    jobs._atualizar(job_id, status='erro', erro='falhou', itens_feitos=1)
    r = cliente.post(url, auth=('u', 'p'))
    assert r.status_code == 200 and r.json()['status'] == 'na fila' and r.json()['itens_feitos'] == 1
    assert filas[-1] == job_id and jobs.ler(job_id)['erro'] is None
    assert cliente.post('/api/pesquisas/abc123/retomar', auth=('u', 'p')).status_code == 404
    assert cliente.post(url).status_code == 401                            # exige login
