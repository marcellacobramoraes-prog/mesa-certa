"""
Mesa Certa | Etapa 1: testes de sanidade

Cada teste confere uma peça por um caminho INDEPENDENTE:
  1. Poisson-binomial exata x simulação de Monte Carlo
  2. Fórmula de Erlang C x simulação da fila, minuto a minuto
  3. Quanto a premissa "refeição exponencial" pesa (simulação com duração mais realista)
  4. O modelo recupera os coeficientes verdadeiros?
  5. A regra de decisão se comporta como esperado?

Rode com:  python testes.py
"""

import heapq
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from mesa_certa import (carregar_modelo, distribuicao_faltas, erlang_c, prob_no_show_df,
                        recomendar)

BASE = Path(__file__).parent
rng = np.random.default_rng(7)
ok = True


def checar(condicao, mensagem):
    global ok
    print(("  OK   " if condicao else "  FALHOU ") + mensagem)
    ok = ok and bool(condicao)


# 1) Poisson-binomial ------------------------------------------------------------
print("\n1) Distribuição de faltas: conta exata x Monte Carlo")
ps = np.array([0.05, 0.05, 0.08, 0.10, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.45, 0.60])
exata = distribuicao_faltas(ps)
sim = (rng.random((200_000, len(ps))) < ps).sum(axis=1)
mc = np.bincount(sim, minlength=len(ps) + 1) / len(sim)
checar(abs(exata.sum() - 1) < 1e-12, f"a distribuição soma 1 ({exata.sum():.6f})")
checar(np.abs(exata - mc).max() < 0.005, f"maior diferença exata x simulada = {np.abs(exata - mc).max():.4f}")
checar(abs((np.arange(len(exata)) * exata).sum() - ps.sum()) < 1e-9, "média = soma das probabilidades")


# 2) Erlang C x simulação ------------------------------------------------------------
def simular_fila(lam_h, dur_min, c, n=300_000, cv=None):
    """Simula grupos chegando (Poisson) e ocupando c mesas, por ordem de chegada."""
    chegadas = np.cumsum(rng.exponential(60 / lam_h, n))
    if cv is None:  # exponencial, igual à premissa do M/M/c
        duracoes = rng.exponential(dur_min, n)
    else:           # lognormal com a mesma média e coeficiente de variação cv
        s2 = np.log(1 + cv ** 2)
        duracoes = rng.lognormal(np.log(dur_min) - s2 / 2, np.sqrt(s2), n)
    mesas_livres_em = [0.0] * c
    esperas = np.empty(n)
    for i in range(n):
        livre = heapq.heappop(mesas_livres_em)
        inicio = max(chegadas[i], livre)
        esperas[i] = inicio - chegadas[i]
        heapq.heappush(mesas_livres_em, inicio + duracoes[i])
    return esperas[n // 10:].mean()  # descarta o começo (fila ainda "esquentando")


print("\n2) Fila: fórmula de Erlang C x simulação (5 grupos/h, refeição de 75 min)")
for c in (8, 9, 10):
    formula = erlang_c(5, 75, c)["espera_media_min"]
    simulado = simular_fila(5, 75, c)
    erro = abs(formula - simulado) / formula
    checar(erro < 0.10, f"c = {c}: fórmula {formula:5.1f} min | simulação {simulado:5.1f} min")

print("\n3) Premissa da refeição exponencial (informativo, não é aprovação/reprovação)")
for c in (8, 9):
    expo = erlang_c(5, 75, c)["espera_media_min"]
    real = simular_fila(5, 75, c, cv=0.35)
    print(f"  c = {c}: M/M/c diz {expo:4.1f} min | com duração mais estável (CV 0,35) a espera é {real:4.1f} min")
print("  Conclusão: o M/M/c é CONSERVADOR, superestima a espera quando a duração varia pouco.")


# 4) Recuperação dos coeficientes ------------------------------------------------------
print("\n4) O modelo recupera as premissas usadas para gerar os dados?")
df = pd.read_csv(BASE / "dados" / "historico_reservas.csv")
verdade = json.loads((BASE / "dados" / "coeficientes_verdadeiros.json").read_text(encoding="utf-8"))
modelo_completo = smf.logit("no_show ~ " + " + ".join(k for k in verdade if k != "Intercept"),
                            data=df).fit(disp=False)
ic = modelo_completo.conf_int()
# Com 8 intervalos de 95%, é normal 1 ficar de fora por acaso
# (a chance de pelo menos 1 escapar é 1 - 0,95^8, cerca de 34%). Por isso aceitamos 1.
dentro = [(ic.loc[v, 0] <= b <= ic.loc[v, 1]) for v, b in verdade.items()]
checar(sum(dentro) >= len(dentro) - 1, f"{sum(dentro)} de {len(dentro)} coeficientes verdadeiros dentro do IC 95%")

modelo = carregar_modelo()
p = prob_no_show_df(df, modelo)
checar(abs(p.sum() - df["no_show"].sum()) / df["no_show"].sum() < 0.05,
       f"faltas previstas {p.sum():.0f} x observadas {df['no_show'].sum()} (base toda)")


# 5) Regra de decisão --------------------------------------------------------------------
print("\n5) Regra de decisão")
r = recomendar(ps, mesas_total=20, chegadas_por_hora=5, duracao_media_min=75, risco_max=0.10)
t = r["tabela"]
checar(t["risco"].is_monotonic_increasing, "ceder mais mesas nunca diminui o risco")
checar(t["espera_media_min"].is_monotonic_decreasing, "ceder mais mesas nunca aumenta a espera")
checar(r["recomendacao"]["risco"] <= 0.10, f"recomendação respeita o risco máximo ({r['recomendacao']['risco']:.1%})")
vazio = recomendar(ps, mesas_total=20, chegadas_por_hora=0.5, duracao_media_min=75, risco_max=0.10)
checar(vazio["recomendacao"]["mesas_cedidas"] == 0, "sem fila, não cede mesa nenhuma (não corre risco à toa)")
lotado = recomendar(ps, mesas_total=14, chegadas_por_hora=9, duracao_media_min=75, risco_max=0.10)
checar(lotado["alerta"] is not None, "fila impossível de estabilizar gera alerta")

print("\nRESULTADO:", "tudo certo" if ok else "há falhas, veja acima")
