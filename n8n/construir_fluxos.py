"""
Mesa Certa | Etapa 3: gera os 4 fluxos do n8n (arquivos .json para importar)

Por que gerar por script em vez de montar à mão?
- O código JavaScript dos nós fica em arquivos separados (n8n/js), fáceis de ler e testar.
- O prompt da IA fica em n8n/prompts, com versão. Mudou o prompt? Rode de novo e reimporte.
- O ID da planilha fica num lugar só.

Uso:  python n8n/construir_fluxos.py
Saída: n8n/fluxos/1_nova_reserva.json ... 4_entrar_na_fila.json
"""

import json
import uuid
from pathlib import Path

PASTA = Path(__file__).parent
ID_PLANILHA = "1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4"
VERSAO_PROMPT = "v2"
PROMPT = (PASTA / "prompts" / f"interpretar_resposta_{VERSAO_PROMPT}.txt").read_text(encoding="utf-8").strip()
UTIL = (PASTA / "js" / "util.js").read_text(encoding="utf-8")
ESTATISTICA = (PASTA / "js" / "estatistica.js").read_text(encoding="utf-8")


def uid():
    return str(uuid.uuid4())


def codigo(arquivo, com_cerebro=True, extra="", com_estatistica=False):
    js = (PASTA / "js" / arquivo).read_text(encoding="utf-8")
    partes = ([UTIL] if com_cerebro else []) + ([ESTATISTICA] if com_estatistica else [])
    if extra:
        partes.append(extra)
    partes.append(js)
    return "\n".join(partes)


# --------------------------------------------------------------------------- nós
def no(nome, tipo, versao, pos, params, **extra):
    n = {"parameters": params, "id": uid(), "name": nome, "type": tipo,
         "typeVersion": versao, "position": pos}
    n.update(extra)
    return n


def form_trigger(nome, pos, caminho, titulo, descricao, campos, botao):
    return no(nome, "n8n-nodes-base.formTrigger", 2.5, pos, {
        "formTitle": titulo,
        "formDescription": descricao,
        "formFields": {"values": campos},
        "responseMode": "lastNode",
        "options": {"path": caminho, "buttonLabel": botao, "appendAttribution": False},
    }, webhookId=uid())


def campo(rotulo, nome, tipo="text", obrigatorio=True, opcoes=None, placeholder=None, padrao=None):
    c = {"fieldLabel": rotulo, "fieldName": nome, "fieldType": tipo, "requiredField": obrigatorio}
    if opcoes:
        c["fieldOptions"] = {"values": [{"option": o} for o in opcoes]}
    if placeholder:
        c["placeholder"] = placeholder
    if padrao:
        c["defaultValue"] = padrao
    return c


def planilha(aba):
    return {
        "documentId": {"__rl": True, "value": ID_PLANILHA, "mode": "id"},
        "sheetName": {"__rl": True, "value": aba, "mode": "name"},
    }


def ler(nome, pos, aba, uma_vez=True):
    p = {"authentication": "oAuth2", "resource": "sheet", "operation": "read", **planilha(aba),
         "filtersUI": {}, "options": {}}
    extra = {"alwaysOutputData": True}
    if uma_vez:
        extra["executeOnce"] = True
    return no(nome, "n8n-nodes-base.googleSheets", 4.6, pos, p, **extra)


def acrescentar(nome, pos, aba):
    return no(nome, "n8n-nodes-base.googleSheets", 4.6, pos, {
        "authentication": "oAuth2", "resource": "sheet", "operation": "append", **planilha(aba),
        "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []},
        # useAppend: sem ele o n8n grava texto vazio nas colunas que o item não tem,
        # inclusive p_no_show, e isso quebra a ARRAYFORMULA da aba reservas com #REF!.
        "options": {"cellFormat": "RAW", "handlingExtraData": "ignoreIt", "useAppend": True},
    })


def atualizar(nome, pos, aba, chave):
    return no(nome, "n8n-nodes-base.googleSheets", 4.6, pos, {
        "authentication": "oAuth2", "resource": "sheet", "operation": "update", **planilha(aba),
        "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [chave], "schema": []},
        "options": {"cellFormat": "RAW", "handlingExtraData": "ignoreIt"},
    })


def code(nome, pos, js):
    return no(nome, "n8n-nodes-base.code", 2, pos,
              {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": js})


def tela_final(nome, pos, titulo, mensagem):
    return no(nome, "n8n-nodes-base.form", 2.3, pos, {
        "operation": "completion", "respondWith": "text",
        "completionTitle": titulo, "completionMessage": mensagem,
        "options": {"appendAttribution": False},
    }, webhookId=uid())


def ligar(*nomes):
    """Liga os nós em sequência: A -> B -> C."""
    c = {}
    for a, b in zip(nomes, nomes[1:]):
        c.setdefault(a, {"main": [[]]})["main"][0].append({"node": b, "type": "main", "index": 0})
    return c


def fluxo(nome, nos, conexoes):
    return {
        "name": nome,
        "nodes": nos,
        "connections": conexoes,
        "settings": {"executionOrder": "v1", "timezone": "America/Sao_Paulo"},
        "pinData": {},
        "meta": {"templateCredsSetupCompleted": False},
    }


X = lambda i: [i * 240, 300]
TURNOS = ["19:00", "20:00", "21:00"]

# --------------------------------------------------------------------------- fluxo 1
f1 = fluxo("Mesa Certa 1 | Nova reserva", [
    form_trigger("Formulário de reserva", X(0), "mesa-certa-reserva", "Reserve sua mesa",
                 "Cantina Exemplo (restaurante fictício, criado para demonstração). Reservas para a noite de sexta.",
                 [campo("Seu nome", "nome", placeholder="Ex.: Ana"),
                  campo("Horário", "turno", "dropdown", opcoes=TURNOS),
                  campo("Quantas pessoas?", "pessoas", "number", placeholder="2"),
                  campo("Histórico do cliente (simulação para a demo; em produção viria do iFood)", "historico",
                        "dropdown", opcoes=["Primeira reserva aqui", "Já reservou e sempre veio",
                                            "Já faltou 1 vez", "Já faltou 2 vezes"])],
                 "Reservar"),
    ler("Ler config", X(1), "config", uma_vez=False),
    code("Montar reserva", X(2), codigo("wf1_montar_reserva.js")),
    acrescentar("Salvar reserva", X(3), "reservas"),
    tela_final("Tela de confirmação", X(4), "Reserva registrada!",
               "={{ $('Montar reserva').first().json.nome }}, sua mesa para "
               "{{ $('Montar reserva').first().json.tamanho_grupo }} pessoas às "
               "{{ $('Montar reserva').first().json.turno }} está reservada.<br><br>"
               "Código da reserva: <b>{{ $('Montar reserva').first().json.id_reserva }}</b><br><br>"
               "Perto do horário, podemos pedir uma confirmação rápida."),
], ligar("Formulário de reserva", "Ler config", "Montar reserva", "Salvar reserva", "Tela de confirmação"))

# --------------------------------------------------------------------------- fluxo 2
f2 = fluxo("Mesa Certa 2 | Enviar confirmações", [
    no("Abrir confirmações", "n8n-nodes-base.webhook", 2, X(0),
       {"httpMethod": "GET", "path": "mesa-certa-confirmacoes", "responseMode": "responseNode", "options": {}},
       webhookId=uid()),
    ler("Ler reservas", X(1), "reservas", uma_vez=False),
    ler("Ler config", X(2), "config"),
    code("Selecionar e montar página", X(3), codigo("wf2_selecionar.js")),
    no("Responder com a página", "n8n-nodes-base.respondToWebhook", 1.1, X(4), {
        "respondWith": "text", "responseBody": "={{ $json.html }}",
        "options": {"responseHeaders": {"entries": [
            {"name": "Content-Type", "value": "text/html; charset=utf-8"}]}},
    }),
    code("Separar atualizações", X(5), codigo("wf2_separar.js", com_cerebro=False)),
    atualizar("Marcar como enviada", X(6), "reservas", "id_reserva"),
], ligar("Abrir confirmações", "Ler reservas", "Ler config", "Selecionar e montar página",
         "Responder com a página", "Separar atualizações", "Marcar como enviada"))

# --------------------------------------------------------------------------- fluxo 3
constantes = f"const PROMPT_SISTEMA = {json.dumps(PROMPT, ensure_ascii=False)};\nconst VERSAO_PROMPT = '{VERSAO_PROMPT}';\n"
gemini = no("Perguntar ao Gemini", "n8n-nodes-base.httpRequest", 4.2, X(4), {
    "method": "POST",
    "url": "={{ 'https://generativelanguage.googleapis.com/v1beta/models/' + $json.modelo_ia + ':generateContent' }}",
    "authentication": "genericCredentialType",
    "genericAuthType": "httpHeaderAuth",
    "sendBody": True,
    "specifyBody": "json",
    "jsonBody": "={{ JSON.stringify($json.corpo) }}",
    "options": {"timeout": 15000},
}, onError="continueRegularOutput", retryOnFail=True, maxTries=3, waitBetweenTries=2000)

se = no("Tem algo a atualizar?", "n8n-nodes-base.if", 2.2, [6 * 240, 300], {
    "conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
        "conditions": [{"id": uid(), "leftValue": "={{ $json.atualizar }}", "rightValue": "",
                        "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
        "combinator": "and",
    },
    "options": {},
})

f3_nos = [
    form_trigger("Formulário de resposta", X(0), "mesa-certa-resposta", "Confirme sua reserva",
                 "Cantina Exemplo. Responda com suas palavras: confirmar, avisar atraso, mudar o número de pessoas ou cancelar.",
                 [campo("Código da reserva", "codigo", placeholder="Ex.: N009"),
                  campo("Sua resposta", "mensagem", "textarea",
                        placeholder="Ex.: vou atrasar uns 20 minutos e seremos 3")],
                 "Enviar"),
    ler("Ler reservas", X(1), "reservas", uma_vez=False),
    ler("Ler config", X(2), "config"),
    code("Preparar pergunta para a IA", X(3), codigo("wf3_preparar.js", extra=constantes)),
    gemini,
    code("Validar e decidir", X(5), codigo("wf3_validar.js")),
    se,
    atualizar("Atualizar reserva", [7 * 240, 200], "reservas", "id_reserva"),
    code("Preparar log", [8 * 240, 300], codigo("wf3_preparar_log.js", com_cerebro=False)),
    acrescentar("Registrar no log da IA", [9 * 240, 300], "log_ia"),
    tela_final("Tela de resposta", [10 * 240, 300], "Recebemos sua resposta",
               "={{ $('Validar e decidir').first().json.detalhes.mensagem_cliente }}"),
]
f3_con = ligar("Formulário de resposta", "Ler reservas", "Ler config", "Preparar pergunta para a IA",
               "Perguntar ao Gemini", "Validar e decidir", "Tem algo a atualizar?")
f3_con["Tem algo a atualizar?"] = {"main": [
    [{"node": "Atualizar reserva", "type": "main", "index": 0}],   # verdadeiro
    [{"node": "Preparar log", "type": "main", "index": 0}],        # falso
]}
f3_con.update(ligar("Atualizar reserva", "Preparar log", "Registrar no log da IA", "Tela de resposta"))
f3 = fluxo("Mesa Certa 3 | Resposta do cliente (IA)", f3_nos, f3_con)

# --------------------------------------------------------------------------- fluxo 4
f4 = fluxo("Mesa Certa 4 | Entrar na fila", [
    form_trigger("Formulário da fila", X(0), "mesa-certa-fila", "Fila de espera",
                 "Cantina Exemplo. Entre na fila pelo celular e veja quanto tempo deve esperar.",
                 [campo("Seu nome", "nome", placeholder="Ex.: Bruno"),
                  campo("Quantas pessoas?", "pessoas", "number", placeholder="2"),
                  campo("Horário", "turno", "dropdown", opcoes=TURNOS, padrao="20:00")],
                 "Entrar na fila"),
    ler("Ler config", X(1), "config", uma_vez=False),
    ler("Ler reservas", X(2), "reservas"),
    ler("Ler fila", X(3), "fila"),
    code("Calcular espera", X(4), codigo("wf4_calcular.js", com_estatistica=True)),
    acrescentar("Salvar na fila", X(5), "fila"),
    tela_final("Tela da fila", X(6), "Você está na fila",
               "={{ $('Calcular espera').first().json.detalhes.mensagem_cliente }}"),
], ligar("Formulário da fila", "Ler config", "Ler reservas", "Ler fila", "Calcular espera",
         "Salvar na fila", "Tela da fila"))

# --------------------------------------------------------------------------- salvar
saida = PASTA / "fluxos"
saida.mkdir(exist_ok=True)
for arquivo, f in [("1_nova_reserva.json", f1), ("2_enviar_confirmacoes.json", f2),
                   ("3_resposta_do_cliente.json", f3), ("4_entrar_na_fila.json", f4)]:
    (saida / arquivo).write_text(json.dumps(f, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{arquivo}: {len(f['nodes'])} nós")
