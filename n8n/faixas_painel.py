"""
Mesa Certa | faixas 5 a 7 do fluxo único: o que o painel da recepção usa no n8n.

  5. Painel: dados    GET  /webhook/mesa-certa-painel         lê config, modelo, reservas e fila
  6. Painel: ações    POST /webhook/mesa-certa-painel-acao    chuva, chegou, faltou, desfazer, sentou, desistiu
  7. Painel: resumo   POST /webhook/mesa-certa-painel-resumo  Gemini explica os números do turno

Os nós ficam descritos aqui uma vez só, no formato do n8n. Deste arquivo saem:
  - o trecho do fluxo completo em n8n/sdk/0_mesa_certa_completo.ts (via construir_sdk_unico.py);
  - n8n/sdk/operacoes_painel.json, as operações para acrescentar as faixas no fluxo publicado
    sem recriá-lo (rode este arquivo: python n8n/faixas_painel.py).

Todas as rotas exigem a senha token_painel no cabeçalho x-painel-token. A senha certa fica numa
planilha privada (aba token), separada da planilha Mesa Certa Base, que pode ser compartilhada.
"""

import json
from pathlib import Path

PASTA = Path(__file__).parent
ID_PLANILHA = "1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4"
# Planilha privada só com o token do painel. O ID sozinho não dá acesso: ela não é compartilhada.
ID_PLANILHA_TOKEN = "10XsxTnsQjsKKxT1yHo48n1APtEz2hHPchxmxJHmzg4o"
CRED_SHEETS = {"googleSheetsOAuth2Api": {"id": "tEEr99WAkzaP6UMg", "name": "Google Sheets account"}}
CRED_GEMINI = {"httpHeaderAuth": {"id": "aDeLiuK1JAVt61Kd", "name": "Header Auth account"}}
VERSAO_RESUMO = "v1"
PROMPT_RESUMO = (PASTA / "prompts" / f"resumo_painel_{VERSAO_RESUMO}.txt").read_text(encoding="utf-8").strip()
UTIL = (PASTA / "js" / "util.js").read_text(encoding="utf-8")


def pos(coluna, faixa, dy=0):
    return [240 + coluna * 260, 160 + faixa * 420 + dy]


def codigo_js(arquivo, renomear, extra=""):
    codigo = (PASTA / "js" / arquivo).read_text(encoding="utf-8")
    for antigo, novo in renomear.items():
        codigo = codigo.replace(f"$('{antigo}')", f"$('{novo}')")
    return "\n".join([UTIL] + ([extra] if extra else []) + [codigo])


def planilha(aba, privada=False):
    doc = (ID_PLANILHA_TOKEN, "Mesa Certa | Token do painel (privado)") if privada else (ID_PLANILHA, "Mesa Certa Base")
    return {"documentId": {"__rl": True, "mode": "id", "value": doc[0], "cachedResultName": doc[1]},
            "sheetName": {"__rl": True, "mode": "name", "value": aba}}


def webhook(nome, p, metodo, caminho):
    return {"name": nome, "type": "n8n-nodes-base.webhook", "typeVersion": 2.2, "position": p, "gatilho": True,
            "parameters": {"httpMethod": metodo, "path": caminho, "responseMode": "responseNode", "options": {}},
            "amostra": [{"headers": {"x-painel-token": "abc"}, "query": {}, "params": {},
                         "body": {"acao": "chegou", "id_reserva": "N009"}}]}


def ler(nome, aba, p, uma_vez=False, sempre_saida=False, privada=False):
    ajustes = {}
    if uma_vez:
        ajustes["executeOnce"] = True
    if sempre_saida:
        ajustes["alwaysOutputData"] = True
    return {"name": nome, "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.7, "position": p,
            "parameters": {"resource": "sheet", "operation": "read", "authentication": "oAuth2", **planilha(aba, privada),
                           "filtersUI": {}, "options": {}},
            "credentials": CRED_SHEETS, "ajustes": ajustes,
            "amostra": [{"parametro": "mesas_total", "valor": 20}]}


def atualizar(nome, aba, p, chave):
    return {"name": nome, "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.7, "position": p,
            "parameters": {"resource": "sheet", "operation": "update", "authentication": "oAuth2", **planilha(aba),
                           "columns": {"mappingMode": "autoMapInputData", "value": {}, "schema": [],
                                       "matchingColumns": [chave]},
                           "options": {"cellFormat": "RAW", "handlingExtraData": "ignoreIt"}},
            "credentials": CRED_SHEETS, "amostra": [{chave: "x"}]}


def acrescentar(nome, aba, p):
    return {"name": nome, "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.7, "position": p,
            "parameters": {"resource": "sheet", "operation": "append", "authentication": "oAuth2", **planilha(aba),
                           "columns": {"mappingMode": "autoMapInputData", "value": {}, "schema": []},
                           "options": {"cellFormat": "RAW", "handlingExtraData": "ignoreIt", "useAppend": True}},
            "credentials": CRED_SHEETS, "amostra": [{"quando": "2026-12-11 20:00"}]}


def codigo(nome, p, js, amostra):
    return {"name": nome, "type": "n8n-nodes-base.code", "typeVersion": 2, "position": p,
            "parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": js},
            "amostra": amostra}


def responder_json(nome, p, expressao):
    return {"name": nome, "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.5, "position": p,
            "parameters": {"respondWith": "text", "responseBody": "={{ " + expressao + " }}",
                           "options": {"responseHeaders": {"entries": [
                               {"name": "Content-Type", "value": "application/json; charset=utf-8"}]},
                               "enableStreaming": False}},
            "amostra": [{"ok": True}]}


def condicao_texto(campo, valor):
    return {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [{"leftValue": "={{ $json." + campo + " }}", "rightValue": valor,
                            "operator": {"type": "string", "operation": "equals"}}],
            "combinator": "and"}


# ---------------------------------------------------------------- faixa 5: dados
F5 = 4
r5 = {"Painel: dados": "5. Painel: dados", "Ler token": "Ler token (painel)", "Ler config": "Ler config (painel)", "Ler modelo": "Ler modelo (painel)",
      "Ler reservas": "Ler reservas (painel)", "Ler fila": "Ler fila (painel)"}
NOS = {
    "dadosGatilho": webhook("5. Painel: dados", pos(0, F5), "GET", "mesa-certa-painel"),
    "dadosToken": ler("Ler token (painel)", "token", pos(1, F5), privada=True),
    "dadosConfig": ler("Ler config (painel)", "config", pos(2, F5), uma_vez=True),
    "dadosModelo": ler("Ler modelo (painel)", "modelo", pos(3, F5), uma_vez=True),
    "dadosReservas": ler("Ler reservas (painel)", "reservas", pos(4, F5), uma_vez=True, sempre_saida=True),
    "dadosFila": ler("Ler fila (painel)", "fila", pos(5, F5), uma_vez=True, sempre_saida=True),
    "dadosMontar": codigo("Montar dados do painel", pos(6, F5), codigo_js("wf5_dados_painel.js", r5),
                          [{"ok": True, "config": {}, "modelo": {}, "reservas": [], "fila": []}]),
    "dadosResponder": responder_json("Responder dados", pos(7, F5), "JSON.stringify($json)"),
}

# ---------------------------------------------------------------- faixa 6: ações
F6 = 5
r6 = {"Painel: ações": "6. Painel: ações", "Ler token": "Ler token (ação)", "Ler config": "Ler config (ação)",
      "Ler reservas": "Ler reservas (ação)", "Ler fila": "Ler fila (ação)"}
NOS.update({
    "acaoGatilho": webhook("6. Painel: ações", pos(0, F6), "POST", "mesa-certa-painel-acao"),
    "acaoToken": ler("Ler token (ação)", "token", pos(1, F6), privada=True),
    "acaoConfig": ler("Ler config (ação)", "config", pos(2, F6), uma_vez=True),
    "acaoReservas": ler("Ler reservas (ação)", "reservas", pos(3, F6), uma_vez=True, sempre_saida=True),
    "acaoFila": ler("Ler fila (ação)", "fila", pos(4, F6), uma_vez=True, sempre_saida=True),
    "acaoValidar": codigo("Validar ação", pos(5, F6), codigo_js("wf6_validar_acao.js", r6),
                          [{"aba": "reservas", "id_reserva": "N009", "status": "chegou",
                            "resposta": {"ok": True, "mensagem": "Lia chegou."}}]),
    "acaoQualAba": {"name": "Qual aba?", "type": "n8n-nodes-base.switch", "typeVersion": 3.2, "position": pos(6, F6),
                    "parameters": {"mode": "rules", "rules": {"values": [
                        {"renameOutput": True, "outputKey": "config", "conditions": condicao_texto("aba", "config")},
                        {"renameOutput": True, "outputKey": "reservas", "conditions": condicao_texto("aba", "reservas")},
                        {"renameOutput": True, "outputKey": "fila", "conditions": condicao_texto("aba", "fila")},
                    ]}, "options": {"fallbackOutput": "extra", "renameFallbackOutput": "recusada"}}},
    "acaoAtualizarConfig": atualizar("Atualizar config", "config", pos(7, F6, -100), "parametro"),
    "acaoAtualizarReserva": atualizar("Atualizar reserva (painel)", "reservas", pos(7, F6), "id_reserva"),
    "acaoAtualizarFila": atualizar("Atualizar fila", "fila", pos(7, F6, 100), "id_grupo"),
    "acaoResponder": responder_json("Responder ação", pos(8, F6),
                                    "JSON.stringify($('Validar ação').first().json.resposta)"),
})

# ---------------------------------------------------------------- faixa 7: resumo com IA
F7 = 6
r7 = {"Painel: resumo": "7. Painel: resumo", "Ler token": "Ler token (resumo)", "Ler config": "Ler config (resumo)"}
constantes = (f"const PROMPT_RESUMO = {json.dumps(PROMPT_RESUMO, ensure_ascii=False)};\n"
              f"const VERSAO_RESUMO = '{VERSAO_RESUMO}';\n")
NOS.update({
    "resumoGatilho": webhook("7. Painel: resumo", pos(0, F7), "POST", "mesa-certa-painel-resumo"),
    "resumoToken": ler("Ler token (resumo)", "token", pos(1, F7), privada=True),
    "resumoConfig": ler("Ler config (resumo)", "config", pos(2, F7), uma_vez=True),
    "resumoPreparar": codigo("Preparar resumo para a IA", pos(3, F7),
                             codigo_js("wf7_preparar_resumo.js", r7, extra=constantes),
                             [{"ok": True, "turno": "20:00", "dados": "Turno: 20:00.",
                               "modelo_ia": "gemini-3.1-flash-lite", "versao_prompt": "v1", "corpo": {}}]),
    "resumoValido": {"name": "Pedido válido?", "type": "n8n-nodes-base.if", "typeVersion": 2.2, "position": pos(4, F7),
                     "parameters": {"conditions": {
                         "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
                         "conditions": [{"leftValue": "={{ $json.ok }}", "rightValue": "",
                                         "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
                         "combinator": "and"}, "options": {}}},
    "resumoGemini": {"name": "Perguntar ao Gemini (resumo)", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.5,
                     "position": pos(5, F7),
                     "parameters": {"method": "POST",
                                    "url": "={{ 'https://generativelanguage.googleapis.com/v1beta/models/' + $json.modelo_ia + ':generateContent' }}",
                                    "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
                                    "sendBody": True, "contentType": "json", "specifyBody": "json",
                                    "jsonBody": "={{ JSON.stringify($json.corpo) }}", "options": {"timeout": 15000}},
                     "credentials": CRED_GEMINI,
                     "ajustes": {"onError": "continueRegularOutput", "retryOnFail": True, "maxTries": 3,
                                 "waitBetweenTries": 2000},
                     "amostra": [{"candidates": [{"content": {"parts": [{"text": "O turno está tranquilo."}]}}]}]},
    "resumoLer": codigo("Ler resumo da IA", pos(6, F7), codigo_js("wf7_ler_resumo.js", {}),
                        [{"quando": "2026-12-11 20:00", "fluxo": "resumo_painel", "resposta": {"ok": True, "texto": "..."}}]),
    "resumoLog": acrescentar("Registrar resumo no log", "log_ia", pos(7, F7)),
    "resumoResponder": responder_json("Responder resumo", pos(8, F7),
                                      "JSON.stringify($('Ler resumo da IA').first().json.resposta)"),
    "resumoRecusar": responder_json("Recusar resumo", pos(5, F7, 110), "JSON.stringify($json.resposta)"),
})

# Ligações: (origem, destino, saída da origem)
LIGACOES = [
    ("dadosGatilho", "dadosToken", 0), ("dadosToken", "dadosConfig", 0), ("dadosConfig", "dadosModelo", 0), ("dadosModelo", "dadosReservas", 0),
    ("dadosReservas", "dadosFila", 0), ("dadosFila", "dadosMontar", 0), ("dadosMontar", "dadosResponder", 0),
    ("acaoGatilho", "acaoToken", 0), ("acaoToken", "acaoConfig", 0), ("acaoConfig", "acaoReservas", 0), ("acaoReservas", "acaoFila", 0),
    ("acaoFila", "acaoValidar", 0), ("acaoValidar", "acaoQualAba", 0),
    ("acaoQualAba", "acaoAtualizarConfig", 0), ("acaoQualAba", "acaoAtualizarReserva", 1),
    ("acaoQualAba", "acaoAtualizarFila", 2), ("acaoQualAba", "acaoResponder", 3),
    ("acaoAtualizarConfig", "acaoResponder", 0), ("acaoAtualizarReserva", "acaoResponder", 0),
    ("acaoAtualizarFila", "acaoResponder", 0),
    ("resumoGatilho", "resumoToken", 0), ("resumoToken", "resumoConfig", 0), ("resumoConfig", "resumoPreparar", 0), ("resumoPreparar", "resumoValido", 0),
    ("resumoValido", "resumoGemini", 0), ("resumoValido", "resumoRecusar", 1),
    ("resumoGemini", "resumoLer", 0), ("resumoLer", "resumoLog", 0), ("resumoLog", "resumoResponder", 0),
]

GRUPOS = [
    ("Dados do painel", ["dadosToken", "dadosConfig", "dadosModelo", "dadosReservas", "dadosFila", "dadosMontar", "dadosResponder"],
     "Confere a senha, lê config, modelo, reservas e fila e devolve um JSON limpo para o painel"),
    ("Ações do painel", ["acaoToken", "acaoConfig", "acaoReservas", "acaoFila", "acaoValidar", "acaoQualAba", "acaoAtualizarConfig",
                         "acaoAtualizarReserva", "acaoAtualizarFila", "acaoResponder"],
     "Só 6 ações permitidas, cada uma muda uma linha só; o resto é recusado sem escrever nada"),
    ("Resumo com IA", ["resumoToken", "resumoConfig", "resumoPreparar", "resumoValido", "resumoGemini", "resumoLer", "resumoLog",
                       "resumoResponder", "resumoRecusar"],
     "Gemini transforma os números do turno em poucas frases; registra tudo no log_ia"),
]

NOTAS = [
    ("nota5", "## 5. Painel: dados (restaurante)\nO painel em Streamlit lê config, modelo, reservas e fila por aqui. "
              "Exige a senha do painel no cabeçalho x-painel-token. A senha certa fica numa planilha privada e nunca volta na resposta.",
     ["dadosGatilho", "dadosToken", "dadosConfig", "dadosModelo", "dadosReservas", "dadosFila", "dadosMontar", "dadosResponder"], 4),
    ("nota6", "## 6. Painel: ações (restaurante)\nSó 6 ações permitidas: chuva, chegou, faltou, desfazer, sentou e desistiu. "
              "Cada uma muda uma linha só. Qualquer outra coisa é recusada sem escrever nada.",
     ["acaoGatilho", "acaoToken", "acaoConfig", "acaoReservas", "acaoFila", "acaoValidar", "acaoQualAba", "acaoAtualizarConfig",
      "acaoAtualizarReserva", "acaoAtualizarFila", "acaoResponder"], 3),
    ("nota7", "## 7. Painel: resumo com IA\nO painel manda só números já calculados em Python. O Gemini transforma em "
              "poucas frases para a equipe, sem mudar a recomendação. Tudo vai para a aba log_ia.",
     ["resumoGatilho", "resumoToken", "resumoConfig", "resumoPreparar", "resumoValido", "resumoGemini", "resumoLer", "resumoLog",
      "resumoResponder", "resumoRecusar"], 5),
]


# ---------------------------------------------------------------- saída 1: código SDK
def _sdk_no(var, n):
    cfg = {"name": n["name"], "position": n["position"], **n.get("ajustes", {}), "parameters": n["parameters"]}
    if n.get("credentials"):
        cfg["credentials"] = n["credentials"]
    corpo = json.dumps(cfg, ensure_ascii=True)
    if n["type"] == "n8n-nodes-base.if":
        return f"const {var} = ifElse({{ version: {n['typeVersion']}, config: {corpo} }});\n"
    if n["type"] == "n8n-nodes-base.switch":
        return f"const {var} = switchCase({{ version: {n['typeVersion']}, config: {corpo} }});\n"
    funcao = "trigger" if n.get("gatilho") else "node"
    amostra = json.dumps(n.get("amostra", [{}]), ensure_ascii=True)
    return f"const {var} = {funcao}({{ type: '{n['type']}', version: {n['typeVersion']}, config: {corpo}, output: {amostra} }});\n"


def sdk_declaracoes():
    c = "".join(_sdk_no(var, n) for var, n in NOS.items())
    for var, texto, nos, cor in NOTAS:
        c += f"const {var} = sticky({json.dumps(texto, ensure_ascii=True)}, [{', '.join(nos)}], {{ color: {cor} }});\n"
    return c


def sdk_montagem():
    """Trecho encadeado depois de workflow(...)."""
    linhas = [
        "  .add(dadosGatilho).to(dadosToken).to(dadosConfig).to(dadosModelo).to(dadosReservas).to(dadosFila).to(dadosMontar).to(dadosResponder)",
        "  .add(acaoGatilho).to(acaoToken).to(acaoConfig).to(acaoReservas).to(acaoFila).to(acaoValidar)",
        "  .to(acaoQualAba.onCase(0, acaoAtualizarConfig.to(acaoResponder)).onCase(1, acaoAtualizarReserva.to(acaoResponder))"
        ".onCase(2, acaoAtualizarFila.to(acaoResponder)).onCase(3, acaoResponder))",
        "  .add(resumoGatilho).to(resumoToken).to(resumoConfig).to(resumoPreparar)",
        "  .to(resumoValido.onTrue(resumoGemini.to(resumoLer).to(resumoLog).to(resumoResponder)).onFalse(resumoRecusar))",
        "  " + "".join(f".add({var})" for var, *_ in NOTAS),
    ]
    for nome, nos, descricao in GRUPOS:
        linhas.append(f"  .group({json.dumps(nome, ensure_ascii=False)}, [{', '.join(nos)}], "
                      f"{{ description: {json.dumps(descricao, ensure_ascii=False)} }})")
    return "\n".join(linhas)


# ---------------------------------------------------------------- saída 2: operações para o fluxo publicado
def operacoes():
    ops = []
    for n in NOS.values():
        no = {k: n[k] for k in ("name", "type", "typeVersion", "position", "parameters")}
        if n.get("credentials"):
            no["credentials"] = n["credentials"]
        ops.append({"type": "addNode", "node": no})
        if n.get("ajustes"):
            ops.append({"type": "setNodeSettings", "nodeName": n["name"], "settings": n["ajustes"]})
    for origem, destino, saida in LIGACOES:
        ops.append({"type": "addConnection", "source": NOS[origem]["name"], "target": NOS[destino]["name"],
                    "sourceIndex": saida, "targetIndex": 0})
    for var, texto, nos, cor in NOTAS:
        # Cada nota ocupa a faixa toda (420 px de altura por faixa), sem invadir a vizinha.
        xs = [NOS[v]["position"][0] for v in nos]
        y_faixa = NOS[nos[0]]["position"][1]
        ops.append({"type": "addNode", "node": {
            "name": f"Nota {var[-1]}", "type": "n8n-nodes-base.stickyNote", "typeVersion": 1,
            "position": [min(xs) - 60, y_faixa - 200],
            "parameters": {"content": texto, "color": cor, "width": max(xs) - min(xs) + 240,
                           "height": 440 if var == "nota7" else 400}}})
    for nome, nos, descricao in GRUPOS:
        ops.append({"type": "addNodeGroup", "name": nome, "description": descricao,
                    "nodeNames": [NOS[v]["name"] for v in nos]})
    return ops


if __name__ == "__main__":
    ops = operacoes()
    saida = PASTA / "sdk" / "operacoes_painel.json"
    saida.write_text(json.dumps(ops, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{saida.name}: {len(ops)} operações")
