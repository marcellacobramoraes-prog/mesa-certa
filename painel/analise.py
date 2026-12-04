"""
Mesa Certa | contas do painel da recepção.

Usa as mesmas funções do mesa_certa.py (Poisson-binomial e Erlang C), que também foram
copiadas para o JavaScript do n8n. Assim o painel, a fila e o formulário dão os mesmos números.
"""

import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from mesa_certa import distribuicao_faltas, recomendar  # noqa: E402

TURNOS = ["19:00", "20:00", "21:00"]
INATIVOS = {"cancelada", "faltou"}

NOMES_FATORES = {
    "antecedencia_dias": ("Dias de antecedência", "dia(s)"),
    "tamanho_grupo": ("Tamanho do grupo", "pessoa(s)"),
    "primeira_reserva": ("Primeira reserva no restaurante", ""),
    "faltas_anteriores": ("Faltas anteriores", "falta(s)"),
    "fim_de_semana": ("Sexta ou sábado", ""),
    "chuva": ("Chuva", ""),
    "confirmada": ("Confirmou a reserva", ""),
}


def numero(v, padrao=0.0):
    try:
        x = float(v)
        return padrao if math.isnan(x) else x
    except (TypeError, ValueError):
        return padrao


def finito_ou_none(x):
    return None if x is None or not math.isfinite(x) else float(x)


def hora_legivel(v):
    """A planilha devolve datas como texto ("2026-12-11 19:52") ou como número de série do Sheets."""
    texto = str(v or "").strip()
    if not texto:
        return ""
    try:
        serie = float(texto)
        if serie > 30000:  # número de série: dias desde 30/12/1899
            return (datetime(1899, 12, 30) + timedelta(days=serie)).strftime("%d/%m %H:%M")
    except ValueError:
        pass
    for formato in ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M"):
        try:
            d = datetime.strptime(texto, formato)
            return d.strftime("%d/%m %H:%M") if "%H" in formato else d.strftime("%d/%m")
        except ValueError:
            continue
    return texto


def chance_falta(reserva):
    """Quem já chegou não falta mais; o resto usa a chance calculada pela planilha."""
    if reserva.get("status") == "chegou":
        return 0.0
    return min(1.0, max(0.0, numero(reserva.get("p_no_show"))))


def analisar_turno(dados, turno):
    cfg = dados["config"]
    todas = [r for r in dados["reservas"] if str(r.get("turno")) == turno]
    ativas = [r for r in todas if r.get("status") not in INATIVOS]
    ps = [chance_falta(r) for r in ativas]

    chegadas = numero(cfg.get(f"chegadas_{turno[:2]}h"))
    rec = recomendar(ps, int(numero(cfg.get("mesas_total"), 20)), chegadas,
                     numero(cfg.get("duracao_media_min"), 75), numero(cfg.get("risco_max"), 0.10))
    escolha, sem = rec["recomendacao"], rec["sem_ceder"]
    tabela = rec["tabela"]

    limite = numero(cfg.get("limite_confirmacao"), 0.25)
    pendentes = sorted([r for r in ativas if r.get("status") == "pendente"], key=chance_falta, reverse=True)
    risco_alto = [r for r in pendentes if chance_falta(r) >= limite]
    fila = [g for g in dados.get("fila", []) if str(g.get("turno")) == turno and g.get("status") == "esperando"]

    k = int(escolha["mesas_cedidas"])
    risco_mais_um = float(tabela.loc[k + 1, "risco"]) if k + 1 < len(tabela) else None
    return {
        "turno": turno,
        "chuva": int(numero(cfg.get("chuva"))),
        "reservas_ativas": len(ativas),
        "chegaram": sum(r.get("status") == "chegou" for r in ativas),
        "confirmadas": sum(r.get("status") == "confirmada" for r in ativas),
        "faltaram": sum(r.get("status") == "faltou" for r in todas),
        "canceladas": sum(r.get("status") == "cancelada" for r in todas),
        "faltas_esperadas": float(sum(ps)),
        "distribuicao": [float(x) for x in distribuicao_faltas(ps)],
        "mesas_livres_sem_ceder": int(rec["mesas_livres_sem_ceder"]),
        "mesas_cedidas": k,
        "mesas_para_fila": int(escolha["mesas_para_fila"]),
        "risco": float(escolha["risco"]),
        "risco_max": numero(cfg.get("risco_max"), 0.10),
        "risco_mais_um": risco_mais_um,
        "espera_sem_ceder": float(sem["espera_media_min"]),
        "espera_recomendada": float(escolha["espera_media_min"]),
        "espera_p80": float(escolha["espera_p80_min"]),
        "estavel": bool(escolha["estavel"]),
        "alerta": rec["alerta"],
        "tabela": tabela,
        "chegadas_por_hora": chegadas,
        "fila": fila,
        "pendentes": pendentes,
        "risco_alto": risco_alto,
        "sem_confirmacao": [r for r in risco_alto if not r.get("confirmacao_enviada_em")],
        "limite_confirmacao": limite,
    }


def numeros_para_resumo(a):
    """Só números e nomes curtos: é tudo o que o n8n aceita mandar para a IA."""
    return {
        "turno": a["turno"],
        "chuva": a["chuva"],
        "reservas": a["reservas_ativas"],
        "chegaram": a["chegaram"],
        "faltas_esperadas": round(a["faltas_esperadas"], 2),
        "mesas_livres_sem_ceder": a["mesas_livres_sem_ceder"],
        "mesas_cedidas": a["mesas_cedidas"],
        "risco": round(a["risco"], 4),
        "risco_max": a["risco_max"],
        "espera_sem_ceder_min": finito_ou_none(a["espera_sem_ceder"]),
        "espera_recomendada_min": finito_ou_none(a["espera_recomendada"]),
        "espera_p80_min": finito_ou_none(a["espera_p80"]),
        "grupos_esperando": len(a["fila"]),
        "confirmacoes_pendentes": len(a["sem_confirmacao"]),
        "alerta": bool(a["alerta"]),
        "maiores_riscos": [{"nome": r.get("nome", ""), "p": round(chance_falta(r), 3)} for r in a["pendentes"][:3]],
    }


def fatores_da_reserva(reserva, coeficientes, config):
    """
    Decompõe a chance de falta de uma reserva. Na regressão logística, cada fator multiplica
    as CHANCES (odds = p / (1 - p)) por e^(coeficiente x valor). Fim de semana e chuva vêm da config.
    """
    coef = {c["variavel"]: numero(c["coeficiente"]) for c in coeficientes}
    valores = {
        "antecedencia_dias": numero(reserva.get("antecedencia_dias")),
        "tamanho_grupo": numero(reserva.get("tamanho_grupo")),
        "primeira_reserva": numero(reserva.get("primeira_reserva")),
        "faltas_anteriores": numero(reserva.get("faltas_anteriores")),
        "fim_de_semana": numero(config.get("fim_de_semana")),
        "chuva": numero(config.get("chuva")),
        "confirmada": numero(reserva.get("confirmada")),
    }
    z = coef.get("intercepto", 0.0)
    linhas = []
    for variavel, valor in valores.items():
        termo = coef.get(variavel, 0.0) * valor
        z += termo
        nome, unidade = NOMES_FATORES[variavel]
        if valor == 0:
            continue
        mostra = f"{valor:g} {unidade}".strip() if unidade else "sim"
        linhas.append({"fator": nome, "valor": mostra, "multiplica_chances": math.exp(termo)})
    linhas.sort(key=lambda x: x["multiplica_chances"], reverse=True)
    base = 1 / (1 + math.exp(-coef.get("intercepto", 0.0)))
    return {"chance_base": base, "chance_final": 1 / (1 + math.exp(-z)), "fatores": linhas}
