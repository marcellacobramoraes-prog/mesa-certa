// Fluxo 3 | Preparar a pergunta para a IA
// Junta a mensagem do cliente com os dados da reserva e monta o pedido para o Gemini.
// PROMPT_SISTEMA e VERSAO_PROMPT são inseridos pelo construir_fluxos.py a partir de n8n/prompts/.

const f = $('Formulário de resposta').first().json;
const cfg = lerConfig($('Ler config').all().map(i => i.json));
const codigo = limpar(f.codigo, 20).toUpperCase();
const mensagem = limpar(f.mensagem, 500);

const reserva = $('Ler reservas').all().map(i => i.json).find(r => String(r.id_reserva).toUpperCase() === codigo) || null;
const modelo = String(cfg.modelo_ia || 'gemini-3.1-flash-lite').trim();

const dados = reserva
  ? `Dados da reserva: nome ${reserva.nome}, horário ${reserva.turno}, ${reserva.tamanho_grupo} pessoas.`
  : 'Dados da reserva: não encontrados.';

// O texto do cliente vai entre marcadores, e qualquer marcador digitado por ele é removido.
const mensagemSegura = mensagem.replace(/<\/?mensagem>/gi, '');

return [{
  json: {
    codigo,
    mensagem,
    reserva,
    modelo_ia: modelo,
    versao_prompt: VERSAO_PROMPT,
    corpo: {
      systemInstruction: { parts: [{ text: PROMPT_SISTEMA }] },
      contents: [{ role: 'user', parts: [{ text: `${dados}\n<mensagem>\n${mensagemSegura}\n</mensagem>` }] }],
    },
  },
}];
