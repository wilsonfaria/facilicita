"""API e página web do facilicita."""
import os
import secrets

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from . import config, jobs
from .itens import de_csv, de_texto, validar

app = FastAPI(title='facilicita — pesquisa de preços', docs_url=None, redoc_url=None)
_basic = HTTPBasic(auto_error=False)
AQUI = os.path.dirname(os.path.abspath(__file__))


def autenticar(cred: HTTPBasicCredentials = Depends(_basic)):
    if not config.APP_USER:
        return
    ok = cred and secrets.compare_digest(cred.username.encode(), config.APP_USER.encode()) \
        and secrets.compare_digest(cred.password.encode(), config.APP_PASS.encode())
    if not ok:
        raise HTTPException(401, 'login necessário', headers={'WWW-Authenticate': 'Basic realm="facilicita"'})


@app.on_event('startup')
def _startup():
    jobs.iniciar()


@app.get('/', response_class=HTMLResponse, dependencies=[Depends(autenticar)])
def pagina():
    with open(os.path.join(AQUI, 'static', 'index.html'), encoding='utf-8') as f:
        return f.read()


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
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f'falha ao preparar os itens: {e.__class__.__name__}')
    job = jobs.criar(itens, origem)
    return {'id': job['id'], 'status': job['status'], 'itens': len(itens), 'posicao_fila': job['posicao_fila'],
            'acompanhar': f'{config.PUBLIC_URL}/api/pesquisas/{job["id"]}'}


@app.get('/api/pesquisas/{job_id}', dependencies=[Depends(autenticar)])
def estado(job_id: str):
    job = jobs.ler(job_id)
    if not job:
        raise HTTPException(404, 'pesquisa não encontrada')
    job = dict(job); job['log'] = job.get('log', [])[-15:]
    return job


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


@app.get('/saude')
def saude():
    return {'ok': True}
