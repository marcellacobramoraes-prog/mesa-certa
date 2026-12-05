// Fluxo 6 | Validar uma ação do painel da recepção
// O painel só pode fazer estas ações, e cada uma muda uma linha só:
//   chuva    (valor 0 ou 1)                -> aba config, linha "chuva"
//   chegou   (id_reserva)                  -> reserva vira "chegou" e ganha a hora de chegada
//   faltou   (id_reserva)                  -> reserva vira "faltou" e a mesa é liberada
//   desfazer (id_reserva)                  -> volta para "confirmada" ou "pendente"
//   sentou   (id_grupo)                    -> grupo da fila sentou
//   desistiu (id_grupo)                    -> grupo saiu da fila
// Qualquer outra coisa é recusada, sem escrever nada.

const req = $('Painel: ações').first().json;
const tokenCerto = String(lerConfig($('Ler token').all().map(i => i.json)).token_painel || '').trim();
const corpo = req.body || {};
const cfg = lerConfig($('Ler config').all().map(i => i.json));
const token = String((req.headers || {})['x-painel-token'] || '');
const agora = agoraSP();

function recusar(erro) {
  return [{ json: { aba: 'nenhuma', resposta: { ok: false, erro } } }];
}

if (!tokenCerto || token !== tokenCerto) return recusar('token inválido');

const acao = String(corpo.acao || '').trim();

if (acao === 'chuva') {
  const valor = Number(corpo.valor) === 1 ? 1 : 0;
  return [{ json: {
    aba: 'config', parametro: 'chuva', valor,
    resposta: { ok: true, mensagem: valor ? 'Chuva ligada: as chances de falta foram recalculadas.' : 'Chuva desligada: as chances de falta voltaram ao normal.' },
  } }];
}

if (['chegou', 'faltou', 'desfazer'].includes(acao)) {
  const id = limpar(corpo.id_reserva, 20).toUpperCase();
  const r = $('Ler reservas').all().map(i => i.json).find(x => String(x.id_reserva).toUpperCase() === id);
  if (!r) return recusar(`reserva ${id || '(vazia)'} não encontrada`);
  if (r.status === 'cancelada') return recusar(`a reserva de ${r.nome} foi cancelada pelo cliente`);
  const linha = { id_reserva: r.id_reserva, atualizada_em: agora };
  let mensagem;
  if (acao === 'chegou') {
    Object.assign(linha, { status: 'chegou', chegou_em: agora, mesa_liberada_em: '' });
    mensagem = `${r.nome} chegou.`;
  } else if (acao === 'faltou') {
    Object.assign(linha, { status: 'faltou', chegou_em: '', mesa_liberada_em: agora });
    mensagem = `${r.nome} marcada como falta: a mesa foi liberada para a fila.`;
  } else {
    const volta = num(r.confirmada) === 1 ? 'confirmada' : 'pendente';
    Object.assign(linha, { status: volta, chegou_em: '', mesa_liberada_em: '' });
    mensagem = `${r.nome} voltou para "${volta}".`;
  }
  return [{ json: { aba: 'reservas', ...linha, resposta: { ok: true, mensagem } } }];
}

if (['sentou', 'desistiu'].includes(acao)) {
  const id = limpar(corpo.id_grupo, 20).toUpperCase();
  const g = $('Ler fila').all().map(i => i.json).find(x => x.id_grupo && String(x.id_grupo).toUpperCase() === id);
  if (!g) return recusar(`grupo ${id || '(vazio)'} não encontrado na fila`);
  if (g.status !== 'esperando') return recusar(`o grupo de ${g.nome} não está mais esperando`);
  const linha = { id_grupo: g.id_grupo, status: acao, sentou_em: acao === 'sentou' ? agora : '' };
  const mensagem = acao === 'sentou' ? `Grupo de ${g.nome} sentou.` : `Grupo de ${g.nome} saiu da fila.`;
  return [{ json: { aba: 'fila', ...linha, resposta: { ok: true, mensagem } } }];
}

return recusar(`ação desconhecida: ${limpar(acao, 30) || '(vazia)'}`);
