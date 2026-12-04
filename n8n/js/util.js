// Mesa Certa | funções de apoio usadas em todos os nós de código

// Converte o que vem da planilha em número: 0.62, "0.62", "62%", "1,5", "" -> NaN
function num(v) {
  if (v === null || v === undefined || v === '') return NaN;
  if (typeof v === 'number') return v;
  let s = String(v).trim();
  const pct = s.endsWith('%');
  s = s.replace('%', '').replace(',', '.');
  const x = parseFloat(s);
  return pct ? x / 100 : x;
}

// Aba config (parametro | valor) -> { parametro: valor }
function lerConfig(linhas) {
  const cfg = {};
  for (const l of linhas) {
    if (l.parametro) cfg[String(l.parametro).trim()] = l.valor;
  }
  return cfg;
}

// Data e hora de agora no fuso de São Paulo, no formato "2026-12-09 19:42"
function agoraSP() {
  const p = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hour12: false,
  }).formatToParts(new Date()).reduce((o, x) => (o[x.type] = x.value, o), {});
  return `${p.year}-${p.month}-${p.day} ${p.hour === '24' ? '00' : p.hour}:${p.minute}`;
}

function limpar(texto, max) {
  return String(texto ?? '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max);
}
