import { workflow, node, trigger, sticky, ifElse, expr } from '@n8n/workflow-sdk';

const formFila = trigger({
  type: 'n8n-nodes-base.formTrigger', version: 2.7,
  config: {
    name: "Formul\u00e1rio da fila", position: [240, 300],
    parameters: {
      formTitle: "Fila de espera",
      formDescription: "Cantina Exemplo. Entre na fila pelo celular e veja quanto tempo deve esperar.",
      formFields: { values: [{"fieldLabel": "Seu nome", "fieldName": "nome", "fieldType": "text", "requiredField": true, "placeholder": "Ex.: Bruno"}, {"fieldLabel": "Quantas pessoas?", "fieldName": "pessoas", "fieldType": "number", "requiredField": true, "placeholder": "2"}, {"fieldLabel": "Hor\u00e1rio", "fieldName": "turno", "fieldType": "dropdown", "requiredField": true, "fieldOptions": {"values": [{"option": "19:00"}, {"option": "20:00"}, {"option": "21:00"}]}, "defaultValue": "20:00"}] },
      responseMode: 'lastNode',
      options: { path: 'mesa-certa-fila', buttonLabel: "Entrar na fila", appendAttribution: false }
    }
  },
  output: [{ nome: 'Bruno', pessoas: 3, turno: '20:00' }]
});
const lerConfig4 = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Ler config", position: [500, 300],
    parameters: { resource: 'sheet', operation: 'read', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'config' }, filtersUI: {}, options: {} },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ parametro: 'mesas_total', valor: 20, descricao: '' }, { parametro: 'url_n8n', valor: '', descricao: '' }]
});
const lerReservas4 = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Ler reservas", position: [760, 300], executeOnce: true,
    parameters: { resource: 'sheet', operation: 'read', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'reservas' }, filtersUI: {}, options: {} },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ id_reserva: 'N009', nome: 'Lia', turno: '20:00', tamanho_grupo: 6, antecedencia_dias: 21, primeira_reserva: 0, faltas_anteriores: 2, confirmada: 0, status: 'pendente', confirmacao_enviada_em: '', p_no_show: 0.62 }]
});
const lerFila = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Ler fila", position: [1020, 300], executeOnce: true, alwaysOutputData: true,
    parameters: { resource: 'sheet', operation: 'read', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'fila' }, filtersUI: {}, options: {} },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ id_grupo: 'F001', turno: '20:00', status: 'esperando' }]
});
const calcularEspera = node({
  type: 'n8n-nodes-base.code', version: 2,
  config: { name: "Calcular espera", position: [1280, 300], parameters: { mode: 'runOnceForAllItems', language: 'javaScript', jsCode: "// Mesa Certa | fun\u00e7\u00f5es de apoio usadas em todos os n\u00f3s de c\u00f3digo\n\n// Converte o que vem da planilha em n\u00famero: 0.62, \"0.62\", \"62%\", \"1,5\", \"\" -> NaN\nfunction num(v) {\n  if (v === null || v === undefined || v === '') return NaN;\n  if (typeof v === 'number') return v;\n  let s = String(v).trim();\n  const pct = s.endsWith('%');\n  s = s.replace('%', '').replace(',', '.');\n  const x = parseFloat(s);\n  return pct ? x / 100 : x;\n}\n\n// Aba config (parametro | valor) -> { parametro: valor }\nfunction lerConfig(linhas) {\n  const cfg = {};\n  for (const l of linhas) {\n    if (l.parametro) cfg[String(l.parametro).trim()] = l.valor;\n  }\n  return cfg;\n}\n\n// Data e hora de agora no fuso de S\u00e3o Paulo, no formato \"2026-12-09 19:42\"\nfunction agoraSP() {\n  const p = new Intl.DateTimeFormat('en-CA', {\n    timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',\n    hour: '2-digit', minute: '2-digit', hour12: false,\n  }).formatToParts(new Date()).reduce((o, x) => (o[x.type] = x.value, o), {});\n  return `${p.year}-${p.month}-${p.day} ${p.hour === '24' ? '00' : p.hour}:${p.minute}`;\n}\n\nfunction limpar(texto, max) {\n  return String(texto ?? '').replace(/[\\u0000-\\u001f]/g, ' ').trim().slice(0, max);\n}\n\n// Mesa Certa | estat\u00edstica em JavaScript (mesma l\u00f3gica do mesa_certa.py)\n\n// Chance de falta de cada reserva (regress\u00e3o log\u00edstica)\n// coef: { intercepto, antecedencia_dias, ..., confirmada }\nfunction probNoShow(r, coef, contexto) {\n  const z = coef.intercepto\n    + coef.antecedencia_dias * num(r.antecedencia_dias)\n    + coef.tamanho_grupo * num(r.tamanho_grupo)\n    + coef.primeira_reserva * num(r.primeira_reserva)\n    + coef.faltas_anteriores * num(r.faltas_anteriores)\n    + coef.fim_de_semana * contexto.fim_de_semana\n    + coef.chuva * contexto.chuva\n    + coef.confirmada * num(r.confirmada);\n  return 1 / (1 + Math.exp(-z));\n}\n\n// Distribui\u00e7\u00e3o do n\u00famero de faltas (Poisson-binomial), por programa\u00e7\u00e3o din\u00e2mica\nfunction distribuicaoFaltas(ps) {\n  let dist = [1];\n  for (const p of ps) {\n    const nova = new Array(dist.length + 1).fill(0);\n    for (let k = 0; k < dist.length; k++) {\n      nova[k] += dist[k] * (1 - p);   // esta reserva aparece\n      nova[k + 1] += dist[k] * p;     // esta reserva falta\n    }\n    dist = nova;\n  }\n  return dist; // dist[k] = P(exatamente k faltas)\n}\n\nfunction fatorial(n) { let f = 1; for (let i = 2; i <= n; i++) f *= i; return f; }\n\n// Fila M/M/c com a f\u00f3rmula de Erlang C\nfunction erlangC(chegadasPorHora, duracaoMin, mesas) {\n  const lam = chegadasPorHora, mu = 60 / duracaoMin, c = Math.floor(mesas);\n  if (c <= 0) return { estavel: false, mesas: c, ocupacao: Infinity, pEsperar: 1, esperaMediaMin: Infinity, taxaSaidaH: 0 };\n  const a = lam / mu, rho = a / c;\n  if (rho >= 1) return { estavel: false, mesas: c, ocupacao: rho, pEsperar: 1, esperaMediaMin: Infinity, taxaSaidaH: 0 };\n  let soma = 0;\n  for (let k = 0; k < c; k++) soma += Math.pow(a, k) / fatorial(k);\n  const topo = Math.pow(a, c) / fatorial(c) / (1 - rho);\n  const pEsperar = topo / (soma + topo);\n  const taxaSaidaH = c * mu - lam;\n  return { estavel: true, mesas: c, ocupacao: rho, pEsperar, esperaMediaMin: pEsperar / taxaSaidaH * 60, taxaSaidaH };\n}\n\n// Quanto tempo q% dos grupos n\u00e3o ultrapassam (planejamento do turno)\nfunction quantilEsperaMin(res, q) {\n  if (!res.estavel) return Infinity;\n  if (1 - q >= res.pEsperar) return 0;\n  return Math.log(res.pEsperar / (1 - q)) / res.taxaSaidaH * 60;\n}\n\n// Quantas mesas reservadas ceder para a fila sem passar do risco aceito\nfunction recomendar(ps, mesasTotal, chegadasPorHora, duracaoMin, riscoMax) {\n  const livresBase = mesasTotal - ps.length;\n  const dist = distribuicaoFaltas(ps);\n  const opcoes = [];\n  let acumulado = 0;\n  for (let k = 0; k <= ps.length; k++) {\n    const risco = k === 0 ? 0 : acumulado;   // P(faltas < k)\n    const fila = erlangC(chegadasPorHora, duracaoMin, livresBase + k);\n    opcoes.push({\n      mesas_cedidas: k,\n      mesas_para_fila: livresBase + k,\n      risco,\n      estavel: fila.estavel,\n      espera_media_min: fila.esperaMediaMin,\n      espera_p80_min: quantilEsperaMin(fila, 0.8),\n    });\n    acumulado += dist[k];\n  }\n  const dentro = opcoes.filter(o => o.risco <= riscoMax);\n  const estaveis = dentro.filter(o => o.estavel);\n  let escolha, alerta = null;\n  if (estaveis.length === 0) {\n    escolha = dentro[dentro.length - 1];\n    alerta = 'Fila inst\u00e1vel mesmo cedendo mesas dentro do risco aceito: pare de aceitar grupos sem reserva ou ofere\u00e7a reserva em outro hor\u00e1rio.';\n  } else {\n    const melhor = Math.min(...estaveis.map(o => o.espera_media_min));\n    escolha = estaveis.find(o => o.espera_media_min <= melhor + 1);\n  }\n  return {\n    reservas: ps.length,\n    faltas_esperadas: ps.reduce((s, p) => s + p, 0),\n    mesas_livres_sem_ceder: livresBase,\n    recomendacao: escolha,\n    sem_ceder: opcoes[0],\n    alerta,\n    opcoes,\n  };\n}\n\n// Espera de quem entra AGORA na fila, sabendo quantos grupos est\u00e3o na frente.\n// Se h\u00e1 gente esperando, todas as mesas da fila est\u00e3o ocupadas. Cada mesa libera\n// em m\u00e9dia a cada \"duracao\" minutos, ent\u00e3o c mesas liberam uma vaga a cada duracao/c.\n// Com n grupos na frente, a espera \u00e9 a soma de n+1 desses intervalos:\n// uma distribui\u00e7\u00e3o Erlang(n+1, c/duracao). M\u00e9dia = (n+1) * duracao / c.\nfunction esperaNaFila(nNaFrente, mesas, duracaoMin) {\n  const c = Math.max(1, Math.floor(mesas));\n  const k = nNaFrente + 1;\n  const taxa = c / duracaoMin; // vagas por minuto\n  const cdf = t => {\n    let s = 0, termo = 1;\n    for (let i = 0; i < k; i++) { if (i > 0) termo *= (taxa * t) / i; s += termo; }\n    return 1 - Math.exp(-taxa * t) * s;\n  };\n  const quantil = q => {\n    let lo = 0, hi = 10 * k / taxa;\n    for (let it = 0; it < 80; it++) { const m = (lo + hi) / 2; if (cdf(m) < q) lo = m; else hi = m; }\n    return (lo + hi) / 2;\n  };\n  return {\n    posicao: k,\n    minutos_por_vaga: duracaoMin / c,\n    media_min: k / taxa,\n    p20_min: quantil(0.2),\n    p80_min: quantil(0.8),\n  };\n}\n\n\n// Fluxo 4 | Calcular a espera de quem est\u00e1 entrando na fila\n// 1) Usa as reservas do turno (com a chance de falta calculada pela planilha) para decidir\n//    quantas mesas o restaurante pode ceder \u00e0 fila, dentro do risco aceito.\n// 2) Com essas mesas e os grupos que j\u00e1 est\u00e3o esperando, estima a espera de quem chega agora.\n\nconst f = $('Formul\u00e1rio da fila').first().json;\nconst cfg = lerConfig($('Ler config').all().map(i => i.json));\n\nconst nome = limpar(f.nome, 40) || 'Cliente';\nconst turno = ['19:00', '20:00', '21:00'].includes(String(f.turno)) ? String(f.turno) : '20:00';\nlet pessoas = Math.round(num(f.pessoas));\nif (!(pessoas >= 1)) pessoas = 2;\npessoas = Math.min(pessoas, 20);\n\nconst mesasTotal = num(cfg.mesas_total);\nconst duracao = num(cfg.duracao_media_min);\nconst chegadas = num(cfg['chegadas_' + turno.slice(0, 2) + 'h']);\nconst riscoMax = num(cfg.risco_max);\n\nconst reservasTurno = $('Ler reservas').all().map(i => i.json)\n  .filter(r => r.id_reserva && String(r.turno) === turno && !['cancelada', 'faltou'].includes(r.status));\n// Quem j\u00e1 chegou (marcado no painel da recep\u00e7\u00e3o) n\u00e3o tem mais chance de faltar.\nconst ps = reservasTurno.map(r => r.status === 'chegou' ? 0 : num(r.p_no_show)).filter(p => !isNaN(p));\nconst rec = recomendar(ps, mesasTotal, chegadas, duracao, riscoMax);\nconst mesasFila = rec.recomendacao.mesas_para_fila;\n\nconst naFrente = $('Ler fila').all().map(i => i.json)\n  .filter(g => g.id_grupo && String(g.turno) === turno && g.status === 'esperando').length;\nconst e = esperaNaFila(naFrente, mesasFila, duracao);\n\nconst de = Math.max(0, Math.round(e.p20_min));\nconst ate = Math.max(de + 1, Math.round(e.p80_min));\nconst raiz = String(cfg.url_n8n || '').replace(/\\/+$/, '');\n\nlet mensagem = `<b>${nome}, voc\u00ea \u00e9 o ${e.posicao}\u00ba grupo da fila das ${turno}.</b><br><br>` +\n  `Com ${mesasFila} mesas atendendo a fila, uma mesa costuma liberar a cada ${Math.round(e.minutos_por_vaga)} minutos.<br>` +\n  `<b>Espera estimada: de ${de} a ${ate} minutos.</b><br><br>Avisaremos quando sua mesa estiver pronta.`;\nif (ate > 20 && raiz) {\n  mensagem += `<br><br>Prefere n\u00e3o esperar? <a href=\"${raiz}/form/mesa-certa-reserva\" target=\"_blank\">Reserve um hor\u00e1rio pelo Comer Fora</a>.`;\n}\n\nreturn [{\n  json: {\n    id_grupo: 'F' + String(Date.now()).slice(-6),\n    nome,\n    tamanho_grupo: pessoas,\n    turno,\n    entrou_em: agoraSP(),\n    espera_estimada_min: Math.round(e.media_min),\n    espera_ate_min: ate,\n    status: 'esperando',\n    origem: 'app',\n    detalhes: {\n      mensagem_cliente: mensagem,\n      mesas_cedidas: rec.recomendacao.mesas_cedidas,\n      mesas_para_fila: mesasFila,\n      grupos_na_frente: naFrente,\n    },\n  },\n}];\n" } },
  output: [{ id_grupo: 'F123456', nome: 'Bruno', tamanho_grupo: 3, turno: '20:00', entrou_em: '2026-12-09 20:05', espera_estimada_min: 25, espera_ate_min: 36, status: 'esperando', origem: 'app', detalhes: { mensagem_cliente: 'Você é o 3º grupo', mesas_cedidas: 1, mesas_para_fila: 9, grupos_na_frente: 2 } }]
});
const salvarFila = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Salvar na fila", position: [1540, 300],
    parameters: {
      resource: 'sheet', operation: 'append', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'fila' },
      columns: { mappingMode: 'autoMapInputData', value: {}, schema: [] },
      options: { cellFormat: 'RAW', handlingExtraData: 'ignoreIt', useAppend: true }
    },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ id_grupo: 'F123456' }]
});
const telaFila = node({
  type: 'n8n-nodes-base.form', version: 2.6,
  config: {
    name: "Tela da fila", position: [1800, 300],
    parameters: { operation: 'completion', respondWith: 'text', completionTitle: "Voc\u00ea est\u00e1 na fila", completionMessage: expr("{{ $('Calcular espera').first().json.detalhes.mensagem_cliente }}"), options: { appendAttribution: false } }
  },
  output: [{}]
});
const nota4 = sticky("## Fila com estat\u00edstica\n1) Com a chance de falta de cada reserva (Poisson-binomial), decide quantas mesas ceder \u00e0 fila sem passar do risco da config.\n2) Com n grupos na frente e c mesas, a espera \u00e9 Erlang(n+1): m\u00e9dia (n+1) x dura\u00e7\u00e3o / c. A tela mostra a faixa entre os percentis 20 e 80.", [lerConfig4, lerReservas4, lerFila, calcularEspera], { color: 6 });

export default workflow('mesa-certa-4', 'Mesa Certa 4 | Entrar na fila', { settings: { timezone: 'America/Sao_Paulo', executionOrder: 'v1', saveManualExecutions: true } })
  .add(formFila).to(lerConfig4).to(lerReservas4).to(lerFila).to(calcularEspera).to(salvarFila).to(telaFila)
  .add(nota4)
  .group('Leitura da planilha', [lerConfig4, lerReservas4, lerFila], { description: 'Lê a configuração, as reservas do turno (com a chance de falta) e quem já está na fila' });
