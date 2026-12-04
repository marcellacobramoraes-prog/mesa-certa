// Fluxo 2 | Selecionar reservas de risco e montar a página de confirmações
// Quem recebe mensagem: reservas pendentes, com chance de falta >= limite_confirmacao,
// que ainda não receberam confirmação. A mensagem é um modelo fixo: aqui não precisa de IA.
// Parâmetros opcionais na URL: ?turno=20:00  e  ?todos=1 (reenviar para quem já recebeu)

const req = $('Abrir confirmações').first().json;
const q = req.query || {};
const headers = req.headers || {};
const turnoFiltro = q.turno ? String(q.turno) : null;
const reenviar = String(q.todos || '') === '1';

const cfg = lerConfig($('Ler config').all().map(i => i.json));
const limite = isNaN(num(cfg.limite_confirmacao)) ? 0.25 : num(cfg.limite_confirmacao);
const host = headers['x-forwarded-host'] || headers.host || '';
const raiz = String(cfg.url_n8n || '').replace(/\/+$/, '') || (host ? 'https://' + host : '');
const linkResposta = raiz + '/form/mesa-certa-resposta';

const reservas = $('Ler reservas').all().map(i => i.json).filter(r => r.id_reserva);
const alvo = reservas
  .filter(r => r.status === 'pendente')
  .filter(r => reenviar || !r.confirmacao_enviada_em)
  .filter(r => num(r.p_no_show) >= limite)
  .filter(r => !turnoFiltro || String(r.turno) === turnoFiltro)
  .sort((a, b) => num(b.p_no_show) - num(a.p_no_show));

const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const restaurante = cfg.restaurante || 'o restaurante';

const cartoes = alvo.map(r => {
  const link = `${linkResposta}?codigo=${encodeURIComponent(r.id_reserva)}`;
  const texto = `Oi, ${r.nome}! Sua mesa para ${r.tamanho_grupo} pessoas hoje às ${r.turno} em ${restaurante} está garantida. ` +
    `Você confirma? Responda do seu jeito: confirmar, avisar atraso, mudar o número de pessoas ou cancelar.`;
  return `<div class="card">
    <div class="topo"><b>${esc(r.nome)}</b> · ${esc(r.turno)} · ${esc(r.tamanho_grupo)} pessoas
      <span class="risco">${Math.round(num(r.p_no_show) * 100)}% de chance de falta</span></div>
    <div class="msg">${esc(texto)}</div>
    <a class="botao" href="${esc(link)}" target="_blank" rel="noopener">Responder como ${esc(r.nome)}</a>
  </div>`;
}).join('\n');

const vazio = `<p class="vazio">Nenhuma reserva pendente está acima do limite de ${Math.round(limite * 100)}%.
  Para mostrar de novo as que já receberam mensagem, abra este link com <code>?todos=1</code> no final.</p>`;

const html = `<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Confirmações | Mesa Certa</title>
<style>
  body { font-family: Arial, sans-serif; background: #f6f6f6; margin: 0; padding: 24px; color: #222; }
  h1 { font-size: 20px; margin: 0 0 4px; } .sub { color: #666; margin: 0 0 20px; font-size: 14px; }
  .card { background: #fff; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0,0,0,.08); max-width: 560px; }
  .topo { font-size: 15px; margin-bottom: 8px; } .risco { float: right; color: #b3141f; font-size: 13px; }
  .msg { background: #dcf8c6; border-radius: 10px; padding: 10px 12px; font-size: 14px; line-height: 1.4; margin-bottom: 10px; }
  .botao { display: inline-block; background: #b3141f; color: #fff; text-decoration: none; padding: 8px 14px; border-radius: 8px; font-size: 14px; }
  .vazio { color: #555; max-width: 560px; }
</style></head><body>
<h1>Mensagens de confirmação</h1>
<p class="sub">Simulação do envio por WhatsApp. ${alvo.length} reserva(s) com risco a partir de ${Math.round(limite * 100)}%${turnoFiltro ? ' no turno das ' + esc(turnoFiltro) : ''}.</p>
${alvo.length ? cartoes : vazio}
</body></html>`;

const agora = agoraSP();
return [{
  json: {
    html,
    atualizacoes: alvo.map(r => ({ id_reserva: r.id_reserva, confirmacao_enviada_em: agora, atualizada_em: agora })),
  },
}];
