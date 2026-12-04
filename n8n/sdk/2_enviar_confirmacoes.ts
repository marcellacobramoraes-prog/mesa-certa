import { workflow, node, trigger, sticky, ifElse, expr } from '@n8n/workflow-sdk';

const abrirConfirmacoes = trigger({
  type: 'n8n-nodes-base.webhook', version: 2.2,
  config: { name: 'Abrir confirmações', position: [240, 300], parameters: { httpMethod: 'GET', path: 'mesa-certa-confirmacoes', responseMode: 'responseNode', options: {} } },
  output: [{ headers: { host: 'exemplo.app.n8n.cloud' }, query: { turno: '20:00' }, params: {}, body: {} }]
});
const lerReservas2 = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Ler reservas", position: [500, 300],
    parameters: { resource: 'sheet', operation: 'read', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'reservas' }, filtersUI: {}, options: {} },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ id_reserva: 'N009', nome: 'Lia', turno: '20:00', tamanho_grupo: 6, antecedencia_dias: 21, primeira_reserva: 0, faltas_anteriores: 2, confirmada: 0, status: 'pendente', confirmacao_enviada_em: '', p_no_show: 0.62 }]
});
const lerConfig2 = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Ler config", position: [760, 300], executeOnce: true,
    parameters: { resource: 'sheet', operation: 'read', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'config' }, filtersUI: {}, options: {} },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ parametro: 'mesas_total', valor: 20, descricao: '' }, { parametro: 'url_n8n', valor: '', descricao: '' }]
});
const selecionar = node({
  type: 'n8n-nodes-base.code', version: 2,
  config: { name: "Selecionar e montar p\u00e1gina", position: [1020, 300], parameters: { mode: 'runOnceForAllItems', language: 'javaScript', jsCode: "// Mesa Certa | fun\u00e7\u00f5es de apoio usadas em todos os n\u00f3s de c\u00f3digo\n\n// Converte o que vem da planilha em n\u00famero: 0.62, \"0.62\", \"62%\", \"1,5\", \"\" -> NaN\nfunction num(v) {\n  if (v === null || v === undefined || v === '') return NaN;\n  if (typeof v === 'number') return v;\n  let s = String(v).trim();\n  const pct = s.endsWith('%');\n  s = s.replace('%', '').replace(',', '.');\n  const x = parseFloat(s);\n  return pct ? x / 100 : x;\n}\n\n// Aba config (parametro | valor) -> { parametro: valor }\nfunction lerConfig(linhas) {\n  const cfg = {};\n  for (const l of linhas) {\n    if (l.parametro) cfg[String(l.parametro).trim()] = l.valor;\n  }\n  return cfg;\n}\n\n// Data e hora de agora no fuso de S\u00e3o Paulo, no formato \"2026-12-09 19:42\"\nfunction agoraSP() {\n  const p = new Intl.DateTimeFormat('en-CA', {\n    timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',\n    hour: '2-digit', minute: '2-digit', hour12: false,\n  }).formatToParts(new Date()).reduce((o, x) => (o[x.type] = x.value, o), {});\n  return `${p.year}-${p.month}-${p.day} ${p.hour === '24' ? '00' : p.hour}:${p.minute}`;\n}\n\nfunction limpar(texto, max) {\n  return String(texto ?? '').replace(/[\\u0000-\\u001f]/g, ' ').trim().slice(0, max);\n}\n\n// Fluxo 2 | Selecionar reservas de risco e montar a p\u00e1gina de confirma\u00e7\u00f5es\n// Quem recebe mensagem: reservas pendentes, com chance de falta >= limite_confirmacao,\n// que ainda n\u00e3o receberam confirma\u00e7\u00e3o. A mensagem \u00e9 um modelo fixo: aqui n\u00e3o precisa de IA.\n// Par\u00e2metros opcionais na URL: ?turno=20:00  e  ?todos=1 (reenviar para quem j\u00e1 recebeu)\n\nconst req = $('Abrir confirma\u00e7\u00f5es').first().json;\nconst q = req.query || {};\nconst headers = req.headers || {};\nconst turnoFiltro = q.turno ? String(q.turno) : null;\nconst reenviar = String(q.todos || '') === '1';\n\nconst cfg = lerConfig($('Ler config').all().map(i => i.json));\nconst limite = isNaN(num(cfg.limite_confirmacao)) ? 0.25 : num(cfg.limite_confirmacao);\nconst host = headers['x-forwarded-host'] || headers.host || '';\nconst raiz = String(cfg.url_n8n || '').replace(/\\/+$/, '') || (host ? 'https://' + host : '');\nconst linkResposta = raiz + '/form/mesa-certa-resposta';\n\nconst reservas = $('Ler reservas').all().map(i => i.json).filter(r => r.id_reserva);\nconst alvo = reservas\n  .filter(r => r.status === 'pendente')\n  .filter(r => reenviar || !r.confirmacao_enviada_em)\n  .filter(r => num(r.p_no_show) >= limite)\n  .filter(r => !turnoFiltro || String(r.turno) === turnoFiltro)\n  .sort((a, b) => num(b.p_no_show) - num(a.p_no_show));\n\nconst esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\"/g, '&quot;');\nconst restaurante = cfg.restaurante || 'o restaurante';\n\nconst cartoes = alvo.map(r => {\n  const link = `${linkResposta}?codigo=${encodeURIComponent(r.id_reserva)}`;\n  const texto = `Oi, ${r.nome}! Sua mesa para ${r.tamanho_grupo} pessoas hoje \u00e0s ${r.turno} em ${restaurante} est\u00e1 garantida. ` +\n    `Voc\u00ea confirma? Responda do seu jeito: confirmar, avisar atraso, mudar o n\u00famero de pessoas ou cancelar.`;\n  return `<div class=\"card\">\n    <div class=\"topo\"><b>${esc(r.nome)}</b> \u00b7 ${esc(r.turno)} \u00b7 ${esc(r.tamanho_grupo)} pessoas\n      <span class=\"risco\">${Math.round(num(r.p_no_show) * 100)}% de chance de falta</span></div>\n    <div class=\"msg\">${esc(texto)}</div>\n    <a class=\"botao\" href=\"${esc(link)}\" target=\"_blank\" rel=\"noopener\">Responder como ${esc(r.nome)}</a>\n  </div>`;\n}).join('\\n');\n\nconst vazio = `<p class=\"vazio\">Nenhuma reserva pendente est\u00e1 acima do limite de ${Math.round(limite * 100)}%.\n  Para mostrar de novo as que j\u00e1 receberam mensagem, abra este link com <code>?todos=1</code> no final.</p>`;\n\nconst html = `<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>Confirma\u00e7\u00f5es | Mesa Certa</title>\n<style>\n  body { font-family: Arial, sans-serif; background: #f6f6f6; margin: 0; padding: 24px; color: #222; }\n  h1 { font-size: 20px; margin: 0 0 4px; } .sub { color: #666; margin: 0 0 20px; font-size: 14px; }\n  .card { background: #fff; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0,0,0,.08); max-width: 560px; }\n  .topo { font-size: 15px; margin-bottom: 8px; } .risco { float: right; color: #b3141f; font-size: 13px; }\n  .msg { background: #dcf8c6; border-radius: 10px; padding: 10px 12px; font-size: 14px; line-height: 1.4; margin-bottom: 10px; }\n  .botao { display: inline-block; background: #b3141f; color: #fff; text-decoration: none; padding: 8px 14px; border-radius: 8px; font-size: 14px; }\n  .vazio { color: #555; max-width: 560px; }\n</style></head><body>\n<h1>Mensagens de confirma\u00e7\u00e3o</h1>\n<p class=\"sub\">Simula\u00e7\u00e3o do envio por WhatsApp. ${alvo.length} reserva(s) com risco a partir de ${Math.round(limite * 100)}%${turnoFiltro ? ' no turno das ' + esc(turnoFiltro) : ''}.</p>\n${alvo.length ? cartoes : vazio}\n</body></html>`;\n\nconst agora = agoraSP();\nreturn [{\n  json: {\n    html,\n    atualizacoes: alvo.map(r => ({ id_reserva: r.id_reserva, confirmacao_enviada_em: agora, atualizada_em: agora })),\n  },\n}];\n" } },
  output: [{ html: '<html></html>', atualizacoes: [{ id_reserva: 'N009', confirmacao_enviada_em: '2026-12-09 18:00', atualizada_em: '2026-12-09 18:00' }] }]
});
const responderPagina = node({
  type: 'n8n-nodes-base.respondToWebhook', version: 1.5,
  config: {
    name: 'Responder com a página', position: [1280, 300],
    parameters: { respondWith: 'text', responseBody: expr('{{ $json.html }}'), options: { responseHeaders: { entries: [{ name: 'Content-Type', value: 'text/html; charset=utf-8' }] }, enableStreaming: false } }
  },
  output: [{ html: '<html></html>' }]
});
const separar = node({
  type: 'n8n-nodes-base.code', version: 2,
  config: { name: "Separar atualiza\u00e7\u00f5es", position: [1540, 300], parameters: { mode: 'runOnceForAllItems', language: 'javaScript', jsCode: "// Fluxo 2 | Uma linha por reserva que recebeu mensagem (se n\u00e3o houver nenhuma, o fluxo termina aqui)\nreturn $('Selecionar e montar p\u00e1gina').first().json.atualizacoes.map(a => ({ json: a }));\n" } },
  output: [{ id_reserva: 'N009', confirmacao_enviada_em: '2026-12-09 18:00', atualizada_em: '2026-12-09 18:00' }]
});
const marcarEnviada = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Marcar como enviada", position: [1800, 300],
    parameters: {
      resource: 'sheet', operation: 'update', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'reservas' },
      columns: { mappingMode: 'autoMapInputData', value: {}, schema: [], matchingColumns: ['id_reserva'] },
      options: { cellFormat: 'RAW', handlingExtraData: 'ignoreIt' }
    },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ id_reserva: 'N009' }]
});
const nota2 = sticky("## Confirma\u00e7\u00f5es\nAbre uma p\u00e1gina com as reservas de risco (p_no_show acima do limite da config) e uma mensagem pronta para cada uma, simulando o WhatsApp. Mensagem fixa: aqui n\u00e3o precisa de IA. Use ?todos=1 para reenviar e ?turno=20:00 para filtrar.", [lerReservas2, lerConfig2, selecionar], { color: 4 });

export default workflow('mesa-certa-2', 'Mesa Certa 2 | Enviar confirmações', { settings: { timezone: 'America/Sao_Paulo', executionOrder: 'v1', saveManualExecutions: true } })
  .add(abrirConfirmacoes).to(lerReservas2).to(lerConfig2).to(selecionar).to(responderPagina).to(separar).to(marcarEnviada)
  .add(nota2);
