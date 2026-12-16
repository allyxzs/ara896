"""Página web: a sala de galeria vista de cima, com ondas animadas."""

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 896 · Arte Sonora — sala de galeria</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #ece5d8; color: #2b2620;
         font-family: Georgia, 'Times New Roman', serif; }
  header { padding: 22px 30px 6px; display: flex; justify-content: space-between;
           align-items: baseline; flex-wrap: wrap; gap: 8px; }
  h1 { margin: 0; font-size: 30px; letter-spacing: .5px; }
  h1 small { display: block; font-size: 14px; font-style: italic;
             color: #7a6c58; font-weight: normal; margin-top: 4px; }
  .sala-num { font-family: monospace; background: #2b2620; color: #e8dcc3;
              padding: 6px 12px; border-radius: 3px; font-size: 13px; }
  main { display: grid; grid-template-columns: minmax(0, 1fr) 300px;
         gap: 22px; padding: 16px 30px 30px; }
  @media (max-width: 880px) { main { grid-template-columns: 1fr; } }
  .planta { background: #f7f2e7; border: 1px solid #cbbfa5;
            box-shadow: 0 10px 28px rgba(60,48,30,.18); padding: 18px; }
  svg { width: 100%; height: auto; display: block; }
  .onda { fill: none; stroke: #b3543f; stroke-width: 1.6;
          transform-origin: center; transform-box: fill-box;
          animation: pulso 3.2s ease-out infinite; }
  .onda.d2 { animation-delay: 1.05s; } .onda.d3 { animation-delay: 2.1s; }
  @keyframes pulso { 0% { transform: scale(.25); opacity: .75; }
                     100% { transform: scale(1.15); opacity: 0; } }
  .placa { background: #fdfaf3; border: 1px solid #d8cbb0; padding: 18px 20px;
           box-shadow: 0 4px 14px rgba(60,48,30,.12); margin-bottom: 18px; }
  .placa h2 { margin: 0 0 4px; font-size: 18px; }
  .placa .tecnica { font-style: italic; color: #7a6c58; font-size: 13px;
                    margin-bottom: 12px; }
  .placa p { font-size: 14px; line-height: 1.5; margin: 0 0 10px; }
  label { display: block; font-size: 13px; margin: 14px 0 4px;
          font-family: monospace; }
  input[type=range] { width: 100%; accent-color: #b3543f; }
  .valor { float: right; font-weight: bold; color: #b3543f; }
  button { margin-top: 18px; width: 100%; padding: 11px; border: 0;
           background: #2e6f6a; color: #f4efe6; font-size: 15px;
           font-family: inherit; cursor: pointer; border-radius: 3px; }
  button:hover { background: #245954; }
  .numeros { display: grid; grid-template-columns: 1fr 1fr; gap: 10px;
             margin-top: 14px; }
  .numero { border-top: 2px solid #c9932b; padding-top: 6px; }
  .numero b { display: block; font-size: 22px; }
  .numero span { font-size: 11px; font-family: monospace; color: #7a6c58;
                 text-transform: uppercase; letter-spacing: .6px; }
  .catalogo { max-height: 300px; overflow: auto; font-family: monospace;
              font-size: 12px; line-height: 1.7; }
  .catalogo .limitado { color: #b3543f; font-weight: bold; }
  footer { padding: 0 30px 26px; font-size: 12.5px; color: #7a6c58;
           font-style: italic; }
</style>
</head>
<body>
<header>
  <h1>Arte Sonora <small>som como matéria — instalação reativa a sensores simulados</small></h1>
  <span class="sala-num">SALA 896 · 127.0.0.1:8960</span>
</header>
<main>
  <section class="planta" aria-label="Planta da sala de galeria">
    <svg id="planta" viewBox="0 0 700 520" role="img"></svg>
  </section>
  <aside>
    <div class="placa">
      <h2 id="titulo">Maré de Dentro</h2>
      <div class="tecnica">sensores simulados, alto-falantes e escala pentatônica · 2026</div>
      <p>Os visitantes atravessam a sala; presença, distância, luz e toque
      disparam notas quantizadas na escala. O ganho cai com o inverso do
      quadrado da distância e o nível estimado nunca passa do teto.</p>
      <label>visitantes na sala <span class="valor" id="v-visitantes">3</span></label>
      <input type="range" id="visitantes" min="1" max="8" step="1" value="3">
      <label>sensibilidade dos sensores <span class="valor" id="v-sens">65%</span></label>
      <input type="range" id="sensibilidade" min="0" max="100" step="5" value="65">
      <label>teto de segurança <span class="valor" id="v-teto">80 dB</span></label>
      <input type="range" id="teto" min="60" max="85" step="1" value="80">
      <button id="recalcular">Remontar a instalação</button>
      <div class="numeros">
        <div class="numero"><b id="n-eventos">–</b><span>eventos</span></div>
        <div class="numero"><b id="n-nivel">–</b><span>nível máx. est.</span></div>
        <div class="numero"><b id="n-limitados">–</b><span>limitados</span></div>
        <div class="numero"><b id="n-freq">–</b><span>faixa de notas</span></div>
      </div>
    </div>
    <div class="placa">
      <h2>Catálogo de eventos</h2>
      <div class="tecnica">cada linha, um som que a sala faria</div>
      <div class="catalogo" id="catalogo">carregando…</div>
    </div>
  </aside>
</main>
<footer>Níveis em dB são estimativas de projeto, não medição — mantenha a
instalação abaixo de limites confortáveis de audição e meça no local antes
de abrir ao público. Tudo roda na sua máquina; nenhum dado sai daqui.</footer>
<script>
const CORES = ['#b3543f','#2e6f6a','#c9932b','#5a4a7a','#7a3b2e','#33691e','#455a64','#8e5b2f'];
function desenhar(r) {
  const cfg = r.config, L = cfg.sala.largura_m, C = cfg.sala.comprimento_m;
  const M = 46, W = 700, H = 520, esc = Math.min((W-2*M)/L, (H-2*M)/C);
  const px = x => M + x*esc, py = y => M + y*esc;
  let s = '';
  s += `<rect x="${px(0)}" y="${py(0)}" width="${L*esc}" height="${C*esc}" fill="#d9b98c" stroke="#2b2620" stroke-width="6"/>`;
  for (let i = 1; i < C*2; i++)
    s += `<line x1="${px(0)}" y1="${py(i/2)}" x2="${px(L)}" y2="${py(i/2)}" stroke="#c4a271"/>`;
  s += `<rect x="${px(L/2-.5)}" y="${py(C)-4}" width="${esc}" height="8" fill="#f7f2e7"/>`;
  s += `<text x="${px(L/2)}" y="${py(C)+24}" text-anchor="middle" font-size="12" fill="#2b2620">porta</text>`;
  cfg.visitantes.forEach((v, i) => {
    const pts = v.trajeto.map(p => px(p[1])+','+py(p[2])).join(' ');
    s += `<polyline points="${pts}" fill="none" stroke="${CORES[i%8]}" stroke-width="2" stroke-dasharray="5 4" opacity=".75"/>`;
    s += `<circle cx="${px(v.trajeto[0][1])}" cy="${py(v.trajeto[0][2])}" r="9" fill="${CORES[i%8]}" stroke="#f7f2e7" stroke-width="2"/>`;
    s += `<text x="${px(v.trajeto[0][1])+12}" y="${py(v.trajeto[0][2])+4}" font-size="12" fill="#2b2620">${v.nome}</text>`;
  });
  cfg.sensores.forEach(sen => {
    s += `<circle cx="${px(sen.x)}" cy="${py(sen.y)}" r="${sen.raio_m*esc}" fill="#2e6f6a" opacity=".07"/>`;
    s += `<rect x="${px(sen.x)-6}" y="${py(sen.y)-6}" width="12" height="12" fill="#2e6f6a" stroke="#f7f2e7"/>`;
    s += `<text x="${px(sen.x)+9}" y="${py(sen.y)-8}" font-size="11" fill="#20514d">${sen.nome} (${sen.tipo})</text>`;
  });
  cfg.alto_falantes.forEach(f => {
    ['','d2','d3'].forEach(d =>
      s += `<circle class="onda ${d}" cx="${px(f.x)}" cy="${py(f.y)}" r="52"/>`);
    s += `<circle cx="${px(f.x)}" cy="${py(f.y)}" r="12" fill="#2b2620"/>`;
    s += `<circle cx="${px(f.x)}" cy="${py(f.y)}" r="5.5" fill="#e8dcc3"/>`;
    s += `<text x="${px(f.x)}" y="${py(f.y)-18}" text-anchor="middle" font-size="12" font-weight="bold" fill="#2b2620">${f.nome}</text>`;
  });
  document.getElementById('planta').innerHTML = s;
  document.getElementById('titulo').textContent = r.nome.split(' — ')[0];
  document.getElementById('n-eventos').textContent = r.resumo.total_eventos;
  document.getElementById('n-nivel').textContent =
    r.resumo.nivel_max_db === null ? '—' : r.resumo.nivel_max_db + ' dB';
  document.getElementById('n-limitados').textContent = r.resumo.eventos_limitados;
  document.getElementById('n-freq').textContent =
    r.resumo.frequencia_min_hz === null ? '—'
      : Math.round(r.resumo.frequencia_min_hz) + '–' + Math.round(r.resumo.frequencia_max_hz) + ' Hz';
  document.getElementById('catalogo').innerHTML = r.eventos.map(e =>
    `${e.tempo_s.toFixed(2)}s · ${e.sensor} (${e.tipo}) · ${e.frequencia_hz} Hz · ` +
    `${e.alto_falante} pan ${e.pan} · ${e.nivel_db_estimado} dB` +
    (e.limitado ? ' <span class="limitado">LIMITADO</span>' : '')).join('<br>')
    || 'nenhum evento — aumente a sensibilidade';
}
async function recalcular() {
  const corpo = {
    visitantes: +document.getElementById('visitantes').value,
    sensibilidade: +document.getElementById('sensibilidade').value / 100,
    teto_db: +document.getElementById('teto').value,
  };
  const resp = await fetch('/api/instalacao', { method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo) });
  desenhar(await resp.json());
}
for (const [id, rotulo, fmt] of [['visitantes','v-visitantes',v=>v],
    ['sensibilidade','v-sens',v=>v+'%'], ['teto','v-teto',v=>v+' dB']])
  document.getElementById(id).addEventListener('input', ev =>
    document.getElementById(rotulo).textContent = fmt(ev.target.value));
document.getElementById('recalcular').addEventListener('click', recalcular);
fetch('/api/demo').then(r => r.json()).then(desenhar);
</script>
</body>
</html>
"""
