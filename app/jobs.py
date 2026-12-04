"""Fila de pesquisas: uma por vez (para não sobrecarregar o PNCP), estado gravado em disco."""
import datetime as dt
import json
import os
import queue
import shutil
import threading
import time
import traceback
import uuid

import httpx

from . import config
from .pipeline import executar

_fila = queue.Queue()
_trava = threading.Lock()


def _pasta(job_id):
    return os.path.join(config.DATA_DIR, 'jobs', job_id)


def _gravar(job):
    p = _pasta(job['id'])
    os.makedirs(p, exist_ok=True)
    tmp = os.path.join(p, 'status.json.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(job, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(p, 'status.json'))


def ler(job_id):
    if not job_id or not all(c in '0123456789abcdef' for c in job_id):
        return None
    try:
        with open(os.path.join(_pasta(job_id), 'status.json'), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def _atualizar(job_id, **campos):
    with _trava:
        job = ler(job_id)
        job.update(campos)
        _gravar(job)
        return job


def criar(itens, origem):
    agora = dt.datetime.now()
    job = {'id': uuid.uuid4().hex + uuid.uuid4().hex[:8], 'status': 'na fila', 'origem': origem, 'criado_em': agora.isoformat(timespec='seconds'),
           'expira_em': (agora + dt.timedelta(days=config.VALIDADE_DIAS)).isoformat(timespec='seconds'),
           'itens_total': len(itens), 'itens_feitos': 0, 'log': [], 'download': None, 'erro': None}
    _gravar(job)
    with open(os.path.join(_pasta(job['id']), 'itens.json'), 'w', encoding='utf-8') as f:
        json.dump(itens, f, ensure_ascii=False)
    _fila.put(job['id'])
    job['posicao_fila'] = _fila.qsize()
    return job


def retomar(job_id):
    """Volta para a fila uma pesquisa que terminou em erro; os itens já pesquisados são reaproveitados.
    Devolve o job, None se não existe, ou levanta ValueError se ela não está em erro."""
    with _trava:
        job = ler(job_id)
        if not job:
            return None
        if job.get('status') != 'erro':
            raise ValueError(f'só pesquisa com erro pode ser retomada (status atual: {job.get("status")})')
        job.update(status='na fila', erro=None)
        _gravar(job)
    _fila.put(job_id)
    job['posicao_fila'] = _fila.qsize()
    return job


def listar(limite=20):
    """Pesquisas mais recentes primeiro (sem o log), para a página."""
    base = os.path.join(config.DATA_DIR, 'jobs')
    if not os.path.isdir(base):
        return []
    out = []
    for j in os.listdir(base):
        job = ler(j)
        if job:
            out.append({k: job.get(k) for k in ('id', 'status', 'origem', 'criado_em', 'expira_em', 'itens_total',
                                                'itens_feitos', 'download', 'erro')})
    return sorted(out, key=lambda x: x.get('criado_em') or '', reverse=True)[:limite]


def _avisar(job):
    if not config.CALLBACK_URL:
        return
    try:
        httpx.post(config.CALLBACK_URL, json={k: job.get(k) for k in ('id', 'status', 'download', 'erro', 'itens_total', 'expira_em')}, timeout=20)
    except Exception:
        pass


def _trabalhar():
    while True:
        job_id = _fila.get()
        job = ler(job_id)
        if not job:
            continue
        log = list(job.get('log') or [])   # na retomada, o registro continua de onde parou
        if log:
            log.append(f'{dt.datetime.now():%H:%M:%S} --- pesquisa retomada ---')

        def registrar(msg, job_id=job_id, log=log):
            log.append(f'{dt.datetime.now():%H:%M:%S} {msg}')
            _atualizar(job_id, log=log[-200:])

        try:
            _atualizar(job_id, status='pesquisando', iniciado_em=dt.datetime.now().isoformat(timespec='seconds'))
            with open(os.path.join(_pasta(job_id), 'itens.json'), encoding='utf-8') as f:
                itens = json.load(f)
            executar(itens, _pasta(job_id), log=registrar, progresso=lambda feito, total, job_id=job_id: _atualizar(job_id, itens_feitos=feito))
            job = _atualizar(job_id, status='concluída', terminado_em=dt.datetime.now().isoformat(timespec='seconds'),
                             download=f'{config.PUBLIC_URL}/download/{job_id}')
        except Exception as e:
            registrar('ERRO: ' + ''.join(traceback.format_exception_only(type(e), e)).strip())
            job = _atualizar(job_id, status='erro', erro=str(e)[:500])
        _avisar(job)


def _limpar():
    """Apaga pesquisas com link vencido (verifica a cada hora)."""
    while True:
        base = os.path.join(config.DATA_DIR, 'jobs')
        agora = dt.datetime.now().isoformat(timespec='seconds')
        if os.path.isdir(base):
            for j in os.listdir(base):
                job = ler(j)
                if job and job.get('expira_em', '9') < agora and job.get('status') in ('concluída', 'erro'):
                    shutil.rmtree(_pasta(j), ignore_errors=True)
        time.sleep(3600)


def iniciar():
    os.makedirs(os.path.join(config.DATA_DIR, 'jobs'), exist_ok=True)
    # pesquisas interrompidas por reinício voltam para a fila
    for j in sorted(os.listdir(os.path.join(config.DATA_DIR, 'jobs'))):
        job = ler(j)
        if job and job.get('status') in ('na fila', 'pesquisando'):
            _atualizar(j, status='na fila')   # os itens já gravados não são refeitos
            _fila.put(j)
    threading.Thread(target=_trabalhar, daemon=True, name='pesquisa').start()
    threading.Thread(target=_limpar, daemon=True, name='limpeza').start()
