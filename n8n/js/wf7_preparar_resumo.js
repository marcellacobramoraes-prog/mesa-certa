// Fluxo 7 | Preparar o pedido de resumo do turno para o Gemini
// O painel calcula os números em Python e manda só números e nomes curtos.
// Aqui cada campo é conferido e limitado; texto livre não passa, então não há como
// alguém mandar instruções para a IA por este caminho.
// PROMPT_RESUMO e VERSAO_RESUMO são inseridos pelo construir_sdk_unico.py a partir de n8n/prompts/.

const req = $('Painel: resumo').first().json;
const tokenCerto = String(lerConfig($('Ler token').all().map(i => i.json)).token_painel || '').trim();
const corpo = req.body || {};
const cfg = lerConfig($('Ler config').all().map(i => i.json));
const token = String((req.headers || {})['x-painel-token'] || '');

if (!tokenCerto || token !== tokenCerto) {
  return [{ json: { ok: false, resposta: { ok: false, erro: 'token inválido' } } }];
}

const entre = (v, min, max) => { const x = num(v); return isNaN(x) ? min : Math.min(max, Math.max(min, x)); };
const inteiro = (v, min, max) => Math.round(entre(v, min, max));
const pct = v => `${Math.round(entre(v, 0, 1) * 100)}%`;
const min1 = v => { const x = num(v); return isNaN(x) || !isFinite(x) ? 'sem limite (fila instável)' : `${Math.round(entre(x, 0, 999))} min`; };
const nomeLimpo = v => String(v ?? '').replace(/[^A-Za-zÀ-ÿ ]/g, '').trim().slice(0, 20);

const turno = ['19:00', '20:00', '21:00'].includes(String(corpo.turno)) ? String(corpo.turno) : '20:00';
const riscos = (Array.isArray(corpo.maiores_riscos) ? corpo.maiores_riscos : []).slice(0, 3)
  .map(x => ({ nome: nomeLimpo(x && x.nome), p: entre(x && x.p, 0, 1) }))
  .filter(x => x.nome);

const linhas = [
  `Turno: ${turno}. Está chovendo: ${num(corpo.chuva) === 1 ? 'sim' : 'não'}.`,
  `Reservas ativas no turno: ${inteiro(corpo.reservas, 0, 200)}. Já chegaram: ${inteiro(corpo.chegaram, 0, 200)}. Faltas esperadas: ${entre(corpo.faltas_esperadas, 0, 200).toFixed(1).replace('.', ',')}.`,
  `Mesas livres para a fila sem ceder reservas: ${inteiro(corpo.mesas_livres_sem_ceder, -200, 200)}.`,
  `Recomendação do modelo: ceder ${inteiro(corpo.mesas_cedidas, 0, 200)} mesa(s) reservada(s) para a fila, com ${pct(corpo.risco)} de chance de faltar mesa para quem reservou (limite aceito: ${pct(corpo.risco_max)}).`,
  `Espera média na fila: ${min1(corpo.espera_sem_ceder_min)} sem ceder; ${min1(corpo.espera_recomendada_min)} com a recomendação (80% dos grupos esperam até ${min1(corpo.espera_p80_min)}).`,
  `Grupos esperando agora na fila: ${inteiro(corpo.grupos_esperando, 0, 200)}.`,
  `Reservas de risco alto que ainda não receberam confirmação: ${inteiro(corpo.confirmacoes_pendentes, 0, 200)}.`,
  `Maiores riscos de falta entre as pendentes: ${riscos.length ? riscos.map(x => `${x.nome} (${pct(x.p)})`).join(', ') : 'nenhuma'}.`,
  `Alerta de fila instável: ${corpo.alerta ? 'sim' : 'não'}.`,
];
const dados = linhas.join('\n');
const modelo = String(cfg.modelo_ia || 'gemini-3.1-flash-lite').trim();

return [{
  json: {
    ok: true,
    turno,
    dados,
    modelo_ia: modelo,
    versao_prompt: VERSAO_RESUMO,
    corpo: {
      systemInstruction: { parts: [{ text: PROMPT_RESUMO }] },
      contents: [{ role: 'user', parts: [{ text: `<dados>\n${dados}\n</dados>` }] }],
      generationConfig: { temperature: 0.3, maxOutputTokens: 400 },
    },
  },
}];
