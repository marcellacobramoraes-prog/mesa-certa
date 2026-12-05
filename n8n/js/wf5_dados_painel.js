// Fluxo 5 | Dados do painel da recepção
// Junta config, modelo, reservas e fila num JSON limpo para o painel em Streamlit.
// O painel manda a senha simples no cabeçalho x-painel-token. A senha certa fica numa
// planilha privada (aba token), separada da planilha compartilhada.
// A senha nunca volta na resposta.

const req = $('Painel: dados').first().json;
const tokenCerto = String(lerConfig($('Ler token').all().map(i => i.json)).token_painel || '').trim();
const cfgBruta = lerConfig($('Ler config').all().map(i => i.json));
const token = String((req.headers || {})['x-painel-token'] || '');

if (!tokenCerto || token !== tokenCerto) {
  return [{ json: { ok: false, erro: 'token inválido' } }];
}

const NUMEROS_CONFIG = ['mesas_total', 'duracao_media_min', 'chegadas_19h', 'chegadas_20h', 'chegadas_21h',
  'tolerancia_min', 'risco_max', 'chuva', 'fim_de_semana', 'limite_confirmacao'];
const config = {};
for (const [chave, valor] of Object.entries(cfgBruta)) {
  if (chave === 'token_painel') continue;
  config[chave] = NUMEROS_CONFIG.includes(chave) ? num(valor) : valor;
}

const paraNumero = v => { const x = num(v); return isNaN(x) ? null : x; };
const texto = v => (v === null || v === undefined) ? '' : String(v);

// Aba modelo: em cima os coeficientes da regressão logística, embaixo as métricas do teste.
const VARIAVEIS = ['intercepto', 'antecedencia_dias', 'tamanho_grupo', 'primeira_reserva',
  'faltas_anteriores', 'fim_de_semana', 'chuva', 'confirmada'];
const linhasModelo = $('Ler modelo').all().map(i => i.json).filter(m => m.variavel && !isNaN(num(m.coeficiente)));
const modelo = {
  coeficientes: linhasModelo.filter(m => VARIAVEIS.includes(m.variavel))
    .map(m => ({ variavel: m.variavel, coeficiente: num(m.coeficiente), como_ler: texto(m.como_ler) })),
  metricas: linhasModelo.filter(m => !VARIAVEIS.includes(m.variavel))
    .map(m => ({ metrica: m.variavel, valor: num(m.coeficiente), descricao: texto(m.como_ler) })),
};

const NUMEROS_RESERVA = ['tamanho_grupo', 'antecedencia_dias', 'primeira_reserva', 'faltas_anteriores',
  'confirmada', 'atraso_min', 'p_no_show'];
const reservas = $('Ler reservas').all().map(i => i.json).filter(r => r.id_reserva).map(r => {
  const linha = {};
  for (const [chave, valor] of Object.entries(r)) {
    if (chave === 'row_number' || chave.startsWith('#')) continue;
    linha[chave] = NUMEROS_RESERVA.includes(chave) ? paraNumero(valor) : texto(valor);
  }
  return linha;
});

const NUMEROS_FILA = ['tamanho_grupo', 'espera_estimada_min', 'espera_ate_min'];
const fila = $('Ler fila').all().map(i => i.json).filter(g => g.id_grupo).map(g => {
  const linha = {};
  for (const [chave, valor] of Object.entries(g)) {
    if (chave === 'row_number') continue;
    linha[chave] = NUMEROS_FILA.includes(chave) ? paraNumero(valor) : texto(valor);
  }
  return linha;
});

return [{ json: { ok: true, gerado_em: agoraSP(), config, modelo, reservas, fila } }];
