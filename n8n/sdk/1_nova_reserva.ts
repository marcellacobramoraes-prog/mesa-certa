import { workflow, node, trigger, sticky, ifElse, expr } from '@n8n/workflow-sdk';

const formReserva = trigger({
  type: 'n8n-nodes-base.formTrigger', version: 2.7,
  config: {
    name: "Formul\u00e1rio de reserva", position: [240, 300],
    parameters: {
      formTitle: "Reserve sua mesa",
      formDescription: "Cantina Exemplo (restaurante fict\u00edcio, criado para demonstra\u00e7\u00e3o). Reservas para a noite de sexta.",
      formFields: { values: [{"fieldLabel": "Seu nome", "fieldName": "nome", "fieldType": "text", "requiredField": true, "placeholder": "Ex.: Ana"}, {"fieldLabel": "Hor\u00e1rio", "fieldName": "turno", "fieldType": "dropdown", "requiredField": true, "fieldOptions": {"values": [{"option": "19:00"}, {"option": "20:00"}, {"option": "21:00"}]}}, {"fieldLabel": "Quantas pessoas?", "fieldName": "pessoas", "fieldType": "number", "requiredField": true, "placeholder": "2"}, {"fieldLabel": "Hist\u00f3rico do cliente (simula\u00e7\u00e3o para a demo; em produ\u00e7\u00e3o viria do iFood)", "fieldName": "historico", "fieldType": "dropdown", "requiredField": true, "fieldOptions": {"values": [{"option": "Primeira reserva aqui"}, {"option": "J\u00e1 reservou e sempre veio"}, {"option": "J\u00e1 faltou 1 vez"}, {"option": "J\u00e1 faltou 2 vezes"}]}}] },
      responseMode: 'lastNode',
      options: { path: 'mesa-certa-reserva', buttonLabel: "Reservar", appendAttribution: false }
    }
  },
  output: [{ nome: 'Ana', turno: '20:00', pessoas: 4, historico: 'Já faltou 1 vez' }]
});
const lerConfig = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Ler config", position: [500, 300],
    parameters: { resource: 'sheet', operation: 'read', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'config' }, filtersUI: {}, options: {} },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ parametro: 'mesas_total', valor: 20, descricao: '' }, { parametro: 'url_n8n', valor: '', descricao: '' }]
});
const montarReserva = node({
  type: 'n8n-nodes-base.code', version: 2,
  config: { name: "Montar reserva", position: [760, 300], parameters: { mode: 'runOnceForAllItems', language: 'javaScript', jsCode: "// Mesa Certa | fun\u00e7\u00f5es de apoio usadas em todos os n\u00f3s de c\u00f3digo\n\n// Converte o que vem da planilha em n\u00famero: 0.62, \"0.62\", \"62%\", \"1,5\", \"\" -> NaN\nfunction num(v) {\n  if (v === null || v === undefined || v === '') return NaN;\n  if (typeof v === 'number') return v;\n  let s = String(v).trim();\n  const pct = s.endsWith('%');\n  s = s.replace('%', '').replace(',', '.');\n  const x = parseFloat(s);\n  return pct ? x / 100 : x;\n}\n\n// Aba config (parametro | valor) -> { parametro: valor }\nfunction lerConfig(linhas) {\n  const cfg = {};\n  for (const l of linhas) {\n    if (l.parametro) cfg[String(l.parametro).trim()] = l.valor;\n  }\n  return cfg;\n}\n\n// Data e hora de agora no fuso de S\u00e3o Paulo, no formato \"2026-12-09 19:42\"\nfunction agoraSP() {\n  const p = new Intl.DateTimeFormat('en-CA', {\n    timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',\n    hour: '2-digit', minute: '2-digit', hour12: false,\n  }).formatToParts(new Date()).reduce((o, x) => (o[x.type] = x.value, o), {});\n  return `${p.year}-${p.month}-${p.day} ${p.hour === '24' ? '00' : p.hour}:${p.minute}`;\n}\n\nfunction limpar(texto, max) {\n  return String(texto ?? '').replace(/[\\u0000-\\u001f]/g, ' ').trim().slice(0, max);\n}\n\n// Fluxo 1 | Montar reserva\n// Recebe o formul\u00e1rio e a aba config e monta a linha que vai para a aba reservas.\n// A chance de falta (p_no_show) N\u00c3O \u00e9 calculada aqui: a pr\u00f3pria planilha calcula.\n\nconst f = $('Formul\u00e1rio de reserva').first().json;\nconst cfg = lerConfig($('Ler config').all().map(i => i.json));\n\nconst nome = limpar(f.nome, 40) || 'Cliente';\nconst turno = ['19:00', '20:00', '21:00'].includes(String(f.turno)) ? String(f.turno) : '20:00';\n\nlet pessoas = Math.round(num(f.pessoas));\nif (!(pessoas >= 1)) pessoas = 2;\npessoas = Math.min(pessoas, 20);\n\n// Em produ\u00e7\u00e3o, o hist\u00f3rico viria do iFood. Na demo, a pessoa escolhe no formul\u00e1rio.\nconst historico = String(f.historico || '');\nlet primeira = 0, faltas = 0;\nif (historico.startsWith('Primeira')) primeira = 1;\nelse if (historico.includes('2 vezes')) faltas = 2;\nelse if (historico.includes('1 vez')) faltas = 1;\n\n// Anteced\u00eancia = dias entre hoje e a noite da reserva (config.data_noite)\nconst hoje = agoraSP().slice(0, 10);\nconst dataNoite = String(cfg.data_noite || hoje).slice(0, 10);\nconst dias = Math.round((Date.parse(dataNoite + 'T00:00:00Z') - Date.parse(hoje + 'T00:00:00Z')) / 86400000);\nconst antecedencia = Math.max(0, isNaN(dias) ? 0 : dias);\n\nconst agora = agoraSP();\nreturn [{\n  json: {\n    id_reserva: 'R' + String(Date.now()).slice(-6),\n    nome,\n    turno,\n    tamanho_grupo: pessoas,\n    antecedencia_dias: antecedencia,\n    primeira_reserva: primeira,\n    faltas_anteriores: faltas,\n    confirmada: 0,\n    status: 'pendente',\n    criada_em: agora,\n    atualizada_em: agora,\n  },\n}];\n" } },
  output: [{ id_reserva: 'R123456', nome: 'Ana', turno: '20:00', tamanho_grupo: 4, antecedencia_dias: 2, primeira_reserva: 0, faltas_anteriores: 1, confirmada: 0, status: 'pendente', criada_em: '2026-12-09 19:00', atualizada_em: '2026-12-09 19:00' }]
});
const salvarReserva = node({
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {
    name: "Salvar reserva", position: [1020, 300],
    parameters: {
      resource: 'sheet', operation: 'append', authentication: 'oAuth2', documentId: { __rl: true, mode: 'id', value: '1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4', cachedResultName: 'Mesa Certa Base' }, sheetName: { __rl: true, mode: 'name', value: 'reservas' },
      columns: { mappingMode: 'autoMapInputData', value: {}, schema: [] },
      options: { cellFormat: 'RAW', handlingExtraData: 'ignoreIt', useAppend: true }
    },
    credentials: { googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }
  },
  output: [{ id_reserva: 'R123456' }]
});
const telaConfirmacao = node({
  type: 'n8n-nodes-base.form', version: 2.6,
  config: {
    name: "Tela de confirma\u00e7\u00e3o", position: [1280, 300],
    parameters: { operation: 'completion', respondWith: 'text', completionTitle: "Reserva registrada!", completionMessage: expr("{{ $('Montar reserva').first().json.nome }}, sua mesa para {{ $('Montar reserva').first().json.tamanho_grupo }} pessoas \u00e0s {{ $('Montar reserva').first().json.turno }} est\u00e1 reservada.<br><br>C\u00f3digo da reserva: <b>{{ $('Montar reserva').first().json.id_reserva }}</b><br><br>Perto do hor\u00e1rio, podemos pedir uma confirma\u00e7\u00e3o r\u00e1pida."), options: { appendAttribution: false } }
  },
  output: [{}]
});
const nota1 = sticky("## Nova reserva\nO cliente reserva pelo formul\u00e1rio. O c\u00f3digo monta a linha (anteced\u00eancia, hist\u00f3rico) e a planilha calcula sozinha a chance de falta na coluna p_no_show.", [lerConfig, montarReserva, salvarReserva], { color: 4 });

export default workflow('mesa-certa-1', 'Mesa Certa 1 | Nova reserva', { settings: { timezone: 'America/Sao_Paulo', executionOrder: 'v1', saveManualExecutions: true } })
  .add(formReserva).to(lerConfig).to(montarReserva).to(salvarReserva).to(telaConfirmacao)
  .add(nota1);
