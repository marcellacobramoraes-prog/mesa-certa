"""
Mesa Certa | Etapa 1: geração de dados sintéticos

Por que dados sintéticos?
O case proíbe dados reais do iFood e dados pessoais. Então nós CRIAMOS um
histórico de reservas a partir de regras que nós mesmos escolhemos
(os "coeficientes verdadeiros"). Depois o modelo tenta recuperar essas regras.
Isso prova que o pipeline funciona; não prova que o modelo prevê o mundo real.

Saídas:
  dados/historico_reservas.csv     -> base para treinar o modelo de no-show
  dados/coeficientes_verdadeiros.json -> as premissas usadas para gerar a base
  dados/noite_exemplo.csv          -> reservas de uma sexta-feira para o painel
  dados/restaurante.json           -> configuração do restaurante fictício
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

SEMENTE = 42                 # fixa a aleatoriedade: todo mundo gera os mesmos dados
N_RESERVAS = 8000            # tamanho do histórico
PASTA = Path(__file__).parent / "dados"
PASTA.mkdir(exist_ok=True)

rng = np.random.default_rng(SEMENTE)

# ---------------------------------------------------------------------------
# 1) PREMISSAS: como o no-show "funciona" no nosso mundo fictício
#    Modelo logístico: logit(p) = b0 + b1*x1 + b2*x2 + ...
#    Sinal positivo = aumenta a chance de falta.
# ---------------------------------------------------------------------------
COEF_VERDADEIROS = {
    "Intercept": -2.50,
    "antecedencia_dias": 0.06,    # cada dia a mais de antecedência aumenta a chance de falta
    "tamanho_grupo": 0.08,        # grupos maiores são mais difíceis de coordenar
    "primeira_reserva": 0.50,     # cliente novo ainda não tem compromisso com a casa
    "faltas_anteriores": 0.70,    # quem já faltou tende a faltar de novo
    "fim_de_semana": -0.25,       # sexta e sábado: programa mais planejado
    "chuva": 0.60,                # chuva desanima quem ia sair
    "confirmada": -1.60,          # quem confirmou quase sempre aparece
}


def sigmoide(z):
    return 1 / (1 + np.exp(-z))


def sortear_variaveis(n, rng):
    """Sorteia as características de n reservas."""
    # Antecedência: 35% reservam no mesmo dia; o resto se espalha até 30 dias
    mesmo_dia = rng.random(n) < 0.35
    antecedencia = np.where(mesmo_dia, 0, np.minimum(30, 1 + rng.geometric(0.15, n)))

    # Tamanho do grupo: casais e grupos de 4 são os mais comuns
    tamanhos = np.arange(1, 11)
    pesos = np.array([4, 34, 14, 22, 8, 9, 3, 3, 1, 2], dtype=float)
    grupo = rng.choice(tamanhos, size=n, p=pesos / pesos.sum())

    # Histórico do cliente
    primeira = (rng.random(n) < 0.35).astype(int)
    faltas = np.where(primeira == 1, 0, np.minimum(3, rng.poisson(0.30, n)))

    # Contexto
    dia_semana = rng.choice(7, size=n, p=[0.08, 0.10, 0.12, 0.15, 0.25, 0.22, 0.08])  # 0 = segunda
    fim_de_semana = np.isin(dia_semana, [4, 5]).astype(int)                            # sexta e sábado
    chuva = (rng.random(n) < 0.20).astype(int)
    confirmada = (rng.random(n) < 0.45).astype(int)

    return pd.DataFrame({
        "antecedencia_dias": antecedencia.astype(int),
        "tamanho_grupo": grupo.astype(int),
        "primeira_reserva": primeira,
        "faltas_anteriores": faltas.astype(int),
        "dia_semana": dia_semana,
        "fim_de_semana": fim_de_semana,
        "chuva": chuva,
        "confirmada": confirmada,
    })


def prob_verdadeira(df):
    """Aplica as premissas para obter a probabilidade 'real' de falta."""
    z = COEF_VERDADEIROS["Intercept"]
    for var, b in COEF_VERDADEIROS.items():
        if var != "Intercept":
            z = z + b * df[var]
    return sigmoide(z)


# ---------------------------------------------------------------------------
# 2) HISTÓRICO para treinar o modelo
# ---------------------------------------------------------------------------
hist = sortear_variaveis(N_RESERVAS, rng)
hist.insert(0, "id_reserva", [f"H{i:05d}" for i in range(1, N_RESERVAS + 1)])
hist.insert(1, "restaurante", rng.choice([f"R{i:02d}" for i in range(1, 11)], N_RESERVAS))
hist["horario"] = rng.choice(["19:00", "19:30", "20:00", "20:30", "21:00", "21:30"], N_RESERVAS)
p_real = prob_verdadeira(hist)
hist["no_show"] = (rng.random(N_RESERVAS) < p_real).astype(int)

hist.to_csv(PASTA / "historico_reservas.csv", index=False)
(PASTA / "coeficientes_verdadeiros.json").write_text(
    json.dumps(COEF_VERDADEIROS, indent=2, ensure_ascii=False), encoding="utf-8"
)

# ---------------------------------------------------------------------------
# 3) NOITE DE EXEMPLO: sexta-feira na "Cantina Exemplo" (fictícia)
#    Reservas ainda não aconteceram, então não existe coluna no_show.
# ---------------------------------------------------------------------------
NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabi", "Heitor",
         "Isa", "João", "Karen", "Lucas", "Marina", "Nina", "Otávio", "Paula",
         "Rafa", "Sofia", "Tiago", "Vera", "Wagner", "Yasmin", "Zeca", "Lia",
         "Caio", "Duda", "Enzo", "Flora"]

# O turno das 20h é montado à mão para a demo contar uma história clara:
# poucas reservas de risco alto (Lia, Karen, Otávio) no meio de várias tranquilas.
TURNO_20H = pd.DataFrame(
    [  # nome,     antecedência, grupo, primeira, faltas anteriores
        ("Lia",     21, 6, 0, 2),
        ("Karen",   25, 4, 0, 1),
        ("Otávio",  14, 8, 1, 0),
        ("Marina",   7, 4, 0, 1),
        ("Yasmin",  10, 2, 1, 0),
        ("Caio",     0, 4, 1, 0),
        ("Nina",     5, 2, 0, 0),
        ("Fábio",    2, 4, 0, 0),
        ("Vera",     3, 2, 0, 0),
        ("Duda",     2, 2, 0, 0),
        ("Tiago",    1, 3, 0, 0),
        ("Elisa",    0, 2, 0, 0),
    ],
    columns=["nome", "antecedencia_dias", "tamanho_grupo", "primeira_reserva", "faltas_anteriores"],
)
TURNO_20H["turno"] = "20:00"

# Turnos das 19h e 21h: sorteados
outros = sortear_variaveis(16, rng)
nomes_livres = [n for n in NOMES if n not in set(TURNO_20H["nome"])]
outros["nome"] = rng.choice(nomes_livres, size=16, replace=False)
outros["turno"] = ["19:00"] * 8 + ["21:00"] * 8

noite = pd.concat([outros[outros.turno == "19:00"], TURNO_20H, outros[outros.turno == "21:00"]],
                  ignore_index=True)
noite["fim_de_semana"] = 1           # é sexta-feira
noite["dia_semana"] = 4
noite["chuva"] = 0                   # previsão sem chuva (dá para mudar ao vivo)
noite["confirmada"] = 0              # ninguém confirmou ainda
noite.insert(0, "id_reserva", [f"N{i:03d}" for i in range(1, len(noite) + 1)])
colunas = ["id_reserva", "nome", "turno", "antecedencia_dias", "tamanho_grupo",
           "primeira_reserva", "faltas_anteriores", "dia_semana", "fim_de_semana",
           "chuva", "confirmada"]
noite = noite[colunas]
noite["status"] = "pendente"         # pendente | confirmada | cancelada | chegou | faltou
noite.to_csv(PASTA / "noite_exemplo.csv", index=False)

restaurante = {
    "nome": "Cantina Exemplo (fictícia)",
    "mesas_total": 20,
    "duracao_media_min": 75,                       # tempo médio que um grupo ocupa a mesa
    "chegadas_sem_reserva_por_hora": {             # grupos que chegam sem reserva (taxa λ)
        "19:00": 4, "20:00": 5, "21:00": 4
    },
    "tolerancia_min": 15,                          # espera por quem tem reserva antes de liberar
    "risco_max": 0.10,                             # risco aceito de um cliente com reserva ficar sem mesa
}
(PASTA / "restaurante.json").write_text(
    json.dumps(restaurante, indent=2, ensure_ascii=False), encoding="utf-8"
)

print(f"Histórico: {len(hist)} reservas | taxa de no-show = {hist['no_show'].mean():.1%}")
print(f"Noite de exemplo: {len(noite)} reservas em {noite['turno'].nunique()} turnos")
print(f"Arquivos salvos em: {PASTA}")
