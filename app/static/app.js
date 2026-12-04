// Página do facilicita: envio (CSV ou texto), acompanhamento e pesquisas recentes.
// Sem innerHTML com dados do servidor: todo texto entra por textContent.
const $ = (id) => document.getElementById(id);
const ROTULO = { 'na fila': 'Na fila', pesquisando: 'Pesquisando', 'concluída': 'Concluída', erro: 'Erro' };
let aba = 'csv';
let timer = null;
let atual = null;

const dataHora = (iso) => {
  if (!iso) return '';
  const [d, h = ''] = iso.split('T');
  const [a, m, dia] = d.split('-');
  return `${dia}/${m}/${a} ${h.slice(0, 5)}`;
};

function mostrar(el, texto) {
  el.textContent = texto || '';
  el.hidden = !texto;
}

function selo(el, status) {
  el.dataset.status = status;
  el.textContent = ROTULO[status] || status;
}

// Abas (padrão WAI-ARIA: setas trocam a aba)
const abas = [...document.querySelectorAll('[role="tab"]')];
function escolherAba(tab) {
  aba = tab.id === 'tab-csv' ? 'csv' : 'texto';
  for (const t of abas) {
    const sel = t === tab;
    t.setAttribute('aria-selected', String(sel));
    t.tabIndex = sel ? 0 : -1;
    $(t.getAttribute('aria-controls')).hidden = !sel;
  }
}
for (const t of abas) {
  t.addEventListener('click', () => escolherAba(t));
  t.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    const outra = abas[(abas.indexOf(t) + 1) % abas.length];
    escolherAba(outra);
    outra.focus();
  });
}

// Arquivo: clique ou arrastar
const soltar = $('soltar');
function mostrarArquivo() {
  const f = $('arquivo').files[0];
  mostrar($('arquivo-nome'), f ? `${f.name} (${Math.ceil(f.size / 1024)} KB)` : '');
}
$('arquivo').addEventListener('change', mostrarArquivo);
for (const ev of ['dragenter', 'dragover']) {
  soltar.addEventListener(ev, (e) => {
    e.preventDefault();
    soltar.classList.add('arrastando');
  });
}
for (const ev of ['dragleave', 'drop']) soltar.addEventListener(ev, () => soltar.classList.remove('arrastando'));
soltar.addEventListener('drop', (e) => {
  e.preventDefault();
  if (e.dataTransfer.files.length) {
    $('arquivo').files = e.dataTransfer.files;
    mostrarArquivo();
  }
});

$('texto').addEventListener('input', () => {
  $('contador').textContent = $('texto').value.length.toLocaleString('pt-BR');
});

// Envio
$('enviar').addEventListener('click', async () => {
  mostrar($('erro'), '');
  const fd = new FormData();
  if (aba === 'csv') {
    if (!$('arquivo').files[0]) return mostrar($('erro'), 'Escolha um arquivo CSV.');
    fd.append('arquivo', $('arquivo').files[0]);
  } else {
    if (!$('texto').value.trim()) return mostrar($('erro'), 'Cole o texto do descritivo.');
    fd.append('texto', $('texto').value);
  }
  const btn = $('enviar');
  btn.disabled = true;
  btn.textContent = aba === 'texto' ? 'Organizando os itens...' : 'Enviando...';
  try {
    const r = await fetch('api/pesquisas', { method: 'POST', body: fd });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.detail || `falha ao enviar (${r.status})`);
    history.replaceState(null, '', '#' + d.id);
    acompanhar(d.id);
    carregarRecentes();
  } catch (e) {
    mostrar($('erro'), e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Pesquisar preços';
  }
});

$('nova').addEventListener('click', () => {
  clearTimeout(timer);
  atual = null;
  history.replaceState(null, '', location.pathname);
  $('andamento').hidden = true;
  $('formulario').hidden = false;
  $('arquivo').value = '';
  mostrarArquivo();
  $('formulario').scrollIntoView({ behavior: 'smooth', block: 'start' });
});

// Acompanhamento
async function acompanhar(id) {
  clearTimeout(timer);
  atual = id;
  $('formulario').hidden = true;
  $('andamento').hidden = false;
  let j;
  try {
    const r = await fetch('api/pesquisas/' + id);
    if (!r.ok) {
      selo($('status'), 'erro');
      $('status').textContent = 'Não encontrada';
      mostrar($('erro-pesquisa'), 'Esta pesquisa não existe mais ou o link expirou.');
      return;
    }
    j = await r.json();
  } catch {
    timer = setTimeout(() => acompanhar(id), 10000);
    return;
  }
  if (atual !== id) return;
  selo($('status'), j.status);
  $('feitos').textContent = j.itens_feitos;
  $('total').textContent = j.itens_total;
  $('enviada').textContent = 'Enviada em ' + dataHora(j.criado_em);
  const pct = j.itens_total ? Math.round((100 * j.itens_feitos) / j.itens_total) : 0;
  $('progresso').style.width = pct + '%';
  $('barra').setAttribute('aria-valuenow', String(pct));
  const log = $('log');
  const noFim = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
  log.textContent = (j.log || []).join('\n');
  if (noFim) log.scrollTop = log.scrollHeight;
  $('pronto').hidden = j.status !== 'concluída';
  mostrar($('erro-pesquisa'), j.status === 'erro' ? 'Erro: ' + (j.erro || 'falha na pesquisa') : '');
  $('retomar').hidden = j.status !== 'erro';
  $('retomar').disabled = false;
  if (j.status === 'concluída') {
    $('link').href = j.download;
    $('validade').textContent = 'Disponível até ' + dataHora(j.expira_em) + '. O link funciona sem login.';
    carregarRecentes();
    return;
  }
  if (j.status === 'erro') {
    $('detalhes').open = true;
    carregarRecentes();
    return;
  }
  timer = setTimeout(() => acompanhar(id), 5000);
}

// Retomar pesquisa com erro: os itens já pesquisados são reaproveitados
$('retomar').addEventListener('click', async () => {
  if (!atual) return;
  const id = atual;
  $('retomar').disabled = true;
  try {
    const r = await fetch('api/pesquisas/' + id + '/retomar', { method: 'POST' });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.detail || `falha ao retomar (${r.status})`);
    acompanhar(id);
  } catch (e) {
    $('retomar').disabled = false;
    mostrar($('erro-pesquisa'), e.message);
  }
});

// Pesquisas recentes
async function carregarRecentes() {
  let lista = [];
  try {
    const r = await fetch('api/pesquisas');
    if (r.ok) lista = (await r.json()).pesquisas || [];
  } catch {
    return;
  }
  const ul = $('recentes');
  ul.replaceChildren();
  $('sem-recentes').hidden = lista.length > 0;
  for (const p of lista) {
    const li = document.createElement('li');
    const info = document.createElement('a');
    info.className = 'abrir';
    info.href = '#' + p.id;
    info.addEventListener('click', (e) => {
      e.preventDefault();
      history.replaceState(null, '', '#' + p.id);
      acompanhar(p.id);
      $('andamento').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    const quando = document.createElement('span');
    quando.className = 'quando';
    quando.textContent = dataHora(p.criado_em);
    const detalhe = document.createElement('span');
    detalhe.className = 'detalhe';
    const origem = { csv: 'CSV', texto: 'descritivo', json: 'API' }[p.origem] || p.origem || '';
    detalhe.textContent = `${p.itens_total} ${p.itens_total === 1 ? 'item' : 'itens'} · ${origem}`;
    info.append(quando, detalhe);
    const s = document.createElement('span');
    s.className = 'selo';
    selo(s, p.status);
    li.append(info, s);
    ul.append(li);
  }
}

$('atualizar').addEventListener('click', carregarRecentes);
carregarRecentes();
if (location.hash.length > 10) acompanhar(location.hash.slice(1));
