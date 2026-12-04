"""Cache das respostas da API do PNCP em SQLite (no volume de dados, sobrevive ao redeploy).

Só o PNCP usa cache. A internet é sempre consultada na hora: o orçamento de site precisa do preço
atual, com data e hora de acesso e print (IN SEGES 65/2021).
"""
import json
import sqlite3
import threading
import time

from . import config


def validade(path):
    """Segundos que a resposta de `path` vale no cache (0 = não guarda)."""
    if '/resultados' in path:
        return config.PNCP_CACHE_RESULTADOS_DIAS * 86400   # preço homologado: raramente muda (pode ser cancelado)
    if '/itens' in path:
        return config.PNCP_CACHE_ITENS_DIAS * 86400        # itens de contratação publicada: praticamente fixos
    if path.startswith('/api/search/'):
        return config.PNCP_CACHE_BUSCA_HORAS * 3600        # busca de editais: entram editais novos todo dia
    return 0


class Cache:
    def __init__(self, caminho):
        self.trava = threading.Lock()
        self.db = sqlite3.connect(caminho, check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS pncp (chave TEXT PRIMARY KEY, dados TEXT NOT NULL, gravado REAL NOT NULL)')
        self.db.commit()

    def ler(self, chave, segundos):
        """Devolve (dados, momento da gravação) se a resposta ainda vale; senão None."""
        if segundos <= 0:
            return None
        with self.trava:
            linha = self.db.execute('SELECT dados, gravado FROM pncp WHERE chave = ?', (chave,)).fetchone()
        if not linha or time.time() - linha[1] > segundos:
            return None
        return json.loads(linha[0]), linha[1]

    def gravar(self, chave, dados, agora=None):
        with self.trava:
            self.db.execute('INSERT OR REPLACE INTO pncp (chave, dados, gravado) VALUES (?, ?, ?)',
                            (chave, json.dumps(dados, ensure_ascii=False), agora or time.time()))
            self.db.commit()

    def limpar(self, segundos):
        """Apaga as respostas gravadas há mais de `segundos`."""
        with self.trava:
            self.db.execute('DELETE FROM pncp WHERE gravado < ?', (time.time() - segundos,))
            self.db.commit()

    def fechar(self):
        with self.trava:
            self.db.close()
