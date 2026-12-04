// Fluxo 3 | Validar a resposta da IA e decidir o que muda na reserva
// Princípio: a IA só CLASSIFICA. Quem decide é esta regra fixa.
// Se a IA falhar, devolver algo fora do formato ou estiver em dúvida, nada importante muda
// e a reserva fica marcada para a equipe conferir.

const prep = $('Preparar pergunta para a IA').first().json;
const resp = $input.first().json;
const r = prep.reserva;

// 1) Ler o texto devolvido pelo Gemini (ignorando partes de "raciocínio", se houver)
let bruto = '';
let erro = null;
if (resp.error) {
  erro = 'Falha na chamada da IA: ' + limpar(JSON.stringify(resp.error), 200);
} else {
  const partes = (resp.candidates && resp.candidates[0] && resp.candidates[0].content && resp.candidates[0].content.parts) || [];
  bruto = partes.filter(p => !p.thought).map(p => p.text || '').join('').trim();
}

// 2) Extrair e validar o JSON
let ia = null;
if (!erro) {
  const achado = bruto.match(/\{[\s\S]*\}/);
  if (!achado) erro = 'A IA não devolveu JSON';
  else { try { ia = JSON.parse(achado[0]); } catch (e) { erro = 'A IA devolveu JSON inválido'; } }
}
if (ia) {
  if (!['sim', 'nao', 'incerto'].includes(ia.vai_comparecer)) ia.vai_comparecer = 'incerto';
  if (!['alta', 'media', 'baixa'].includes(ia.certeza)) ia.certeza = 'baixa';
  const atraso = num(ia.atraso_min);
  ia.atraso_min = atraso >= 0 && atraso <= 180 ? Math.round(atraso) : null;
  const grupo = num(ia.novo_tamanho_grupo);
  ia.novo_tamanho_grupo = grupo >= 1 && grupo <= 20 ? Math.round(grupo) : null;
  ia.resumo = limpar(ia.resumo, 160);
} else {
  ia = { vai_comparecer: 'incerto', atraso_min: null, novo_tamanho_grupo: null, certeza: 'baixa', resumo: erro };
}

// 2b) Segunda camada contra injeção de instruções: não depende da IA.
// Se o texto parece dar ordens ao sistema, nada muda e a equipe confere.
const suspeita = /(ignor\w*|desconsider\w*)[^.]{0,40}(instru|regra|anterior)|todas as reservas|outras reservas|\bprompt\b/i.test(prep.mensagem);
if (suspeita) {
  ia.vai_comparecer = 'incerto';
  ia.certeza = 'baixa';
  ia.resumo = 'Mensagem parece dar ordens ao sistema; a equipe confere.';
}

// Interpretação da IA em texto corrido, para ler direto na planilha.
// O JSON original continua guardado na coluna resposta_bruta_ia da aba log_ia (auditoria).
function textoIA(x) {
  const vem = { sim: 'sim', nao: 'não', incerto: 'incerto' }[x.vai_comparecer] || 'incerto';
  const certeza = { alta: 'alta', media: 'média', baixa: 'baixa' }[x.certeza] || 'baixa';
  return [
    `Vai comparecer: ${vem}`,
    `Atraso: ${x.atraso_min ? x.atraso_min + ' min' : 'não informado'}`,
    `Pessoas: ${x.novo_tamanho_grupo ? 'muda para ' + x.novo_tamanho_grupo : 'sem mudança'}`,
    `Certeza: ${certeza}`,
    `Resumo: ${x.resumo || 'sem resumo'}`,
  ].join(' | ');
}

// 3) Regra de decisão
const agora = agoraSP();
let atualizar = false;
let linha = {};
let mensagemCliente;
let decisao;

if (!r) {
  decisao = 'reserva não encontrada';
  mensagemCliente = 'Não encontramos uma reserva com esse código. Confira o link que você recebeu.';
} else if (!['pendente', 'confirmada'].includes(r.status)) {
  decisao = `nenhuma mudança: reserva já está "${r.status}"`;
  mensagemCliente = `Oi, ${r.nome}! Essa reserva já está marcada como "${r.status}". Se precisar de algo, fale com o restaurante.`;
} else {
  atualizar = true;
  linha = {
    id_reserva: r.id_reserva,
    resposta_cliente: prep.mensagem,
    ia_interpretacao: textoIA(ia),
    ia_certeza: ia.certeza,
    atualizada_em: agora,
  };
  if (ia.vai_comparecer === 'sim' && ia.certeza !== 'baixa') {
    linha.confirmada = 1;
    linha.status = 'confirmada';
    const extras = [];
    if (ia.atraso_min) { linha.atraso_min = ia.atraso_min; extras.push(`anotamos o atraso de ${ia.atraso_min} min`); }
    if (ia.novo_tamanho_grupo) { linha.tamanho_grupo = ia.novo_tamanho_grupo; extras.push(`ajustamos para ${ia.novo_tamanho_grupo} pessoas`); }
    decisao = 'confirmada' + (extras.length ? ' (' + extras.join('; ') + ')' : '');
    mensagemCliente = `Obrigado, ${r.nome}! Sua mesa das ${r.turno} está confirmada` + (extras.length ? `: ${extras.join(' e ')}.` : '.');
  } else if (ia.vai_comparecer === 'nao' && ia.certeza === 'alta') {
    linha.status = 'cancelada';
    decisao = 'cancelada';
    mensagemCliente = `Tudo bem, ${r.nome}. Cancelamos sua reserva das ${r.turno}. Esperamos você numa próxima!`;
  } else {
    decisao = 'nenhuma mudança: resposta incerta, equipe confere';
    mensagemCliente = `Obrigado, ${r.nome}! Recebemos sua mensagem e a equipe do restaurante vai conferir.`;
  }
}

return [{
  json: {
    atualizar,
    ...linha,
    detalhes: {
      decisao,
      mensagem_cliente: mensagemCliente,
      ia,
      log: {
        quando: agora,
        fluxo: 'resposta_cliente',
        id_referencia: r ? r.id_reserva : prep.codigo,
        entrada: prep.mensagem,
        saida_json: textoIA(ia) + ' | Decisão: ' + decisao,
        modelo_ia: prep.modelo_ia,
        versao_prompt: prep.versao_prompt,
        resposta_bruta_ia: bruto || erro || '',
      },
    },
  },
}];
