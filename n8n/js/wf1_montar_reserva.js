// Fluxo 1 | Montar reserva
// Recebe o formulário e a aba config e monta a linha que vai para a aba reservas.
// A chance de falta (p_no_show) NÃO é calculada aqui: a própria planilha calcula.

const f = $('Formulário de reserva').first().json;
const cfg = lerConfig($('Ler config').all().map(i => i.json));

const nome = limpar(f.nome, 40) || 'Cliente';
const turno = ['19:00', '20:00', '21:00'].includes(String(f.turno)) ? String(f.turno) : '20:00';

let pessoas = Math.round(num(f.pessoas));
if (!(pessoas >= 1)) pessoas = 2;
pessoas = Math.min(pessoas, 20);

// Em produção, o histórico viria do iFood. Na demo, a pessoa escolhe no formulário.
const historico = String(f.historico || '');
let primeira = 0, faltas = 0;
if (historico.startsWith('Primeira')) primeira = 1;
else if (historico.includes('2 vezes')) faltas = 2;
else if (historico.includes('1 vez')) faltas = 1;

// Antecedência = dias entre hoje e a noite da reserva (config.data_noite)
const hoje = agoraSP().slice(0, 10);
const dataNoite = String(cfg.data_noite || hoje).slice(0, 10);
const dias = Math.round((Date.parse(dataNoite + 'T00:00:00Z') - Date.parse(hoje + 'T00:00:00Z')) / 86400000);
const antecedencia = Math.max(0, isNaN(dias) ? 0 : dias);

const agora = agoraSP();
return [{
  json: {
    id_reserva: 'R' + String(Date.now()).slice(-6),
    nome,
    turno,
    tamanho_grupo: pessoas,
    antecedencia_dias: antecedencia,
    primeira_reserva: primeira,
    faltas_anteriores: faltas,
    confirmada: 0,
    status: 'pendente',
    criada_em: agora,
    atualizada_em: agora,
  },
}];
