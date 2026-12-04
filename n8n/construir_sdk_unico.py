"""
Mesa Certa | junta os 4 fluxos num único fluxo do n8n (um canvas só, 4 gatilhos).

Cada parte vira uma faixa horizontal no canvas. Como o n8n exige nomes de nó únicos,
os nós de leitura ganham o nome da faixa entre parênteses, por exemplo "Ler config (fila)",
e o JavaScript de cada faixa é ajustado para apontar para esses nomes.

As faixas 5 a 7 (painel da recepção) vêm de faixas_painel.py.

Saída: n8n/sdk/0_mesa_certa_completo.ts
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import faixas_painel  # noqa: E402  (faixas 5 a 7: painel da recepção)

PASTA = Path(__file__).parent
ID_PLANILHA = "1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4"
CRED_SHEETS = "{ googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }"
CRED_GEMINI = "{ httpHeaderAuth: { id: 'aDeLiuK1JAVt61Kd', name: 'Header Auth account' } }"
VERSAO_PROMPT = "v2"
PROMPT = (PASTA / "prompts" / f"interpretar_resposta_{VERSAO_PROMPT}.txt").read_text(encoding="utf-8").strip()
UTIL = (PASTA / "js" / "util.js").read_text(encoding="utf-8")
ESTATISTICA = (PASTA / "js" / "estatistica.js").read_text(encoding="utf-8")


def s(texto):
    return json.dumps(texto, ensure_ascii=True)


def js(arquivo, renomear, com_util=True, com_estatistica=False, extra=""):
    partes = ([UTIL] if com_util else []) + ([ESTATISTICA] if com_estatistica else [])
    if extra:
        partes.append(extra)
    codigo = (PASTA / "js" / arquivo).read_text(encoding="utf-8")
    for antigo, novo in renomear.items():
        codigo = codigo.replace(f"$('{antigo}')", f"$('{novo}')")
    partes.append(codigo)
    return s("\n".join(partes))


def pos(coluna, faixa, dy=0):
    return f"[{240 + coluna * 260}, {160 + faixa * 420 + dy}]"


def planilha(aba):
    return (f"documentId: {{ __rl: true, mode: 'id', value: '{ID_PLANILHA}', cachedResultName: 'Mesa Certa Base' }}, "
            f"sheetName: {{ __rl: true, mode: 'name', value: '{aba}' }}")


def ler(var, nome, aba, p, uma_vez, amostra, sempre_saida=False):
    extra = (", executeOnce: true" if uma_vez else "") + (", alwaysOutputData: true" if sempre_saida else "")
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {{
    name: {s(nome)}, position: {p}{extra},
    parameters: {{ resource: 'sheet', operation: 'read', authentication: 'oAuth2', {planilha(aba)}, filtersUI: {{}}, options: {{}} }},
    credentials: {CRED_SHEETS}
  }},
  output: {amostra}
}});
"""


def gravar(var, nome, aba, p, operacao, amostra, chave=None):
    casar = f", matchingColumns: ['{chave}']" if chave else ""
    # useAppend só no append: sem ele o n8n grava texto vazio nas colunas que o item não tem,
    # inclusive p_no_show, e isso quebra a ARRAYFORMULA da aba reservas com #REF!.
    anexar = ", useAppend: true" if operacao == "append" else ""
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {{
    name: {s(nome)}, position: {p},
    parameters: {{
      resource: 'sheet', operation: '{operacao}', authentication: 'oAuth2', {planilha(aba)},
      columns: {{ mappingMode: 'autoMapInputData', value: {{}}, schema: []{casar} }},
      options: {{ cellFormat: 'RAW', handlingExtraData: 'ignoreIt'{anexar} }}
    }},
    credentials: {CRED_SHEETS}
  }},
  output: {amostra}
}});
"""


def codigo(var, nome, p, jscode, amostra):
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.code', version: 2,
  config: {{ name: {s(nome)}, position: {p}, parameters: {{ mode: 'runOnceForAllItems', language: 'javaScript', jsCode: {jscode} }} }},
  output: {amostra}
}});
"""


def formulario(var, nome, p, caminho, titulo, descricao, campos, botao, amostra):
    return f"""const {var} = trigger({{
  type: 'n8n-nodes-base.formTrigger', version: 2.7,
  config: {{
    name: {s(nome)}, position: {p},
    parameters: {{
      formTitle: {s(titulo)},
      formDescription: {s(descricao)},
      formFields: {{ values: {json.dumps(campos, ensure_ascii=True)} }},
      responseMode: 'lastNode',
      options: {{ path: '{caminho}', buttonLabel: {s(botao)}, appendAttribution: false }}
    }}
  }},
  output: {amostra}
}});
"""


def tela(var, nome, p, titulo, mensagem_expr):
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.form', version: 2.6,
  config: {{
    name: {s(nome)}, position: {p},
    parameters: {{ operation: 'completion', respondWith: 'text', completionTitle: {s(titulo)}, completionMessage: expr({s(mensagem_expr)}), options: {{ appendAttribution: false }} }}
  }},
  output: [{{}}]
}});
"""


def campo(rotulo, nome, tipo="text", opcoes=None, placeholder=None, padrao=None):
    c = {"fieldLabel": rotulo, "fieldName": nome, "fieldType": tipo, "requiredField": True}
    if opcoes:
        c["fieldOptions"] = {"values": [{"option": o} for o in opcoes]}
    if placeholder:
        c["placeholder"] = placeholder
    if padrao:
        c["defaultValue"] = padrao
    return c


TURNOS = ["19:00", "20:00", "21:00"]
CONFIG_AMOSTRA = "[{ parametro: 'mesas_total', valor: 20, descricao: '' }, { parametro: 'url_n8n', valor: '', descricao: '' }]"
RESERVAS_AMOSTRA = ("[{ id_reserva: 'N009', nome: 'Lia', turno: '20:00', tamanho_grupo: 6, antecedencia_dias: 21, "
                    "primeira_reserva: 0, faltas_anteriores: 2, confirmada: 0, status: 'pendente', "
                    "confirmacao_enviada_em: '', p_no_show: 0.62 }]")

c = "import { workflow, node, trigger, sticky, ifElse, switchCase, expr } from '@n8n/workflow-sdk';\n\n"

# ============================================================ faixa 1: nova reserva
r1 = {"Formulário de reserva": "1. Formulário de reserva", "Ler config": "Ler config (reserva)"}
c += formulario("formReserva", "1. Formulário de reserva", pos(0, 0), "mesa-certa-reserva", "Reserve sua mesa",
                "Cantina Exemplo (restaurante fictício, criado para demonstração). Reservas para a noite de sexta.",
                [campo("Seu nome", "nome", placeholder="Ex.: Ana"),
                 campo("Horário", "turno", "dropdown", opcoes=TURNOS),
                 campo("Quantas pessoas?", "pessoas", "number", placeholder="2"),
                 campo("Histórico do cliente (simulação para a demo; em produção viria do iFood)", "historico",
                       "dropdown", opcoes=["Primeira reserva aqui", "Já reservou e sempre veio",
                                           "Já faltou 1 vez", "Já faltou 2 vezes"])],
                "Reservar", "[{ nome: 'Ana', turno: '20:00', pessoas: 4, historico: 'Já faltou 1 vez' }]")
c += ler("lerConfig1", "Ler config (reserva)", "config", pos(1, 0), False, CONFIG_AMOSTRA)
c += codigo("montarReserva", "Montar reserva", pos(2, 0), js("wf1_montar_reserva.js", r1),
            "[{ id_reserva: 'R123456', nome: 'Ana', turno: '20:00', tamanho_grupo: 4, antecedencia_dias: 2, "
            "primeira_reserva: 0, faltas_anteriores: 1, confirmada: 0, status: 'pendente', "
            "criada_em: '2026-12-09 19:00', atualizada_em: '2026-12-09 19:00' }]")
c += gravar("salvarReserva", "Salvar reserva", "reservas", pos(3, 0), "append", "[{ id_reserva: 'R123456' }]")
c += tela("telaReserva", "Tela de confirmação", pos(4, 0), "Reserva registrada!",
          "{{ $('Montar reserva').first().json.nome }}, sua mesa para "
          "{{ $('Montar reserva').first().json.tamanho_grupo }} pessoas às "
          "{{ $('Montar reserva').first().json.turno }} está reservada.<br><br>"
          "Código da reserva: <b>{{ $('Montar reserva').first().json.id_reserva }}</b><br><br>"
          "Perto do horário, podemos pedir uma confirmação rápida.")

# ============================================================ faixa 2: confirmações
r2 = {"Abrir confirmações": "2. Abrir confirmações", "Ler config": "Ler config (confirmações)",
      "Ler reservas": "Ler reservas (confirmações)"}
c += f"""const abrirConfirmacoes = trigger({{
  type: 'n8n-nodes-base.webhook', version: 2.2,
  config: {{ name: '2. Abrir confirmações', position: {pos(0, 1)}, parameters: {{ httpMethod: 'GET', path: 'mesa-certa-confirmacoes', responseMode: 'responseNode', options: {{}} }} }},
  output: [{{ headers: {{ host: 'exemplo.app.n8n.cloud' }}, query: {{ turno: '20:00' }}, params: {{}}, body: {{}} }}]
}});
"""
c += ler("lerReservas2", "Ler reservas (confirmações)", "reservas", pos(1, 1), False, RESERVAS_AMOSTRA)
c += ler("lerConfig2", "Ler config (confirmações)", "config", pos(2, 1), True, CONFIG_AMOSTRA)
c += codigo("selecionar", "Selecionar e montar página", pos(3, 1), js("wf2_selecionar.js", r2),
            "[{ html: '<html></html>', atualizacoes: [{ id_reserva: 'N009', confirmacao_enviada_em: '2026-12-09 18:00', atualizada_em: '2026-12-09 18:00' }] }]")
c += f"""const responderPagina = node({{
  type: 'n8n-nodes-base.respondToWebhook', version: 1.5,
  config: {{
    name: 'Responder com a página', position: {pos(4, 1)},
    parameters: {{ respondWith: 'text', responseBody: expr('{{{{ $json.html }}}}'), options: {{ responseHeaders: {{ entries: [{{ name: 'Content-Type', value: 'text/html; charset=utf-8' }}] }}, enableStreaming: false }} }}
  }},
  output: [{{ html: '<html></html>' }}]
}});
"""
c += codigo("separar", "Separar atualizações", pos(5, 1), js("wf2_separar.js", r2, com_util=False),
            "[{ id_reserva: 'N009', confirmacao_enviada_em: '2026-12-09 18:00', atualizada_em: '2026-12-09 18:00' }]")
c += gravar("marcarEnviada", "Marcar como enviada", "reservas", pos(6, 1), "update", "[{ id_reserva: 'N009' }]",
            chave="id_reserva")

# ============================================================ faixa 3: resposta do cliente
r3 = {"Formulário de resposta": "3. Formulário de resposta", "Ler config": "Ler config (resposta)",
      "Ler reservas": "Ler reservas (resposta)"}
constantes = f"const PROMPT_SISTEMA = {json.dumps(PROMPT, ensure_ascii=False)};\nconst VERSAO_PROMPT = '{VERSAO_PROMPT}';\n"
c += formulario("formResposta", "3. Formulário de resposta", pos(0, 2), "mesa-certa-resposta", "Confirme sua reserva",
                "Cantina Exemplo. Responda com suas palavras: confirmar, avisar atraso, mudar o número de pessoas ou cancelar.",
                [campo("Código da reserva", "codigo", placeholder="Ex.: N009"),
                 campo("Sua resposta", "mensagem", "textarea", placeholder="Ex.: vou atrasar uns 20 minutos e seremos 3")],
                "Enviar", "[{ codigo: 'N009', mensagem: 'vou atrasar uns 30 minutos' }]")
c += ler("lerReservas3", "Ler reservas (resposta)", "reservas", pos(1, 2), False, RESERVAS_AMOSTRA)
c += ler("lerConfig3", "Ler config (resposta)", "config", pos(2, 2), True, CONFIG_AMOSTRA)
c += codigo("preparar", "Preparar pergunta para a IA", pos(3, 2), js("wf3_preparar.js", r3, extra=constantes),
            "[{ codigo: 'N009', mensagem: 'vou atrasar uns 30 minutos', modelo_ia: 'gemini-3.1-flash-lite', versao_prompt: 'v2', "
            "reserva: { id_reserva: 'N009', nome: 'Lia', turno: '20:00', tamanho_grupo: 6, status: 'pendente' }, corpo: { contents: [] } }]")
c += f"""const gemini = node({{
  type: 'n8n-nodes-base.httpRequest', version: 4.5,
  config: {{
    name: 'Perguntar ao Gemini', position: {pos(4, 2)}, onError: 'continueRegularOutput', retryOnFail: true, maxTries: 3, waitBetweenTries: 2000,
    parameters: {{
      method: 'POST',
      url: expr("{{{{ 'https://generativelanguage.googleapis.com/v1beta/models/' + $json.modelo_ia + ':generateContent' }}}}"),
      authentication: 'genericCredentialType',
      genericAuthType: 'httpHeaderAuth',
      sendBody: true,
      contentType: 'json',
      specifyBody: 'json',
      jsonBody: expr('{{{{ JSON.stringify($json.corpo) }}}}'),
      options: {{ timeout: 15000 }}
    }},
    credentials: {CRED_GEMINI}
  }},
  output: [{{ candidates: [{{ content: {{ parts: [{{ text: '{{"vai_comparecer":"sim","atraso_min":30,"novo_tamanho_grupo":null,"certeza":"alta","resumo":"Confirma com 30 min de atraso"}}' }}] }} }}] }}]
}});
"""
c += codigo("validar", "Validar e decidir", pos(5, 2), js("wf3_validar.js", r3),
            "[{ atualizar: true, id_reserva: 'N009', status: 'confirmada', confirmada: 1, atraso_min: 30, "
            "resposta_cliente: 'vou atrasar uns 30 minutos', ia_interpretacao: '{}', ia_certeza: 'alta', atualizada_em: '2026-12-09 18:00', "
            "detalhes: { decisao: 'confirmada', mensagem_cliente: 'Obrigado, Lia!', ia: {}, log: { quando: '2026-12-09 18:00', fluxo: 'resposta_cliente', "
            "id_referencia: 'N009', entrada: 'vou atrasar', saida_json: '{}', modelo_ia: 'gemini-3.1-flash-lite', versao_prompt: 'v2' } } }]")
c += f"""const temAtualizacao = ifElse({{
  version: 2.2,
  config: {{
    name: 'Tem algo a atualizar?', position: {pos(6, 2)},
    parameters: {{
      conditions: {{
        options: {{ caseSensitive: true, leftValue: '', typeValidation: 'strict', version: 2 }},
        conditions: [{{ leftValue: expr('{{{{ $json.atualizar }}}}'), rightValue: '', operator: {{ type: 'boolean', operation: 'true', singleValue: true }} }}],
        combinator: 'and'
      }},
      options: {{}}
    }}
  }}
}});
"""
c += gravar("atualizarReserva", "Atualizar reserva", "reservas", pos(7, 2, -110), "update", "[{ id_reserva: 'N009' }]",
            chave="id_reserva")
c += codigo("prepararLog", "Preparar log", pos(8, 2), js("wf3_preparar_log.js", r3, com_util=False),
            "[{ quando: '2026-12-09 18:00', fluxo: 'resposta_cliente', id_referencia: 'N009', entrada: 'vou atrasar', "
            "saida_json: '{}', modelo_ia: 'gemini-3.1-flash-lite', versao_prompt: 'v2' }]")
c += gravar("registrarLog", "Registrar no log da IA", "log_ia", pos(9, 2), "append", "[{ quando: '2026-12-09 18:00' }]")
c += tela("telaResposta", "Tela de resposta", pos(10, 2), "Recebemos sua resposta",
          "{{ $('Validar e decidir').first().json.detalhes.mensagem_cliente }}")

# ============================================================ faixa 4: fila
r4 = {"Formulário da fila": "4. Formulário da fila", "Ler config": "Ler config (fila)",
      "Ler reservas": "Ler reservas (fila)"}
c += formulario("formFila", "4. Formulário da fila", pos(0, 3), "mesa-certa-fila", "Fila de espera",
                "Cantina Exemplo. Entre na fila pelo celular e veja quanto tempo deve esperar.",
                [campo("Seu nome", "nome", placeholder="Ex.: Bruno"),
                 campo("Quantas pessoas?", "pessoas", "number", placeholder="2"),
                 campo("Horário", "turno", "dropdown", opcoes=TURNOS, padrao="20:00")],
                "Entrar na fila", "[{ nome: 'Bruno', pessoas: 3, turno: '20:00' }]")
c += ler("lerConfig4", "Ler config (fila)", "config", pos(1, 3), False, CONFIG_AMOSTRA)
c += ler("lerReservas4", "Ler reservas (fila)", "reservas", pos(2, 3), True, RESERVAS_AMOSTRA)
c += ler("lerFila", "Ler fila", "fila", pos(3, 3), True, "[{ id_grupo: 'F001', turno: '20:00', status: 'esperando' }]",
         sempre_saida=True)
c += codigo("calcularEspera", "Calcular espera", pos(4, 3), js("wf4_calcular.js", r4, com_estatistica=True),
            "[{ id_grupo: 'F123456', nome: 'Bruno', tamanho_grupo: 3, turno: '20:00', entrou_em: '2026-12-09 20:05', "
            "espera_estimada_min: 25, espera_ate_min: 36, status: 'esperando', origem: 'app', "
            "detalhes: { mensagem_cliente: 'Você é o 3º grupo', mesas_cedidas: 1, mesas_para_fila: 9, grupos_na_frente: 2 } }]")
c += gravar("salvarFila", "Salvar na fila", "fila", pos(5, 3), "append", "[{ id_grupo: 'F123456' }]")
c += tela("telaFila", "Tela da fila", pos(6, 3), "Você está na fila",
          "{{ $('Calcular espera').first().json.detalhes.mensagem_cliente }}")

# ============================================================ notas e montagem
notas = [
    ("nota1", "## 1. Nova reserva (cliente)\nO cliente reserva pelo formulário. O código monta a linha e a planilha calcula sozinha a chance de falta (coluna p_no_show).",
     "[formReserva, lerConfig1, montarReserva, salvarReserva, telaReserva]", 4),
    ("nota2", "## 2. Confirmações (restaurante)\nPágina com as reservas de risco acima do limite da config e uma mensagem pronta para cada uma. Mensagem fixa: aqui não precisa de IA. Use ?todos=1 para reenviar e ?turno=20:00 para filtrar.",
     "[abrirConfirmacoes, lerReservas2, lerConfig2, selecionar, responderPagina, separar, marcarEnviada]", 3),
    ("nota3", "## 3. Resposta do cliente: IA nas pontas, estatística no meio\nO Gemini só classifica a resposta. Quem decide é a regra fixa em Validar e decidir, com uma segunda camada contra injeção. Tudo vai para a aba log_ia.",
     "[formResposta, lerReservas3, lerConfig3, preparar, gemini, validar, temAtualizacao, atualizarReserva, prepararLog, registrarLog, telaResposta]", 5),
    ("nota4", "## 4. Fila de espera (cliente)\nPoisson-binomial decide quantas mesas ceder dentro do risco da config. Com n grupos na frente e c mesas, a espera é Erlang(n+1): média (n+1) x duração / c.",
     "[formFila, lerConfig4, lerReservas4, lerFila, calcularEspera, salvarFila, telaFila]", 6),
]
for var, texto, nos, cor in notas:
    c += f"const {var} = sticky({s(texto)}, {nos}, {{ color: {cor} }});\n"

# ============================================================ faixas 5 a 7: painel (ver faixas_painel.py)
c += faixas_painel.sdk_declaracoes()

c += """
export default workflow('mesa-certa-completo', 'Case iFood | Mesa Certa (completo)', { settings: { timezone: 'America/Sao_Paulo', executionOrder: 'v1', saveManualExecutions: true } })
  .add(formReserva).to(lerConfig1).to(montarReserva).to(salvarReserva).to(telaReserva)
  .add(abrirConfirmacoes).to(lerReservas2).to(lerConfig2).to(selecionar).to(responderPagina).to(separar).to(marcarEnviada)
  .add(formResposta).to(lerReservas3).to(lerConfig3).to(preparar).to(gemini).to(validar)
  .to(temAtualizacao.onTrue(atualizarReserva.to(prepararLog)).onFalse(prepararLog))
  .add(prepararLog).to(registrarLog).to(telaResposta)
  .add(formFila).to(lerConfig4).to(lerReservas4).to(lerFila).to(calcularEspera).to(salvarFila).to(telaFila)
  .add(nota1).add(nota2).add(nota3).add(nota4)
  .group('Reserva', [lerConfig1, montarReserva, salvarReserva, telaReserva], { description: 'Lê a config, monta a reserva, grava na aba reservas e mostra o código ao cliente' })
  .group('Confirmações', [lerReservas2, lerConfig2, selecionar, responderPagina, separar, marcarEnviada], { description: 'Seleciona as reservas de risco, mostra as mensagens e marca o envio na planilha' })
  .group('Resposta com IA', [lerReservas3, lerConfig3, preparar, gemini, validar, temAtualizacao, atualizarReserva, prepararLog, registrarLog, telaResposta], { description: 'Gemini classifica a resposta, a regra fixa decide, a reserva é atualizada e tudo vai para o log_ia' })
  .group('Fila', [lerConfig4, lerReservas4, lerFila, calcularEspera, salvarFila, telaFila], { description: 'Decide quantas mesas ceder, estima a espera de quem chega e grava o grupo na aba fila' })
""" + faixas_painel.sdk_montagem() + ";\n"

saida = PASTA / "sdk" / "0_mesa_certa_completo.ts"
saida.write_text(c, encoding="utf-8")
print(f"{saida.name}: {len(c)} caracteres")
