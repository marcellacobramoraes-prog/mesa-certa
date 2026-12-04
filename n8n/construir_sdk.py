"""
Mesa Certa | gera o código dos 4 fluxos no formato do n8n Workflow SDK
(usado para criar os fluxos direto na conta do n8n pela conexão com o Claude).

Mesma lógica do construir_fluxos.py: o JavaScript dos nós vem de n8n/js
e o prompt de n8n/prompts. Saída: n8n/sdk/*.ts
"""

import json
from pathlib import Path

PASTA = Path(__file__).parent
ID_PLANILHA = "1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4"
CRED_SHEETS = "{ googleSheetsOAuth2Api: { id: 'tEEr99WAkzaP6UMg', name: 'Google Sheets account' } }"
CRED_GEMINI = "{ httpHeaderAuth: { id: 'aDeLiuK1JAVt61Kd', name: 'Header Auth account' } }"
VERSAO_PROMPT = "v2"
PROMPT = (PASTA / "prompts" / f"interpretar_resposta_{VERSAO_PROMPT}.txt").read_text(encoding="utf-8").strip()
UTIL = (PASTA / "js" / "util.js").read_text(encoding="utf-8")
ESTATISTICA = (PASTA / "js" / "estatistica.js").read_text(encoding="utf-8")

CABECALHO = ("import { workflow, node, trigger, sticky, ifElse, expr } from '@n8n/workflow-sdk';\n\n")


def js(arquivo, com_cerebro=True, extra="", com_estatistica=False):
    partes = ([UTIL] if com_cerebro else []) + ([ESTATISTICA] if com_estatistica else [])
    if extra:
        partes.append(extra)
    partes.append((PASTA / "js" / arquivo).read_text(encoding="utf-8"))
    return json.dumps("\n".join(partes), ensure_ascii=True)


def s(texto):
    """String literal segura para o código do SDK."""
    return json.dumps(texto, ensure_ascii=True)


def planilha(aba):
    return (f"documentId: {{ __rl: true, mode: 'id', value: '{ID_PLANILHA}', cachedResultName: 'Mesa Certa Base' }}, "
            f"sheetName: {{ __rl: true, mode: 'name', value: '{aba}' }}")


def ler(var, nome, aba, pos, uma_vez, amostra, sempre_saida=False):
    extra = (", executeOnce: true" if uma_vez else "") + (", alwaysOutputData: true" if sempre_saida else "")
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {{
    name: {s(nome)}, position: {pos}{extra},
    parameters: {{ resource: 'sheet', operation: 'read', authentication: 'oAuth2', {planilha(aba)}, filtersUI: {{}}, options: {{}} }},
    credentials: {CRED_SHEETS}
  }},
  output: {amostra}
}});
"""


def gravar(var, nome, aba, pos, operacao, amostra, chave=None):
    casar = f", matchingColumns: ['{chave}']" if chave else ""
    # useAppend só no append: sem ele o n8n grava texto vazio nas colunas que o item não tem,
    # inclusive p_no_show, e isso quebra a ARRAYFORMULA da aba reservas com #REF!.
    anexar = ", useAppend: true" if operacao == "append" else ""
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.googleSheets', version: 4.7,
  config: {{
    name: {s(nome)}, position: {pos},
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


def codigo(var, nome, pos, jscode, amostra):
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.code', version: 2,
  config: {{ name: {s(nome)}, position: {pos}, parameters: {{ mode: 'runOnceForAllItems', language: 'javaScript', jsCode: {jscode} }} }},
  output: {amostra}
}});
"""


def formulario(var, nome, pos, caminho, titulo, descricao, campos, botao, amostra):
    return f"""const {var} = trigger({{
  type: 'n8n-nodes-base.formTrigger', version: 2.7,
  config: {{
    name: {s(nome)}, position: {pos},
    parameters: {{
      formTitle: {s(titulo)},
      formDescription: {s(descricao)},
      formFields: {{ values: {campos} }},
      responseMode: 'lastNode',
      options: {{ path: '{caminho}', buttonLabel: {s(botao)}, appendAttribution: false }}
    }}
  }},
  output: {amostra}
}});
"""


def tela(var, nome, pos, titulo, mensagem_expr):
    return f"""const {var} = node({{
  type: 'n8n-nodes-base.form', version: 2.6,
  config: {{
    name: {s(nome)}, position: {pos},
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


def campos(lista):
    return json.dumps(lista, ensure_ascii=True)


P = lambda i, y=300: f"[{240 + i * 260}, {y}]"
TURNOS = ["19:00", "20:00", "21:00"]
CONFIG_AMOSTRA = "[{ parametro: 'mesas_total', valor: 20, descricao: '' }, { parametro: 'url_n8n', valor: '', descricao: '' }]"
RESERVAS_AMOSTRA = ("[{ id_reserva: 'N009', nome: 'Lia', turno: '20:00', tamanho_grupo: 6, antecedencia_dias: 21, "
                    "primeira_reserva: 0, faltas_anteriores: 2, confirmada: 0, status: 'pendente', "
                    "confirmacao_enviada_em: '', p_no_show: 0.62 }]")
CONFIG_SETTINGS = "{ settings: { timezone: 'America/Sao_Paulo', executionOrder: 'v1', saveManualExecutions: true } }"

# ----------------------------------------------------------------------------- fluxo 1
f1 = CABECALHO
f1 += formulario("formReserva", "Formulário de reserva", P(0), "mesa-certa-reserva", "Reserve sua mesa",
                 "Cantina Exemplo (restaurante fictício, criado para demonstração). Reservas para a noite de sexta.",
                 campos([campo("Seu nome", "nome", placeholder="Ex.: Ana"),
                         campo("Horário", "turno", "dropdown", opcoes=TURNOS),
                         campo("Quantas pessoas?", "pessoas", "number", placeholder="2"),
                         campo("Histórico do cliente (simulação para a demo; em produção viria do iFood)", "historico",
                               "dropdown", opcoes=["Primeira reserva aqui", "Já reservou e sempre veio",
                                                   "Já faltou 1 vez", "Já faltou 2 vezes"])]),
                 "Reservar", "[{ nome: 'Ana', turno: '20:00', pessoas: 4, historico: 'Já faltou 1 vez' }]")
f1 += ler("lerConfig", "Ler config", "config", P(1), False, CONFIG_AMOSTRA)
f1 += codigo("montarReserva", "Montar reserva", P(2), js("wf1_montar_reserva.js"),
             "[{ id_reserva: 'R123456', nome: 'Ana', turno: '20:00', tamanho_grupo: 4, antecedencia_dias: 2, "
             "primeira_reserva: 0, faltas_anteriores: 1, confirmada: 0, status: 'pendente', "
             "criada_em: '2026-12-09 19:00', atualizada_em: '2026-12-09 19:00' }]")
f1 += gravar("salvarReserva", "Salvar reserva", "reservas", P(3), "append", "[{ id_reserva: 'R123456' }]")
f1 += tela("telaConfirmacao", "Tela de confirmação", P(4), "Reserva registrada!",
           "{{ $('Montar reserva').first().json.nome }}, sua mesa para "
           "{{ $('Montar reserva').first().json.tamanho_grupo }} pessoas às "
           "{{ $('Montar reserva').first().json.turno }} está reservada.<br><br>"
           "Código da reserva: <b>{{ $('Montar reserva').first().json.id_reserva }}</b><br><br>"
           "Perto do horário, podemos pedir uma confirmação rápida.")
f1 += f"""const nota1 = sticky({s('## Nova reserva\nO cliente reserva pelo formulário. O código monta a linha (antecedência, histórico) e a planilha calcula sozinha a chance de falta na coluna p_no_show.')}, [lerConfig, montarReserva, salvarReserva], {{ color: 4 }});

export default workflow('mesa-certa-1', 'Mesa Certa 1 | Nova reserva', {CONFIG_SETTINGS})
  .add(formReserva).to(lerConfig).to(montarReserva).to(salvarReserva).to(telaConfirmacao)
  .add(nota1);
"""

# ----------------------------------------------------------------------------- fluxo 2
f2 = CABECALHO
f2 += f"""const abrirConfirmacoes = trigger({{
  type: 'n8n-nodes-base.webhook', version: 2.2,
  config: {{ name: 'Abrir confirmações', position: {P(0)}, parameters: {{ httpMethod: 'GET', path: 'mesa-certa-confirmacoes', responseMode: 'responseNode', options: {{}} }} }},
  output: [{{ headers: {{ host: 'exemplo.app.n8n.cloud' }}, query: {{ turno: '20:00' }}, params: {{}}, body: {{}} }}]
}});
"""
f2 += ler("lerReservas2", "Ler reservas", "reservas", P(1), False, RESERVAS_AMOSTRA)
f2 += ler("lerConfig2", "Ler config", "config", P(2), True, CONFIG_AMOSTRA)
f2 += codigo("selecionar", "Selecionar e montar página", P(3), js("wf2_selecionar.js"),
             "[{ html: '<html></html>', atualizacoes: [{ id_reserva: 'N009', confirmacao_enviada_em: '2026-12-09 18:00', atualizada_em: '2026-12-09 18:00' }] }]")
f2 += f"""const responderPagina = node({{
  type: 'n8n-nodes-base.respondToWebhook', version: 1.5,
  config: {{
    name: 'Responder com a página', position: {P(4)},
    parameters: {{ respondWith: 'text', responseBody: expr('{{{{ $json.html }}}}'), options: {{ responseHeaders: {{ entries: [{{ name: 'Content-Type', value: 'text/html; charset=utf-8' }}] }}, enableStreaming: false }} }}
  }},
  output: [{{ html: '<html></html>' }}]
}});
"""
f2 += codigo("separar", "Separar atualizações", P(5), js("wf2_separar.js", com_cerebro=False),
             "[{ id_reserva: 'N009', confirmacao_enviada_em: '2026-12-09 18:00', atualizada_em: '2026-12-09 18:00' }]")
f2 += gravar("marcarEnviada", "Marcar como enviada", "reservas", P(6), "update",
             "[{ id_reserva: 'N009' }]", chave="id_reserva")
f2 += f"""const nota2 = sticky({s('## Confirmações\nAbre uma página com as reservas de risco (p_no_show acima do limite da config) e uma mensagem pronta para cada uma, simulando o WhatsApp. Mensagem fixa: aqui não precisa de IA. Use ?todos=1 para reenviar e ?turno=20:00 para filtrar.')}, [lerReservas2, lerConfig2, selecionar], {{ color: 4 }});

export default workflow('mesa-certa-2', 'Mesa Certa 2 | Enviar confirmações', {CONFIG_SETTINGS})
  .add(abrirConfirmacoes).to(lerReservas2).to(lerConfig2).to(selecionar).to(responderPagina).to(separar).to(marcarEnviada)
  .add(nota2);
"""

# ----------------------------------------------------------------------------- fluxo 3
constantes = f"const PROMPT_SISTEMA = {json.dumps(PROMPT, ensure_ascii=False)};\nconst VERSAO_PROMPT = '{VERSAO_PROMPT}';\n"
f3 = CABECALHO
f3 += formulario("formResposta", "Formulário de resposta", P(0), "mesa-certa-resposta", "Confirme sua reserva",
                 "Cantina Exemplo. Responda com suas palavras: confirmar, avisar atraso, mudar o número de pessoas ou cancelar.",
                 campos([campo("Código da reserva", "codigo", placeholder="Ex.: N009"),
                         campo("Sua resposta", "mensagem", "textarea",
                               placeholder="Ex.: vou atrasar uns 20 minutos e seremos 3")]),
                 "Enviar", "[{ codigo: 'N009', mensagem: 'vou atrasar uns 30 minutos' }]")
f3 += ler("lerReservas3", "Ler reservas", "reservas", P(1), False, RESERVAS_AMOSTRA)
f3 += ler("lerConfig3", "Ler config", "config", P(2), True, CONFIG_AMOSTRA)
f3 += codigo("preparar", "Preparar pergunta para a IA", P(3), js("wf3_preparar.js", extra=constantes),
             "[{ codigo: 'N009', mensagem: 'vou atrasar uns 30 minutos', modelo_ia: 'gemini-3.1-flash-lite', versao_prompt: 'v1', "
             "reserva: { id_reserva: 'N009', nome: 'Lia', turno: '20:00', tamanho_grupo: 6, status: 'pendente' }, "
             "corpo: { contents: [] } }]")
f3 += f"""const gemini = node({{
  type: 'n8n-nodes-base.httpRequest', version: 4.5,
  config: {{
    name: 'Perguntar ao Gemini', position: {P(4)}, onError: 'continueRegularOutput', retryOnFail: true, maxTries: 3, waitBetweenTries: 2000,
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
f3 += codigo("validar", "Validar e decidir", P(5), js("wf3_validar.js"),
             "[{ atualizar: true, id_reserva: 'N009', status: 'confirmada', confirmada: 1, atraso_min: 30, "
             "resposta_cliente: 'vou atrasar uns 30 minutos', ia_interpretacao: '{}', ia_certeza: 'alta', atualizada_em: '2026-12-09 18:00', "
             "detalhes: { decisao: 'confirmada', mensagem_cliente: 'Obrigado, Lia!', ia: {}, log: { quando: '2026-12-09 18:00', fluxo: 'resposta_cliente', "
             "id_referencia: 'N009', entrada: 'vou atrasar', saida_json: '{}', modelo_ia: 'gemini-3.1-flash-lite', versao_prompt: 'v1' } } }]")
f3 += f"""const temAtualizacao = ifElse({{
  version: 2.2,
  config: {{
    name: 'Tem algo a atualizar?', position: {P(6)},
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
f3 += gravar("atualizarReserva", "Atualizar reserva", "reservas", P(7, 180), "update",
             "[{ id_reserva: 'N009' }]", chave="id_reserva")
f3 += codigo("prepararLog", "Preparar log", P(8), js("wf3_preparar_log.js", com_cerebro=False),
             "[{ quando: '2026-12-09 18:00', fluxo: 'resposta_cliente', id_referencia: 'N009', entrada: 'vou atrasar', "
             "saida_json: '{}', modelo_ia: 'gemini-3.1-flash-lite', versao_prompt: 'v1' }]")
f3 += gravar("registrarLog", "Registrar no log da IA", "log_ia", P(9), "append", "[{ quando: '2026-12-09 18:00' }]")
f3 += tela("telaResposta", "Tela de resposta", P(10), "Recebemos sua resposta",
           "{{ $('Validar e decidir').first().json.detalhes.mensagem_cliente }}")
f3 += f"""const nota3 = sticky({s('## IA nas pontas, estatística no meio\nO Gemini só classifica a resposta (vai? atraso? quantas pessoas? certeza?). Quem decide é a regra fixa em Validar e decidir: confirma se a certeza não é baixa, cancela só com certeza alta e, na dúvida, não muda nada. Tudo vai para a aba log_ia.')}, [preparar, gemini, validar], {{ color: 5 }});

export default workflow('mesa-certa-3', 'Mesa Certa 3 | Resposta do cliente (IA)', {CONFIG_SETTINGS})
  .add(formResposta).to(lerReservas3).to(lerConfig3).to(preparar).to(gemini).to(validar)
  .to(temAtualizacao.onTrue(atualizarReserva.to(prepararLog)).onFalse(prepararLog))
  .add(prepararLog).to(registrarLog).to(telaResposta)
  .add(nota3)
  .group('Leitura da planilha', [lerReservas3, lerConfig3], {{ description: 'Lê as reservas e a configuração do restaurante' }})
  .group('Interpretação pela IA', [preparar, gemini, validar], {{ description: 'Monta o pedido, pergunta ao Gemini e valida a resposta com regras fixas antes de mexer na reserva' }})
  .group('Gravação', [temAtualizacao, atualizarReserva, prepararLog, registrarLog], {{ description: 'Atualiza a reserva quando há mudança e registra a entrada e a resposta da IA na aba log_ia' }});
"""

# ----------------------------------------------------------------------------- fluxo 4
f4 = CABECALHO
f4 += formulario("formFila", "Formulário da fila", P(0), "mesa-certa-fila", "Fila de espera",
                 "Cantina Exemplo. Entre na fila pelo celular e veja quanto tempo deve esperar.",
                 campos([campo("Seu nome", "nome", placeholder="Ex.: Bruno"),
                         campo("Quantas pessoas?", "pessoas", "number", placeholder="2"),
                         campo("Horário", "turno", "dropdown", opcoes=TURNOS, padrao="20:00")]),
                 "Entrar na fila", "[{ nome: 'Bruno', pessoas: 3, turno: '20:00' }]")
f4 += ler("lerConfig4", "Ler config", "config", P(1), False, CONFIG_AMOSTRA)
f4 += ler("lerReservas4", "Ler reservas", "reservas", P(2), True, RESERVAS_AMOSTRA)
f4 += ler("lerFila", "Ler fila", "fila", P(3), True, "[{ id_grupo: 'F001', turno: '20:00', status: 'esperando' }]", sempre_saida=True)
f4 += codigo("calcularEspera", "Calcular espera", P(4), js("wf4_calcular.js", com_estatistica=True),
             "[{ id_grupo: 'F123456', nome: 'Bruno', tamanho_grupo: 3, turno: '20:00', entrou_em: '2026-12-09 20:05', "
             "espera_estimada_min: 25, espera_ate_min: 36, status: 'esperando', origem: 'app', "
             "detalhes: { mensagem_cliente: 'Você é o 3º grupo', mesas_cedidas: 1, mesas_para_fila: 9, grupos_na_frente: 2 } }]")
f4 += gravar("salvarFila", "Salvar na fila", "fila", P(5), "append", "[{ id_grupo: 'F123456' }]")
f4 += tela("telaFila", "Tela da fila", P(6), "Você está na fila",
           "{{ $('Calcular espera').first().json.detalhes.mensagem_cliente }}")
f4 += f"""const nota4 = sticky({s('## Fila com estatística\n1) Com a chance de falta de cada reserva (Poisson-binomial), decide quantas mesas ceder à fila sem passar do risco da config.\n2) Com n grupos na frente e c mesas, a espera é Erlang(n+1): média (n+1) x duração / c. A tela mostra a faixa entre os percentis 20 e 80.')}, [lerConfig4, lerReservas4, lerFila, calcularEspera], {{ color: 6 }});

export default workflow('mesa-certa-4', 'Mesa Certa 4 | Entrar na fila', {CONFIG_SETTINGS})
  .add(formFila).to(lerConfig4).to(lerReservas4).to(lerFila).to(calcularEspera).to(salvarFila).to(telaFila)
  .add(nota4)
  .group('Leitura da planilha', [lerConfig4, lerReservas4, lerFila], {{ description: 'Lê a configuração, as reservas do turno (com a chance de falta) e quem já está na fila' }});
"""

saida = PASTA / "sdk"
saida.mkdir(exist_ok=True)
for nome, codigo_ts in [("1_nova_reserva.ts", f1), ("2_enviar_confirmacoes.ts", f2),
                        ("3_resposta_do_cliente.ts", f3), ("4_entrar_na_fila.ts", f4)]:
    (saida / nome).write_text(codigo_ts, encoding="utf-8")
    print(f"{nome}: {len(codigo_ts)} caracteres")
