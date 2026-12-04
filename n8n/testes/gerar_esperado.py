"""Gera n8n/testes/esperado.json com as probabilidades calculadas pelo Python,
para os testes em JavaScript conferirem que o n8n faz a mesma conta."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
import pandas as pd  # noqa: E402
from mesa_certa import carregar_modelo, prob_no_show_df, recomendar  # noqa: E402

m = carregar_modelo()
n = pd.read_csv(RAIZ / "dados" / "noite_exemplo.csv")
n["chuva"] = 0
n["p_python"] = prob_no_show_df(n, m)
com_chuva = n.assign(chuva=1)
n["p_chuva"] = prob_no_show_df(com_chuva, m)

cenarios = []
for chuva in (0, 1):
    t = n[n.turno == "20:00"].assign(chuva=chuva)
    r = recomendar(prob_no_show_df(t, m), 20, 5, 75, 0.10)["recomendacao"]
    cenarios.append({"chuva": chuva, "k": int(r["mesas_cedidas"]), "risco": r["risco"],
                     "espera": r["espera_media_min"]})

saida = Path(__file__).parent / "esperado.json"
saida.write_text(json.dumps({"noite": n.to_dict("records"), "cenarios": cenarios}, default=float, indent=1),
                 encoding="utf-8")
print(f"salvo em {saida}")
