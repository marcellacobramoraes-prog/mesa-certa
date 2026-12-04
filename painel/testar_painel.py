"""
Testes do painel da recepção.
  1) contas: mesmos números do fluxo de fila do n8n;
  2) app em modo de demonstração (sem n8n);
  3) app ligado a um "n8n de mentira" local, que registra cada pedido e responde como o real.
Uso: python painel/testar_painel.py
"""

import copy
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from streamlit.testing.v1 import AppTest

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from analise import analisar_turno, chance_falta, numeros_para_resumo  # noqa: E402

APP = str(PASTA / "app.py")
EXEMPLO = json.loads((PASTA / "exemplo_dados.json").read_text(encoding="utf-8"))
falhas = []


def checar(cond, msg):
    print(("  OK     " if cond else "  FALHOU ") + msg)
    if not cond:
        falhas.append(msg)


def textos(at):
    partes = []
    for tipo in ("success", "info", "warning", "error", "markdown", "caption"):
        partes += [e.value for e in getattr(at, tipo)]
    return "\n".join(str(p) for p in partes)


# ------------------------------------------------------------------ 1) contas
print("\n1) Contas")
a = analisar_turno(EXEMPLO, "20:00")
checar(a["mesas_cedidas"] == 1 and a["mesas_para_fila"] == 9, "20h: cede 1 mesa, 9 para a fila (igual ao fluxo 4 do n8n)")
checar(abs(a["risco"] - 0.0464) < 0.001 and a["risco"] <= a["risco_max"], f"20h: risco {a['risco']:.4f}, dentro do limite")
checar([r["nome"] for r in a["sem_confirmacao"]] == ["Lia", "Karen", "Otávio"], "20h: Lia, Karen e Otávio sem confirmação")
d2 = copy.deepcopy(EXEMPLO)
next(r for r in d2["reservas"] if r["id_reserva"] == "N009")["status"] = "chegou"
a2 = analisar_turno(d2, "20:00")
checar(abs(a2["faltas_esperadas"] - (a["faltas_esperadas"] - 0.6161)) < 0.001, "quem chegou passa a ter chance de falta zero")
next(r for r in d2["reservas"] if r["id_reserva"] == "N010")["status"] = "faltou"
checar(analisar_turno(d2, "20:00")["reservas_ativas"] == 11, "falta sai da conta de reservas ativas")
n = numeros_para_resumo(a)
checar(json.dumps(n, allow_nan=False) and n["maiores_riscos"][0]["nome"] == "Lia", "números para a IA viram JSON válido, sem infinito")
estavel = copy.deepcopy(EXEMPLO)
estavel["config"]["chegadas_20h"] = 40
a3 = analisar_turno(estavel, "20:00")
checar(a3["alerta"] is not None and numeros_para_resumo(a3)["espera_recomendada_min"] is None,
       "fila instável: alerta e espera infinita vira null para a IA")

# ------------------------------------------------------------------ 1b) visual
import re  # noqa: E402
fonte_app = (PASTA / "app.py").read_text(encoding="utf-8")
emojis = re.findall("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2705\u2714]", fonte_app)
checar(not emojis, f"nenhum emoji no painel {emojis[:5]}")
checar("IA nas pontas, estatística no meio ·" not in fonte_app, "rodapé antigo removido")

# ------------------------------------------------------------------ 2) modo de demonstração
print("\n2) App em modo de demonstração")
for var in ("N8N_URL", "PAINEL_TOKEN"):
    os.environ.pop(var, None)
at = AppTest.from_file(APP, default_timeout=60).run()
checar(not at.exception, "abre sem erro")
t = textos(at)
checar("Modo de demonstração" in t, "avisa que está sem n8n")
checar("Ceder 1 mesa reservada para a fila" in t, "recomendação das 20h aparece")
checar('<div class="valor">28</div>' in t and '<div class="valor">2,4</div>' not in t, "dashboard: 28 reservas na noite")
checar('Mesas liberadas para a fila</div><div class="valor">1</div>' in t, "dashboard: 1 mesa liberada na noite")
checar(len(at.get("vega_lite_chart")) >= 3, f"gráficos desenhados: {len(at.get('vega_lite_chart'))}")
checar(all(b.disabled for b in at.button if b.label == "Chegou" or b.label.startswith("Gerar resumo")), "ações e IA desligadas")
at.segmented_control(key="turno").set_value("19:00").run()
checar("Manter todas as mesas reservadas" in textos(at) and "A fila já anda bem" in textos(at), "19h: manter reservas, fila já anda bem")
checar(not at.exception, "troca de turno sem erro")

# ------------------------------------------------------------------ 3) com um n8n de mentira
print("\n3) App ligado ao n8n (simulado)")
estado = {"dados": copy.deepcopy(EXEMPLO), "pedidos": []}
estado["dados"].pop("exemplo", None)
estado["dados"]["gerado_em"] = "2026-12-11 20:05"


class N8nFalso(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def responder(self, corpo):
        bruto = json.dumps(corpo).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(bruto)))
        self.end_headers()
        self.wfile.write(bruto)

    def do_GET(self):
        estado["pedidos"].append(("GET", self.path, self.headers.get("x-painel-token"), None))
        if self.headers.get("x-painel-token") != "segredo":
            return self.responder({"ok": False, "erro": "token inválido"})
        self.responder(estado["dados"])

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        estado["pedidos"].append(("POST", self.path, self.headers.get("x-painel-token"), corpo))
        if self.path.endswith("mesa-certa-painel-resumo"):
            return self.responder({"ok": True, "texto": "Turno tranquilo, ceda 1 mesa e confirme com a Lia.",
                                   "modelo_ia": "gemini-teste"})
        d = estado["dados"]
        if corpo["acao"] == "chuva":
            d["config"]["chuva"] = corpo["valor"]
            return self.responder({"ok": True, "mensagem": "Chuva ligada: as chances de falta foram recalculadas."})
        if corpo["acao"] in ("chegou", "faltou"):
            r = next(x for x in d["reservas"] if x["id_reserva"] == corpo["id_reserva"])
            r["status"] = corpo["acao"]
            return self.responder({"ok": True, "mensagem": f"{r['nome']} {corpo['acao']}."})
        if corpo["acao"] == "sentou":
            g = next(x for x in d["fila"] if x["id_grupo"] == corpo["id_grupo"])
            g["status"] = "sentou"
            return self.responder({"ok": True, "mensagem": f"Grupo de {g['nome']} sentou."})
        self.responder({"ok": False, "erro": "ação desconhecida"})


servidor = HTTPServer(("127.0.0.1", 0), N8nFalso)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
os.environ["N8N_URL"] = f"http://127.0.0.1:{servidor.server_port}"
os.environ["PAINEL_TOKEN"] = "segredo"

at = AppTest.from_file(APP, default_timeout=60).run()
checar(not at.exception and "Modo de demonstração" not in textos(at), "abre ligado ao n8n")
checar(estado["pedidos"][0][:3] == ("GET", "/webhook/mesa-certa-painel", "segredo"), "lê os dados com a senha no cabeçalho")

at.toggle(key="chuva").set_value(True).run()
ultimo = estado["pedidos"][-2] if estado["pedidos"][-1][0] == "GET" else estado["pedidos"][-1]
checar(any(p[3] == {"acao": "chuva", "valor": 1} for p in estado["pedidos"]), "ligar a chuva manda a ação para o n8n")
checar("Chuva ligada" in textos(at) and at.toggle(key="chuva").value is True, "mostra o aviso e o botão fica ligado")
qtd = len([p for p in estado["pedidos"] if p[0] == "POST"])
at.run()
checar(len([p for p in estado["pedidos"] if p[0] == "POST"]) == qtd, "recarregar a página não reenvia a chuva")

at.selectbox(key="reserva_escolhida").set_value("N009").run()
next(b for b in at.button if b.label == "Chegou").click().run()
checar(any(p[3] == {"acao": "chegou", "id_reserva": "N009"} for p in estado["pedidos"]), "botão Chegou manda N009")
checar("Lia chegou" in textos(at) and not at.exception, "aviso de chegada aparece")

next(b for b in at.button if b.label.startswith("Chamar o próximo")).click().run()
checar(any(p[3] == {"acao": "sentou", "id_grupo": "F001"} for p in estado["pedidos"]), "sentar o próximo manda o primeiro da fila (F001)")

next(b for b in at.button if b.label.startswith("Gerar resumo")).click().run()
pedido_resumo = next(p for p in estado["pedidos"] if p[1].endswith("resumo"))
checar(set(pedido_resumo[3]) >= {"turno", "mesas_cedidas", "risco", "maiores_riscos"}, "resumo manda só os números do turno")
checar(any("confirme com a Lia" in m.value for m in at.markdown), "texto da IA aparece no painel")
checar(not at.exception, "nenhum erro em toda a sequência")

os.environ["PAINEL_TOKEN"] = "errada"
at = AppTest.from_file(APP, default_timeout=60).run()
checar(any("PAINEL_TOKEN" in e.value for e in at.error), "senha errada: mensagem explica o que conferir")
servidor.shutdown()

print("\nRESULTADO:", "tudo certo" if not falhas else f"{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
