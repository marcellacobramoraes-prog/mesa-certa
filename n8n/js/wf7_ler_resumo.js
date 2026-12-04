// Fluxo 7 | Ler o resumo devolvido pelo Gemini e preparar a linha do log
// Se a IA falhar, o painel recebe um aviso e continua funcionando com os números.

const prep = $('Preparar resumo para a IA').first().json;
const resp = $input.first().json;

let bruto = '';
let erro = null;
if (resp.error) {
  erro = 'Falha na chamada da IA: ' + limpar(JSON.stringify(resp.error), 200);
} else {
  const partes = (resp.candidates && resp.candidates[0] && resp.candidates[0].content && resp.candidates[0].content.parts) || [];
  bruto = partes.filter(p => !p.thought).map(p => p.text || '').join('').trim();
  if (!bruto) erro = 'A IA não devolveu texto';
}

// Limpeza leve: sem markdown, sem travessões, sem quebras de linha, tamanho limitado.
const texto = erro ? '' : bruto
  .replace(/[*_#`]/g, '')
  .replace(/\s*[—–]\s*/g, ', ')
  .replace(/\s+/g, ' ')
  .trim()
  .slice(0, 900);

// As colunas do log ficam no primeiro nível (o nó seguinte grava na aba log_ia);
// "resposta" não é coluna da planilha e vai só para o painel.
return [{
  json: {
    quando: agoraSP(),
    fluxo: 'resumo_painel',
    id_referencia: 'turno ' + prep.turno,
    entrada: prep.dados,
    saida_json: texto || erro,
    modelo_ia: prep.modelo_ia,
    versao_prompt: prep.versao_prompt,
    resposta_bruta_ia: bruto || erro || '',
    resposta: erro
      ? { ok: false, erro: 'Não consegui gerar o resumo agora. Os números do painel continuam valendo.' }
      : { ok: true, texto, modelo_ia: prep.modelo_ia },
  },
}];
