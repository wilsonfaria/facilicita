import pytest
from fastapi.testclient import TestClient

from app import config, jobs, main


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'DATA_DIR', str(tmp_path))
    monkeypatch.setattr(config, 'APP_USER', 'u')
    monkeypatch.setattr(config, 'APP_PASS', 'p')
    monkeypatch.setattr(config, 'MANUTENCAO', '')
    monkeypatch.setattr(jobs, 'iniciar', lambda: None)  # sem fila nem Chromium nos testes
    return TestClient(main.app)


def test_health_sem_login(cliente):
    r = cliente.get('/api/health')
    assert r.status_code == 200 and r.json() == {'status': 'ok', 'maintenance': False}
    assert cliente.get('/saude').json() == {'ok': True}


def test_pagina_pede_login(cliente):
    assert cliente.get('/').status_code == 401
    assert cliente.get('/api/pesquisas').status_code == 401
    r = cliente.get('/', auth=('u', 'p'))
    assert r.status_code == 200 and '<h1>Pesquisa de preços</h1>' in r.text


def test_headers_de_seguranca_em_todas_as_respostas(cliente):
    for caminho in ('/api/health', '/', '/static/app.css', '/download/abc'):
        r = cliente.get(caminho)
        assert r.headers['x-frame-options'] == 'DENY'
        assert r.headers['x-content-type-options'] == 'nosniff'
        assert 'strict-transport-security' in r.headers
        csp = r.headers['content-security-policy']
        assert "frame-ancestors 'none'" in csp and 'unsafe-inline' not in csp


def test_pagina_sem_script_ou_estilo_inline(cliente):
    html = cliente.get('/', auth=('u', 'p')).text
    assert '<style' not in html and 'style="' not in html
    assert '<script>' not in html and 'onclick' not in html


def test_manutencao(cliente, monkeypatch):
    monkeypatch.setattr(config, 'MANUTENCAO', 'true')
    r = cliente.get('/', auth=('u', 'p'))
    assert r.status_code == 503 and r.headers['retry-after'] == '3600'
    assert cliente.get('/api/pesquisas', auth=('u', 'p')).status_code == 503
    assert cliente.get('/api/health').json()['maintenance'] is True
    assert cliente.get('/static/app.css').status_code == 200


def test_pesquisa_por_json_e_lista_recentes(cliente, monkeypatch):
    monkeypatch.setattr(jobs._fila, 'put', lambda _id: None)
    r = cliente.post('/api/pesquisas', auth=('u', 'p'), json={'itens': [{'descricao': 'Monitor', 'obrigatorios': 'monitor'}]})
    assert r.status_code == 200
    job_id = r.json()['id']
    lista = cliente.get('/api/pesquisas', auth=('u', 'p')).json()['pesquisas']
    assert lista[0]['id'] == job_id and lista[0]['status'] == 'na fila'
    assert cliente.get(f'/api/pesquisas/{job_id}', auth=('u', 'p')).json()['itens_total'] == 1
    assert cliente.get(f'/download/{job_id}').status_code == 404  # ainda não concluída


def test_entrada_invalida(cliente):
    assert cliente.post('/api/pesquisas', auth=('u', 'p'), json={'itens': []}).status_code == 400
    assert cliente.get('/api/pesquisas/../../etc', auth=('u', 'p')).status_code == 404
