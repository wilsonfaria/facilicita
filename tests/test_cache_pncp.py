import time

from app import cache, config
from app.pncp import PNCP

RES = '/api/pncp/v1/orgaos/1/compras/2026/1/itens/1/resultados'


def test_validade_por_tipo_de_consulta():
    assert cache.validade(RES) == config.PNCP_CACHE_RESULTADOS_DIAS * 86400
    assert cache.validade('/api/pncp/v1/orgaos/1/compras/2026/1/itens?pagina=1&tamanhoPagina=100') == config.PNCP_CACHE_ITENS_DIAS * 86400
    assert cache.validade('/api/search/?q=nobreak') == config.PNCP_CACHE_BUSCA_HORAS * 3600
    assert cache.validade('/outra') == 0


def test_cache_grava_le_e_vence(tmp_path):
    c = cache.Cache(str(tmp_path / 'c.sqlite3'))
    c.gravar('a', [{'v': 1}])
    assert c.ler('a', 60)[0] == [{'v': 1}]
    c.gravar('b', [1], agora=time.time() - 120)
    assert c.ler('b', 60) is None
    c.limpar(60)
    assert c.ler('b', 10**9) is None and c.ler('a', 60)
    c.fechar()


class _Falso(PNCP):
    def __init__(self, cache_, respostas):
        super().__init__(log=lambda m: None, cache=cache_)
        self.respostas, self.chamadas = respostas, []

    def _get_rede(self, path):
        self.chamadas.append(path)
        return self.respostas.get(path, [])


def test_segunda_leitura_vem_do_cache_e_guarda_a_data_original(tmp_path):
    c = cache.Cache(str(tmp_path / 'c.sqlite3'))
    gravado = time.time() - 3600
    c.gravar(RES, [{'valorUnitarioHomologado': 10}], agora=gravado)
    api = _Falso(c, {})
    assert api.get(RES) == [{'valorUnitarioHomologado': 10}]
    assert api.chamadas == [] and api.do_cache == 1
    assert abs(api.lido_em.timestamp() - gravado) < 1


def test_resposta_vazia_nao_vai_para_o_cache(tmp_path):
    c = cache.Cache(str(tmp_path / 'c.sqlite3'))
    api = _Falso(c, {})
    api.get(RES)
    api.get(RES)
    assert len(api.chamadas) == 2


def test_resposta_da_rede_e_gravada(tmp_path):
    c = cache.Cache(str(tmp_path / 'c.sqlite3'))
    api = _Falso(c, {RES: [{'valorUnitarioHomologado': 5}]})
    api.get(RES)
    api.get(RES)
    assert api.chamadas == [RES] and api.da_rede == 1 and api.do_cache == 1
