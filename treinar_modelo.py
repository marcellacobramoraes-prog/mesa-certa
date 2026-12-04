"""
Mesa Certa | Etapa 1: modelo de no-show

O que este script faz, em ordem:
  1. Separa o histórico em treino (70%) e teste (30%)
  2. Ajusta uma regressão logística no treino (statsmodels, para ter erros-padrão)
  3. Mostra as odds ratios com intervalo de 95%
  4. Avalia no teste: AUC (o modelo ORDENA bem?) e Brier + calibração
     (as PROBABILIDADES batem com a realidade?)
  5. Compara com os coeficientes verdadeiros (só possível porque os dados são sintéticos)
  6. Exporta os coeficientes em JSON para o n8n e o painel usarem

Por que calibração importa tanto aqui?
O painel SOMA as probabilidades para estimar quantas mesas vão sobrar.
Um modelo que ordena bem mas diz 30% quando o certo é 15% erra a conta de mesas.
"""

import json
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split

BASE = Path(__file__).parent
DADOS = BASE / "dados"
SAIDA = BASE / "modelo"
SAIDA.mkdir(exist_ok=True)

VARIAVEIS = ["antecedencia_dias", "tamanho_grupo", "primeira_reserva",
             "faltas_anteriores", "fim_de_semana", "chuva", "confirmada"]

# 1) Treino e teste ----------------------------------------------------------
df = pd.read_csv(DADOS / "historico_reservas.csv")
treino, teste = train_test_split(df, test_size=0.30, random_state=42, stratify=df["no_show"])

# 2) Regressão logística -----------------------------------------------------
formula = "no_show ~ " + " + ".join(VARIAVEIS)
modelo = smf.logit(formula, data=treino).fit(disp=False)

# 3) Odds ratios ---------------------------------------------------------------
ic = modelo.conf_int()
tabela = pd.DataFrame({
    "coeficiente": modelo.params,
    "erro_padrao": modelo.bse,
    "p_valor": modelo.pvalues,
    "odds_ratio": np.exp(modelo.params),
    "OR_ic95_inf": np.exp(ic[0]),
    "OR_ic95_sup": np.exp(ic[1]),
})

# 4) Avaliação no teste --------------------------------------------------------
p_teste = modelo.predict(teste)
y_teste = teste["no_show"]
auc = roc_auc_score(y_teste, p_teste)
brier = brier_score_loss(y_teste, p_teste)
brier_ingenuo = brier_score_loss(y_teste, np.full(len(y_teste), treino["no_show"].mean()))

# Calibração por decis: média prevista x taxa observada em cada faixa
teste = teste.assign(p=p_teste)
teste["decil"] = pd.qcut(teste["p"], 10, labels=False, duplicates="drop")
calib = teste.groupby("decil").agg(prevista=("p", "mean"), observada=("no_show", "mean"),
                                   n=("no_show", "size"))

# Teste de soma: o total de faltas previsto bate com o total observado?
faltas_previstas = p_teste.sum()
faltas_observadas = y_teste.sum()

# 5) Comparação com a verdade --------------------------------------------------
verdade = json.loads((DADOS / "coeficientes_verdadeiros.json").read_text(encoding="utf-8"))
comparacao = pd.DataFrame({
    "verdadeiro": pd.Series(verdade),
    "estimado": modelo.params,
    "ic95_inf": ic[0],
    "ic95_sup": ic[1],
})
comparacao["verdade_dentro_do_ic"] = (comparacao["verdadeiro"] >= comparacao["ic95_inf"]) & \
                                     (comparacao["verdadeiro"] <= comparacao["ic95_sup"])

# Gráfico de calibração ---------------------------------------------------------
fig, ax = plt.subplots(figsize=(6, 5), dpi=150)
lim = max(calib["prevista"].max(), calib["observada"].max()) * 1.1
ax.plot([0, lim], [0, lim], linestyle="--", color="#9aa0a6", linewidth=1, label="Calibração perfeita")
ax.plot(calib["prevista"], calib["observada"], marker="o", color="#EA1D2C", linewidth=2,
        label="Modelo (decis do teste)")
ax.set_xlim(0, lim)
ax.set_ylim(0, lim)
ax.set_xlabel("Probabilidade de falta prevista")
ax.set_ylabel("Taxa de falta observada")
ax.set_title(f"Calibração do modelo de no-show\nAUC = {auc:.2f} | Brier = {brier:.3f}".replace(".", ","), fontsize=11)
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, loc="upper left")
fig.tight_layout()
fig.savefig(SAIDA / "calibracao.png")

# 6) Exportar --------------------------------------------------------------------
exportar = {
    "descricao": "Regressão logística de no-show. p = 1 / (1 + exp(-(intercepto + soma(coef * variavel))))",
    "intercepto": round(float(modelo.params["Intercept"]), 6),
    "coeficientes": {v: round(float(modelo.params[v]), 6) for v in VARIAVEIS},
    "metricas_teste": {
        "auc": round(float(auc), 4),
        "brier": round(float(brier), 4),
        "brier_modelo_ingenuo": round(float(brier_ingenuo), 4),
        "faltas_previstas": round(float(faltas_previstas), 1),
        "faltas_observadas": int(faltas_observadas),
        "n_teste": int(len(teste)),
    },
    "gerado_em": datetime.now().isoformat(timespec="seconds"),
}
(SAIDA / "coeficientes.json").write_text(json.dumps(exportar, indent=2, ensure_ascii=False),
                                         encoding="utf-8")

relatorio = [
    str(modelo.summary()),
    "\nODDS RATIOS (IC 95%)\n" + tabela.round(4).to_string(),
    "\nCOMPARAÇÃO COM OS COEFICIENTES VERDADEIROS\n" + comparacao.round(3).to_string(),
    "\nCALIBRAÇÃO POR DECIL (teste)\n" + calib.round(3).to_string(),
    f"\nAUC teste = {auc:.3f}",
    f"Brier teste = {brier:.4f} (modelo ingênuo que chuta sempre a média: {brier_ingenuo:.4f})",
    f"Faltas previstas no teste = {faltas_previstas:.1f} | observadas = {faltas_observadas}",
]
(SAIDA / "relatorio_modelo.txt").write_text("\n".join(relatorio), encoding="utf-8")

print("\n".join(relatorio[1:]))
print(f"\nArquivos salvos em: {SAIDA}")
