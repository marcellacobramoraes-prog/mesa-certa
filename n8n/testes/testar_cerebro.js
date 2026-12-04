// Confere o cerebro.js contra os números do Python (mesa_certa.py)
const fs = require('fs');
const path = require('path');
eval(fs.readFileSync(path.join(__dirname, '..', 'js', 'util.js'), 'utf8') + '\n' + fs.readFileSync(path.join(__dirname, '..', 'js', 'estatistica.js'), 'utf8'));

let ok = true;
const checar = (cond, msg) => { console.log((cond ? '  OK   ' : '  FALHOU ') + msg); ok = ok && cond; };
const perto = (a, b, tol = 1e-6) => Math.abs(a - b) <= tol;

const esperado = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));

// 1) probabilidades da noite
const coefJson = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'modelo', 'coeficientes.json'), 'utf8'));
const coef = Object.assign({ intercepto: coefJson.intercepto }, coefJson.coeficientes);
const noite = esperado.noite;
const ps = noite.map(r => probNoShow(r, coef, { chuva: 0, fim_de_semana: 1 }));
checar(ps.every((p, i) => perto(p, noite[i].p_python, 1e-9)), 'probabilidades iguais às do Python (28 reservas)');

// 2) recomendação do turno das 20h, com e sem chuva
for (const cenario of esperado.cenarios) {
  const ps20 = noite.filter(r => r.turno === '20:00').map(r => probNoShow(r, coef, { chuva: cenario.chuva, fim_de_semana: 1 }));
  const rec = recomendar(ps20, 20, 5, 75, 0.10);
  checar(rec.recomendacao.mesas_cedidas === cenario.k, `chuva=${cenario.chuva}: cede ${rec.recomendacao.mesas_cedidas} mesa(s) (Python: ${cenario.k})`);
  checar(perto(rec.recomendacao.risco, cenario.risco, 1e-9), `chuva=${cenario.chuva}: risco ${rec.recomendacao.risco.toFixed(4)} (Python: ${cenario.risco.toFixed(4)})`);
  checar(perto(rec.recomendacao.espera_media_min, cenario.espera, 1e-9), `chuva=${cenario.chuva}: espera ${rec.recomendacao.espera_media_min.toFixed(2)} min (Python: ${cenario.espera.toFixed(2)})`);
}

// 3) espera condicional: média = (n+1)*D/c e quantis coerentes
const e = esperaNaFila(2, 9, 75);
checar(perto(e.media_min, 3 * 75 / 9, 1e-9), `2 grupos na frente, 9 mesas: média ${e.media_min.toFixed(1)} min = 3 x 75/9`);
checar(e.p20_min < e.media_min && e.media_min < e.p80_min, `faixa ${e.p20_min.toFixed(0)} a ${e.p80_min.toFixed(0)} min contém a média`);
// Monte Carlo da Erlang(3, 9/75)
let n = 200000, abaixo = 0;
for (let i = 0; i < n; i++) { let t = 0; for (let j = 0; j < 3; j++) t += -Math.log(Math.random()) * 75 / 9; if (t <= e.p80_min) abaixo++; }
checar(Math.abs(abaixo / n - 0.8) < 0.01, `simulação: ${(100 * abaixo / n).toFixed(1)}% esperam até o p80 calculado`);

// 4) conversões vindas da planilha
checar(perto(num('62%'), 0.62) && perto(num('0.62'), 0.62) && perto(num('1,5'), 1.5) && isNaN(num('')), 'num() entende "62%", "0.62", "1,5" e vazio');
checar(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(agoraSP()), `agoraSP() = ${agoraSP()}`);

console.log('\nRESULTADO:', ok ? 'tudo certo' : 'há falhas');
process.exit(ok ? 0 : 1);
