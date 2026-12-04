// Fluxo 4 | Calcular a espera de quem está entrando na fila
// 1) Usa as reservas do turno (com a chance de falta calculada pela planilha) para decidir
//    quantas mesas o restaurante pode ceder à fila, dentro do risco aceito.
// 2) Com essas mesas e os grupos que já estão esperando, estima a espera de quem chega agora.

const f = $('Formulário da fila').first().json;
const cfg = lerConfig($('Ler config').all().map(i => i.json));

const nome = limpar(f.nome, 40) || 'Cliente';
const turno = ['19:00', '20:00', '21:00'].includes(String(f.turno)) ? String(f.turno) : '20:00';
let pessoas = Math.round(num(f.pessoas));
if (!(pessoas >= 1)) pessoas = 2;
pessoas = Math.min(pessoas, 20);

const mesasTotal = num(cfg.mesas_total);
const duracao = num(cfg.duracao_media_min);
const chegadas = num(cfg['chegadas_' + turno.slice(0, 2) + 'h']);
const riscoMax = num(cfg.risco_max);

const reservasTurno = $('Ler reservas').all().map(i => i.json)
  .filter(r => r.id_reserva && String(r.turno) === turno && !['cancelada', 'faltou'].includes(r.status));
// Quem já chegou (marcado no painel da recepção) não tem mais chance de faltar.
const ps = reservasTurno.map(r => r.status === 'chegou' ? 0 : num(r.p_no_show)).filter(p => !isNaN(p));
const rec = recomendar(ps, mesasTotal, chegadas, duracao, riscoMax);
const mesasFila = rec.recomendacao.mesas_para_fila;

const naFrente = $('Ler fila').all().map(i => i.json)
  .filter(g => g.id_grupo && String(g.turno) === turno && g.status === 'esperando').length;
const e = esperaNaFila(naFrente, mesasFila, duracao);

const de = Math.max(0, Math.round(e.p20_min));
const ate = Math.max(de + 1, Math.round(e.p80_min));
const raiz = String(cfg.url_n8n || '').replace(/\/+$/, '');

let mensagem = `<b>${nome}, você é o ${e.posicao}º grupo da fila das ${turno}.</b><br><br>` +
  `Com ${mesasFila} mesas atendendo a fila, uma mesa costuma liberar a cada ${Math.round(e.minutos_por_vaga)} minutos.<br>` +
  `<b>Espera estimada: de ${de} a ${ate} minutos.</b><br><br>Avisaremos quando sua mesa estiver pronta.`;
if (ate > 20 && raiz) {
  mensagem += `<br><br>Prefere não esperar? <a href="${raiz}/form/mesa-certa-reserva" target="_blank">Reserve um horário pelo Comer Fora</a>.`;
}

return [{
  json: {
    id_grupo: 'F' + String(Date.now()).slice(-6),
    nome,
    tamanho_grupo: pessoas,
    turno,
    entrou_em: agoraSP(),
    espera_estimada_min: Math.round(e.media_min),
    espera_ate_min: ate,
    status: 'esperando',
    origem: 'app',
    detalhes: {
      mensagem_cliente: mensagem,
      mesas_cedidas: rec.recomendacao.mesas_cedidas,
      mesas_para_fila: mesasFila,
      grupos_na_frente: naFrente,
    },
  },
}];
