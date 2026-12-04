"""
Mesa Certa | Etapa 1: o "cérebro" estatístico

Este arquivo junta as três peças da solução:

  1. prob_no_show()      -> chance de cada reserva não aparecer (regressão logística)
  2. distribuicao_faltas() -> quantas faltas podem acontecer no turno (Poisson-binomial)
  3. erlang_c()          -> quanto tempo a fila espera com c mesas (modelo M/M/c)

e uma regra de decisão, recomendar(), que diz quantas mesas reservadas dá para
ceder à fila sem passar do risco que o dono do restaurante aceita.

Princípio do projeto: "IA nas pontas, estatística no meio".
Nada aqui usa IA generativa. O Claude só interpreta mensagens (entrada) e
explica a recomendação (saída); quem decide é esta conta.

Simplificações assumidas (fale delas na apresentação):
  - Todas as mesas são iguais (não diferenciamos mesa de 2 e de 6 lugares).
  - Cada turno de 1 hora é analisado separadamente, com taxa de chegada constante.
  - Duração da refeição exponencial (premissa do M/M/c). Na vida real ela é mais
    concentrada; o teste por simulação em testes.py mostra o tamanho desse efeito.
  - Faltas independentes entre reservas.
"""

import json
from math import exp, factorial, log
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).parent


# ---------------------------------------------------------------------------
# 1) Probabilidade de no-show
# ---------------------------------------------------------------------------
def carregar_modelo(caminho=BASE / "modelo" / "coeficientes.json"):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def prob_no_show(reserva, modelo):
    """
    reserva: dict (ou linha de DataFrame) com as variáveis do modelo.
    Mesma conta que vamos copiar para o nó de código do n8n:
        z = intercepto + soma(coef * valor)
        p = 1 / (1 + e^(-z))
    """
    z = modelo["intercepto"]
    for variavel, coef in modelo["coeficientes"].items():
        z += coef * float(reserva[variavel])
    return 1 / (1 + exp(-z))


def prob_no_show_df(df, modelo):
    return df.apply(lambda linha: prob_no_show(linha, modelo), axis=1)


def sugerir_confirmacoes(df, limite=0.25):
    """Reservas pendentes com risco acima do limite recebem mensagem de confirmação."""
    alvo = df[(df["status"] == "pendente") & (df["p_no_show"] >= limite)]
    return alvo.sort_values("p_no_show", ascending=False)


# ---------------------------------------------------------------------------
# 2) Distribuição do número de faltas no turno (Poisson-binomial)
#    Cada reserva é uma Bernoulli com sua própria p. A soma de Bernoullis com
#    p diferentes é uma Poisson-binomial. Calculamos a distribuição exata
#    por programação dinâmica: adicionamos uma reserva de cada vez.
# ---------------------------------------------------------------------------
def distribuicao_faltas(ps):
    dist = np.zeros(len(ps) + 1)
    dist[0] = 1.0
    for p in ps:
        nova = dist * (1 - p)          # esta reserva aparece
        nova[1:] += dist[:-1] * p      # esta reserva falta (soma 1 falta)
        dist = nova
    return dist                        # dist[k] = P(exatamente k faltas)


def risco_ceder(ps, k):
    """
    Risco de ceder k mesas reservadas para a fila = P(faltas < k).
    Se faltarem menos de k pessoas, alguém com reserva chega e não encontra mesa.
    """
    if k <= 0:
        return 0.0
    return float(distribuicao_faltas(ps)[:k].sum())


# ---------------------------------------------------------------------------
# 3) Fila: modelo M/M/c e fórmula de Erlang C
#    λ = grupos que chegam sem reserva por hora
#    μ = grupos que UMA mesa atende por hora = 60 / duração média (min)
#    c = mesas disponíveis para a fila
#    ρ = λ / (c·μ) = ocupação. Se ρ >= 1, a fila cresce sem parar.
# ---------------------------------------------------------------------------
def erlang_c(chegadas_por_hora, duracao_media_min, mesas):
    lam = float(chegadas_por_hora)
    mu = 60.0 / duracao_media_min
    c = int(mesas)
    if c <= 0:
        return {"estavel": False, "mesas": c, "ocupacao": float("inf"),
                "p_esperar": 1.0, "espera_media_min": float("inf"), "taxa_saida": 0.0}
    a = lam / mu                      # carga em "mesas ocupadas em média"
    rho = a / c
    if rho >= 1:
        return {"estavel": False, "mesas": c, "ocupacao": rho,
                "p_esperar": 1.0, "espera_media_min": float("inf"), "taxa_saida": 0.0}
    soma = sum(a ** k / factorial(k) for k in range(c))
    topo = a ** c / factorial(c) / (1 - rho)
    p_esperar = topo / (soma + topo)                 # probabilidade de um grupo ter que esperar
    taxa_saida = c * mu - lam                        # por hora
    espera_media_h = p_esperar / taxa_saida          # Wq = P(esperar) / (cμ - λ)
    return {"estavel": True, "mesas": c, "ocupacao": rho, "p_esperar": p_esperar,
            "espera_media_min": espera_media_h * 60, "taxa_saida": taxa_saida}


def quantil_espera_min(resultado, q=0.80):
    """
    No M/M/c, a espera é 0 com prob. (1 - P(esperar)); senão é exponencial
    com taxa (cμ - λ). Logo P(espera > t) = P(esperar) · e^(-(cμ-λ)t).
    Resolvendo para t, achamos o tempo que q% dos grupos não ultrapassam.
    Usamos isso para mostrar uma FAIXA ao cliente, e não um número exato.
    """
    if not resultado["estavel"]:
        return float("inf")
    pw = resultado["p_esperar"]
    if 1 - q >= pw:
        return 0.0
    return log(pw / (1 - q)) / resultado["taxa_saida"] * 60


# ---------------------------------------------------------------------------
# 4) Regra de decisão
# ---------------------------------------------------------------------------
def recomendar(ps, mesas_total, chegadas_por_hora, duracao_media_min, risco_max=0.10):
    """
    ps: probabilidades de falta das reservas do turno.
    Para cada k (mesas reservadas cedidas à fila), calcula risco e espera.
    Escolhe o MENOR k que, dentro do risco aceito, chega a até 1 minuto da
    melhor espera possível. Assim não corremos risco à toa quando a fila está vazia.
    """
    ps = list(ps)
    livres_base = mesas_total - len(ps)
    dist = distribuicao_faltas(ps)
    opcoes = []
    for k in range(0, len(ps) + 1):
        fila = erlang_c(chegadas_por_hora, duracao_media_min, livres_base + k)
        opcoes.append({
            "mesas_cedidas": k,
            "mesas_para_fila": livres_base + k,
            "risco": float(dist[:k].sum()) if k > 0 else 0.0,
            "estavel": fila["estavel"],
            "ocupacao": fila["ocupacao"],
            "p_esperar": fila["p_esperar"],
            "espera_media_min": fila["espera_media_min"],
            "espera_p80_min": quantil_espera_min(fila, 0.80),
        })
    tabela = pd.DataFrame(opcoes)

    dentro_risco = tabela[tabela["risco"] <= risco_max]
    estaveis = dentro_risco[dentro_risco["estavel"]]
    if estaveis.empty:
        escolha = dentro_risco.iloc[-1]          # nenhuma opção segura estabiliza a fila
        alerta = ("Fila instável mesmo cedendo mesas dentro do risco aceito: "
                  "pare de aceitar grupos sem reserva ou ofereça reserva em outro horário.")
    else:
        melhor = estaveis["espera_media_min"].min()
        escolha = estaveis[estaveis["espera_media_min"] <= melhor + 1].iloc[0]
        alerta = None

    return {
        "reservas": len(ps),
        "faltas_esperadas": float(sum(ps)),
        "mesas_livres_sem_ceder": livres_base,
        "recomendacao": escolha.to_dict(),
        "sem_ceder": tabela.iloc[0].to_dict(),
        "alerta": alerta,
        "tabela": tabela,
    }


def analisar_turno(reservas_turno, restaurante, modelo, turno):
    """Junta tudo para um turno: probabilidades, decisão e quem liberar primeiro."""
    df = reservas_turno.copy()
    df = df[~df["status"].isin(["cancelada", "faltou"])]
    df["p_no_show"] = prob_no_show_df(df, modelo)
    rec = recomendar(
        df["p_no_show"],
        restaurante["mesas_total"],
        restaurante["chegadas_sem_reserva_por_hora"][turno],
        restaurante["duracao_media_min"],
        restaurante["risco_max"],
    )
    k = int(rec["recomendacao"]["mesas_cedidas"])
    # Quem ceder primeiro: maior risco e que ainda não confirmou
    candidatas = df[df["status"] == "pendente"].sort_values("p_no_show", ascending=False).head(k)
    rec["liberar_primeiro"] = candidatas[["id_reserva", "nome", "p_no_show"]].to_dict("records")
    rec["reservas_df"] = df
    return rec


if __name__ == "__main__":
    # Demonstração: sexta-feira, turno das 20h
    modelo = carregar_modelo()
    restaurante = json.loads((BASE / "dados" / "restaurante.json").read_text(encoding="utf-8"))
    noite = pd.read_csv(BASE / "dados" / "noite_exemplo.csv")

    for chuva in (0, 1):
        noite["chuva"] = chuva
        turno = noite[noite["turno"] == "20:00"]
        r = analisar_turno(turno, restaurante, modelo, "20:00")
        rec, base = r["recomendacao"], r["sem_ceder"]
        print(f"\n=== Turno 20h | chuva = {'sim' if chuva else 'não'} ===")
        print(f"Reservas: {r['reservas']} | faltas esperadas: {r['faltas_esperadas']:.2f}")
        print(f"Sem ceder mesas: {base['mesas_para_fila']} mesas na fila, "
              f"espera média {base['espera_media_min']:.1f} min")
        print(f"Recomendação: ceder {int(rec['mesas_cedidas'])} mesa(s) | risco {rec['risco']:.1%} | "
              f"espera média {rec['espera_media_min']:.1f} min "
              f"(80% esperam até {rec['espera_p80_min']:.0f} min)")
        print("Liberar primeiro:", [f"{c['nome']} ({c['p_no_show']:.0%})" for c in r["liberar_primeiro"]])
        conf = sugerir_confirmacoes(r["reservas_df"], 0.25)
        print("Enviar confirmação:", [f"{n} ({p:.0%})" for n, p in zip(conf['nome'], conf['p_no_show'])])
        if r["alerta"]:
            print("ALERTA:", r["alerta"])
        cols = ["mesas_cedidas", "mesas_para_fila", "risco", "espera_media_min", "espera_p80_min"]
        print(r["tabela"][cols].head(5).round(3).to_string(index=False))
