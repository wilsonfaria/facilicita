"""API e página web do facilicita."""
import os
import re
import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles

from . import config, jobs
from .itens import de_csv, de_texto, validar


@asynccontextmanager
async def _ciclo(_app):
    jobs.iniciar()  # fila de pesquisas e limpeza de links vencidos
    yield


app = FastAPI(title='facilicita — pesquisa de preços', docs_url=None, redoc_url=None, openapi_url=None, lifespan=_ciclo)
_basic = HTTPBasic(auto_error=False)
AQUI = os.path.dirname(os.path.abspath(__file__))
ESTATICO = os.path.join(AQUI, 'static')

# Mesmos headers do site-stack (server.mjs). A página não tem script nem estilo inline,
# então a CSP fica só com 'self'.
HEADERS_SEGURANCA = {
    'Strict-Transport-Security': 'max-age=63072000; includeSubDomains',
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'strict-origin-when-cross-origin',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=()',
    'Cross-Origin-Opener-Policy': 'same-origin',
    'Content-Security-Policy': ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                "font-src 'self'; connect-src 'self'; form-action 'self'; object-src 'none'; "
                                "base-uri 'self'; frame-ancestors 'none'"),
}
LIVRES_NA_MANUTENCAO = ('/api/health', '/saude', '/static/')


def em_manutencao():
    return bool(re.fullmatch(r'1|true|on', config.MANUTENCAO.strip(), re.I))


@app.middleware('http')
async def borda(request: Request, call_next):
    """Headers de segurança em todas as respostas e modo manutenção (MAINTENANCE_MODE)."""
    if em_manutencao() and not request.url.path.startswith(LIVRES_NA_MANUTENCAO):
        if request.url.path.startswith('/api/'):
            resp = JSONResponse({'detail': 'em manutenção'}, status_code=503)
        else:
            with open(os.path.join(ESTATICO, 'manutencao.html'), encoding='utf-8') as f:
                resp = HTMLResponse(f.read(), status_code=503)
        resp.headers.update({'Retry-After': '3600', 'Cache-Control': 'no-store'})
    else:
        resp = await call_next(request)
    resp.headers.update(HEADERS_SEGURANCA)
    return resp


def autenticar(cred: HTTPBasicCredentials = Depends(_basic)):
    if not config.APP_USER:
        return
    ok = cred and secrets.compare_digest(cred.username.encode(), config.APP_USER.encode()) \
        and secrets.compare_digest(cred.password.encode(), config.APP_PASS.encode())
    if not ok:
        raise HTTPException(401, 'login necessário', headers={'WWW-Authenticate': 'Basic realm="facilicita"'})


app.mount('/static', StaticFiles(directory=ESTATICO), name='static')


@app.get('/', response_class=HTMLResponse, dependencies=[Depends(autenticar)])
def pagina():
    with open(os.path.join(ESTATICO, 'index.html'), encoding='utf-8') as f:
        return HTMLResponse(f.read(), headers={'Cache-Control': 'no-store'})


@app.get('/modelo.csv', dependencies=[Depends(autenticar)])
def modelo():
    return FileResponse(os.path.join(os.path.dirname(AQUI), 'itens_exemplo.csv'), filename='itens_modelo.csv', media_type='text/csv')


@app.post('/api/pesquisas', dependencies=[Depends(autenticar)])
async def nova_pesquisa(request: Request, arquivo: UploadFile | None = File(None), texto: str | None = Form(None)):
    """Aceita: CSV (campo 'arquivo'), texto do descritivo (campo 'texto') ou JSON {"itens": [...]}."""
    try:
        if request.headers.get('content-type', '').startswith('application/json'):
            corpo = await request.json()
            itens, origem = validar(corpo.get('itens') if isinstance(corpo, dict) else corpo), 'json'
        elif arquivo is not None and arquivo.filename:
            itens, origem = de_csv(await arquivo.read()), 'csv'
        elif texto and texto.strip():
            itens, origem = de_texto(texto), 'texto'
        else:
            raise ValueError('envie um CSV, um texto ou um JSON com itens')
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f'falha ao preparar os itens: {e.__class__.__name__}') from e
    job = jobs.criar(itens, origem)
    return {'id': job['id'], 'status': job['status'], 'itens': len(itens), 'posicao_fila': job['posicao_fila'],
            'acompanhar': f'{config.PUBLIC_URL}/api/pesquisas/{job["id"]}'}


@app.get('/api/pesquisas', dependencies=[Depends(autenticar)])
def recentes():
    return {'pesquisas': jobs.listar()}


@app.get('/api/pesquisas/{job_id}', dependencies=[Depends(autenticar)])
def estado(job_id: str):
    job = jobs.ler(job_id)
    if not job:
        raise HTTPException(404, 'pesquisa não encontrada')
    job = dict(job)
    job['log'] = job.get('log', [])[-15:]
    return job


@app.post('/api/pesquisas/{job_id}/retomar', dependencies=[Depends(autenticar)])
def retomar(job_id: str):
    """Retoma uma pesquisa que terminou em erro, do item em que parou."""
    try:
        job = jobs.retomar(job_id)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    if not job:
        raise HTTPException(404, 'pesquisa não encontrada')
    return {'id': job['id'], 'status': job['status'], 'itens_feitos': job.get('itens_feitos', 0),
            'posicao_fila': job['posicao_fila']}


@app.get('/download/{job_id}')
def download(job_id: str):
    """Link de download: o próprio identificador (longo e aleatório) é a chave; vale até expirar."""
    job = jobs.ler(job_id)
    if not job or job.get('status') != 'concluída':
        raise HTTPException(404, 'arquivo não encontrado ou expirado')
    caminho = os.path.join(config.DATA_DIR, 'jobs', job_id, 'pesquisa_de_precos.zip')
    if not os.path.exists(caminho):
        raise HTTPException(404, 'arquivo não encontrado ou expirado')
    return FileResponse(caminho, filename=f'pesquisa_de_precos_{job["criado_em"][:10]}.zip', media_type='application/zip')


@app.get('/api/health')
def health():
    return {'status': 'ok', 'maintenance': em_manutencao()}


@app.get('/saude')
def saude():
    return {'ok': True}
