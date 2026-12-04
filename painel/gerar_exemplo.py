"""
Gera painel/exemplo_dados.json, os dados do modo de demonstração (sem n8n).
Mesmo formato que a faixa 5 do n8n devolve, montado só com arquivos do repositório.
Uso: python painel/gerar_exemplo.py
"""

import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mesa_certa import prob_no_show  # noqa: E402

modelo = json.loads((RAIZ / "modelo" / "coeficientes.json").read_text(encoding="utf-8"))
restaurante = json.loads((RAIZ / "dados" / "restaurante.json").read_text(encoding="utf-8"))
noite = pd.read_csv(RAIZ / "dados" / "noite_exemplo.csv")

config = {
    "restaurante": restaurante["nome"],
    "data_noite": "2026-12-11",
    "mesas_total": restaurante["mesas_total"],
    "duracao_media_min": restaurante["duracao_media_min"],
    **{f"chegadas_{t[:2]}h": v for t, v in restaurante["chegadas_sem_reserva_por_hora"].items()},
    "tolerancia_min": restaurante["tolerancia_min"],
    "risco_max": restaurante["risco_max"],
    "chuva": 0,
    "fim_de_semana": 1,
    "limite_confirmacao": 0.25,
    "url_n8n": "",
    "modelo_ia": "gemini-3.1-flash-lite",
}

como_ler = {
    "intercepto": "Chance base de falta quando todas as variáveis valem zero",
    "antecedencia_dias": "Por dia de antecedência da reserva",
    "tamanho_grupo": "Por pessoa a mais no grupo",
    "primeira_reserva": "Cliente novo em relação a cliente recorrente",
    "faltas_anteriores": "Por falta anterior do cliente",
    "fim_de_semana": "Sexta ou sábado em relação aos outros dias",
    "chuva": "Noite com chuva",
    "confirmada": "Cliente confirmou a reserva",
}
coeficientes = [{"variavel": "intercepto", "coeficiente": modelo["intercepto"], "como_ler": como_ler["intercepto"]}]
coeficientes += [{"variavel": v, "coeficiente": c, "como_ler": como_ler[v]} for v, c in modelo["coeficientes"].items()]
m = modelo["metricas_teste"]
metricas = [
    {"metrica": "auc", "valor": m["auc"], "descricao": "Capacidade de ordenar quem falta mais (0,5 = acaso; 1 = perfeito)"},
    {"metrica": "brier", "valor": m["brier"], "descricao": "Erro quadrático médio das probabilidades (menor é melhor)"},
    {"metrica": "brier_ingenuo", "valor": m["brier_modelo_ingenuo"], "descricao": "Brier de um modelo que chuta sempre a taxa média"},
    {"metrica": "faltas_previstas", "valor": m["faltas_previstas"], "descricao": "Soma das probabilidades na base de teste"},
    {"metrica": "faltas_observadas", "valor": m["faltas_observadas"], "descricao": "Faltas que de fato aconteceram na base de teste"},
]

reservas = []
for _, r in noite.iterrows():
    reservas.append({
        "id_reserva": r["id_reserva"], "nome": r["nome"], "turno": r["turno"],
        "tamanho_grupo": int(r["tamanho_grupo"]), "antecedencia_dias": int(r["antecedencia_dias"]),
        "primeira_reserva": int(r["primeira_reserva"]), "faltas_anteriores": int(r["faltas_anteriores"]),
        "confirmada": int(r["confirmada"]), "status": r["status"], "atraso_min": None,
        "criada_em": "", "confirmacao_enviada_em": "", "resposta_cliente": "", "ia_interpretacao": "",
        "ia_certeza": "", "chegou_em": "", "mesa_liberada_em": "", "atualizada_em": "",
        "p_no_show": prob_no_show({**r.to_dict(), "chuva": config["chuva"], "fim_de_semana": config["fim_de_semana"]}, modelo),
    })

fila = [
    {"id_grupo": "F001", "nome": "Beto", "tamanho_grupo": 2, "turno": "20:00", "entrou_em": "2026-12-11 19:52", "espera_estimada_min": 8, "espera_ate_min": 13, "status": "esperando", "sentou_em": "", "origem": "totem"},
    {"id_grupo": "F002", "nome": "Clara", "tamanho_grupo": 4, "turno": "20:00", "entrou_em": "2026-12-11 19:55", "espera_estimada_min": 17, "espera_ate_min": 25, "status": "esperando", "sentou_em": "", "origem": "totem"},
    {"id_grupo": "F003", "nome": "Davi", "tamanho_grupo": 3, "turno": "20:00", "entrou_em": "2026-12-11 19:58", "espera_estimada_min": 18, "espera_ate_min": 32, "status": "sentou", "sentou_em": "2026-12-11 20:06", "origem": "app"},
    {"id_grupo": "F004", "nome": "Helena", "tamanho_grupo": 2, "turno": "20:00", "entrou_em": "2026-12-11 20:01", "espera_estimada_min": 18, "espera_ate_min": 32, "status": "sentou", "sentou_em": "2026-12-11 20:09", "origem": "totem"},
    {"id_grupo": "F005", "nome": "Igor", "tamanho_grupo": 5, "turno": "20:00", "entrou_em": "2026-12-11 20:03", "espera_estimada_min": 18, "espera_ate_min": 32, "status": "sentou", "sentou_em": "2026-12-11 20:12", "origem": "totem"},
]

dados = {"ok": True, "gerado_em": "dados de exemplo", "config": config,
         "modelo": {"coeficientes": coeficientes, "metricas": metricas}, "reservas": reservas, "fila": fila}
saida = Path(__file__).parent / "exemplo_dados.json"
saida.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{saida.name}: {len(reservas)} reservas, {len(fila)} grupos na fila")
