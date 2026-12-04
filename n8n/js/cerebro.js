// ============================================================================
// Mesa Certa | cérebro estatístico em JavaScript
// Mesma lógica do mesa_certa.py, para rodar dentro dos nós "Code" do n8n.
// Este bloco é copiado automaticamente para os fluxos por construir_fluxos.py.
// ============================================================================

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

// Chance de falta de cada reserva (regressão logística)
// coef: { intercepto, antecedencia_dias, ..., confirmada }
function probNoShow(r, coef, contexto) {
  const z = coef.intercepto
    + coef.antecedencia_dias * num(r.antecedencia_dias)
    + coef.tamanho_grupo * num(r.tamanho_grupo)
    + coef.primeira_reserva * num(r.primeira_reserva)
    + coef.faltas_anteriores * num(r.faltas_anteriores)
    + coef.fim_de_semana * contexto.fim_de_semana
    + coef.chuva * contexto.chuva
    + coef.confirmada * num(r.confirmada);
  return 1 / (1 + Math.exp(-z));
}

// Distribuição do número de faltas (Poisson-binomial), por programação dinâmica
function distribuicaoFaltas(ps) {
  let dist = [1];
  for (const p of ps) {
    const nova = new Array(dist.length + 1).fill(0);
    for (let k = 0; k < dist.length; k++) {
      nova[k] += dist[k] * (1 - p);   // esta reserva aparece
      nova[k + 1] += dist[k] * p;     // esta reserva falta
    }
    dist = nova;
  }
  return dist; // dist[k] = P(exatamente k faltas)
}

function fatorial(n) { let f = 1; for (let i = 2; i <= n; i++) f *= i; return f; }

// Fila M/M/c com a fórmula de Erlang C
function erlangC(chegadasPorHora, duracaoMin, mesas) {
  const lam = chegadasPorHora, mu = 60 / duracaoMin, c = Math.floor(mesas);
  if (c <= 0) return { estavel: false, mesas: c, ocupacao: Infinity, pEsperar: 1, esperaMediaMin: Infinity, taxaSaidaH: 0 };
  const a = lam / mu, rho = a / c;
  if (rho >= 1) return { estavel: false, mesas: c, ocupacao: rho, pEsperar: 1, esperaMediaMin: Infinity, taxaSaidaH: 0 };
  let soma = 0;
  for (let k = 0; k < c; k++) soma += Math.pow(a, k) / fatorial(k);
  const topo = Math.pow(a, c) / fatorial(c) / (1 - rho);
  const pEsperar = topo / (soma + topo);
  const taxaSaidaH = c * mu - lam;
  return { estavel: true, mesas: c, ocupacao: rho, pEsperar, esperaMediaMin: pEsperar / taxaSaidaH * 60, taxaSaidaH };
}

// Quanto tempo q% dos grupos não ultrapassam (planejamento do turno)
function quantilEsperaMin(res, q) {
  if (!res.estavel) return Infinity;
  if (1 - q >= res.pEsperar) return 0;
  return Math.log(res.pEsperar / (1 - q)) / res.taxaSaidaH * 60;
}

// Quantas mesas reservadas ceder para a fila sem passar do risco aceito
function recomendar(ps, mesasTotal, chegadasPorHora, duracaoMin, riscoMax) {
  const livresBase = mesasTotal - ps.length;
  const dist = distribuicaoFaltas(ps);
  const opcoes = [];
  let acumulado = 0;
  for (let k = 0; k <= ps.length; k++) {
    const risco = k === 0 ? 0 : acumulado;   // P(faltas < k)
    const fila = erlangC(chegadasPorHora, duracaoMin, livresBase + k);
    opcoes.push({
      mesas_cedidas: k,
      mesas_para_fila: livresBase + k,
      risco,
      estavel: fila.estavel,
      espera_media_min: fila.esperaMediaMin,
      espera_p80_min: quantilEsperaMin(fila, 0.8),
    });
    acumulado += dist[k];
  }
  const dentro = opcoes.filter(o => o.risco <= riscoMax);
  const estaveis = dentro.filter(o => o.estavel);
  let escolha, alerta = null;
  if (estaveis.length === 0) {
    escolha = dentro[dentro.length - 1];
    alerta = 'Fila instável mesmo cedendo mesas dentro do risco aceito: pare de aceitar grupos sem reserva ou ofereça reserva em outro horário.';
  } else {
    const melhor = Math.min(...estaveis.map(o => o.espera_media_min));
    escolha = estaveis.find(o => o.espera_media_min <= melhor + 1);
  }
  return {
    reservas: ps.length,
    faltas_esperadas: ps.reduce((s, p) => s + p, 0),
    mesas_livres_sem_ceder: livresBase,
    recomendacao: escolha,
    sem_ceder: opcoes[0],
    alerta,
    opcoes,
  };
}

// Espera de quem entra AGORA na fila, sabendo quantos grupos estão na frente.
// Se há gente esperando, todas as mesas da fila estão ocupadas. Cada mesa libera
// em média a cada "duracao" minutos, então c mesas liberam uma vaga a cada duracao/c.
// Com n grupos na frente, a espera é a soma de n+1 desses intervalos:
// uma distribuição Erlang(n+1, c/duracao). Média = (n+1) * duracao / c.
function esperaNaFila(nNaFrente, mesas, duracaoMin) {
  const c = Math.max(1, Math.floor(mesas));
  const k = nNaFrente + 1;
  const taxa = c / duracaoMin; // vagas por minuto
  const cdf = t => {
    let s = 0, termo = 1;
    for (let i = 0; i < k; i++) { if (i > 0) termo *= (taxa * t) / i; s += termo; }
    return 1 - Math.exp(-taxa * t) * s;
  };
  const quantil = q => {
    let lo = 0, hi = 10 * k / taxa;
    for (let it = 0; it < 80; it++) { const m = (lo + hi) / 2; if (cdf(m) < q) lo = m; else hi = m; }
    return (lo + hi) / 2;
  };
  return {
    posicao: k,
    minutos_por_vaga: duracaoMin / c,
    media_min: k / taxa,
    p20_min: quantil(0.2),
    p80_min: quantil(0.8),
  };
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
