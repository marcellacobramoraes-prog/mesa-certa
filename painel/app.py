"""
Mesa Certa | painel da recepção (Streamlit)

IA nas pontas, estatística no meio:
  - os números (chance de falta, quantas mesas ceder, espera da fila) vêm do modelo estatístico;
  - o Gemini só transforma esses números num recado curto para a equipe (aba "Resumo com IA").

Rodar no computador:  streamlit run painel/app.py
Sem N8N_URL e PAINEL_TOKEN configurados, abre em modo de demonstração com dados de exemplo.
"""

import os
import sys
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analise import (TURNOS, analisar_turno, chance_falta, fatores_da_reserva, hora_legivel,  # noqa: E402
                     numeros_para_resumo)
from fonte import Fonte, FonteErro  # noqa: E402

st.set_page_config(page_title="Mesa Certa | Painel da recepção", page_icon="🍽️", layout="wide")

STATUS = {"pendente": "Pendente", "confirmada": "Confirmada", "chegou": "Chegou",
          "faltou": "Faltou", "cancelada": "Cancelada"}
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


# ---------------------------------------------------------------- formatação
def pct(p):
    return f"{p * 100:.0f}%"


def minutos(x):
    if x is None or x != x or x == float("inf"):
        return "sem limite"
    return f"{x:.0f} min"


def decimal(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def data_da_noite(texto):
    try:
        d = datetime.strptime(str(texto)[:10], "%Y-%m-%d")
        return f"{DIAS[d.weekday()]}, {d:%d/%m/%Y}"
    except ValueError:
        return str(texto)


# ---------------------------------------------------------------- dados
def segredo(nome):
    try:
        valor = st.secrets.get(nome)
    except Exception:  # sem arquivo de segredos
        valor = None
    return valor or os.environ.get(nome, "")


FONTE = Fonte(segredo("N8N_URL"), segredo("PAINEL_TOKEN"))


@st.cache_data(ttl=30, show_spinner="Lendo a planilha pelo n8n...")
def carregar(url, token):
    return Fonte(url, token).carregar()


def fazer_acao(**corpo):
    """Manda uma ação para o n8n, guarda o aviso para a próxima tela e força dados novos."""
    try:
        r = FONTE.acao(**corpo)
        st.session_state.aviso = ("ok", r.get("mensagem")) if r.get("ok") else ("erro", r.get("erro"))
    except FonteErro as erro:
        st.session_state.aviso = ("erro", str(erro))
    carregar.clear()


def executar(rotulo, **corpo):
    with st.spinner(rotulo):
        fazer_acao(**corpo)
    st.rerun()


def mudar_chuva():
    # Só roda quando a PESSOA mexe no botão. Assim, dois painéis abertos não desfazem a mudança um do outro.
    fazer_acao(acao="chuva", valor=int(st.session_state.chuva))


try:
    dados = carregar(FONTE.url, FONTE.token)
except FonteErro as erro:
    st.error(str(erro))
    if st.button("Tentar de novo"):
        carregar.clear()
        st.rerun()
    st.stop()

cfg = dados["config"]
url_n8n = (FONTE.url or cfg.get("url_n8n") or "").rstrip("/")
online = FONTE.online

# ---------------------------------------------------------------- barra lateral
with st.sidebar:
    st.markdown("## 🍽️ Mesa Certa")
    st.caption("Painel da recepção. Protótipo do case iFood Comer Fora, com restaurante e clientes fictícios.")
    turno = st.segmented_control("Turno", TURNOS, default="20:00", key="turno") or "20:00"

    chuva_agora = int(cfg.get("chuva") or 0) == 1
    st.session_state.chuva = chuva_agora  # o botão sempre mostra o que está na planilha
    st.toggle("Está chovendo", key="chuva", on_change=mudar_chuva, disabled=not online,
              help="Muda a chuva na planilha. A chance de falta de todas as reservas é recalculada.")

    if st.button("Atualizar dados", width="stretch"):
        carregar.clear()
        st.rerun()
    st.caption("Usando dados de exemplo." if dados.get("exemplo") else
               f"Dados lidos em {dados.get('gerado_em', '')}. Atualizam sozinhos a cada 30 s ao interagir.")

    if url_n8n:
        st.divider()
        st.markdown("**O que o cliente vê**")
        st.link_button("Fazer uma reserva", f"{url_n8n}/form/mesa-certa-reserva", width="stretch")
        st.link_button("Entrar na fila", f"{url_n8n}/form/mesa-certa-fila", width="stretch")
        st.link_button("Mensagens de confirmação", f"{url_n8n}/webhook/mesa-certa-confirmacoes?turno={turno}",
                       width="stretch")
        st.caption("Abrir as mensagens de confirmação marca essas reservas como avisadas.")

# ---------------------------------------------------------------- cabeçalho
a = analisar_turno(dados, turno)

st.title("Painel da recepção")
st.caption(f"{cfg.get('restaurante', '')} · noite de {data_da_noite(cfg.get('data_noite', ''))} · "
           f"turno das {turno}" + (" · chovendo" if chuva_agora else ""))

if dados.get("exemplo"):
    st.info("Modo de demonstração: dados de exemplo, sem conexão com o n8n. As ações e o resumo com IA ficam "
            "desligados. Para ligar, configure N8N_URL e PAINEL_TOKEN nos Secrets.", icon="ℹ️")

aviso = st.session_state.pop("aviso", None)
if aviso:
    (st.success if aviso[0] == "ok" else st.error)(aviso[1])

# ---------------------------------------------------------------- recomendação
k = a["mesas_cedidas"]
if a["alerta"]:
    st.error(f"**Fila instável.** {a['alerta']} Com {a['mesas_para_fila']} mesas, a fila não para de crescer.",
             icon="🚨")
elif k > 0:
    st.success(f"**Pode ceder {k} mesa{'s' if k > 1 else ''} reservada{'s' if k > 1 else ''} para a fila.** "
               f"A chance de alguém com reserva chegar e ficar sem mesa é de {pct(a['risco'])} "
               f"(limite aceito: {pct(a['risco_max'])}). A espera média da fila cai de "
               f"{minutos(a['espera_sem_ceder'])} para {minutos(a['espera_recomendada'])}.", icon="✅")
else:
    if a["espera_sem_ceder"] <= 2:
        motivo = (f"A fila já anda bem sem isso: espera média de {minutos(a['espera_sem_ceder'])} com "
                  f"{a['mesas_para_fila']} mesas livres.")
    elif a["risco_mais_um"] is not None:
        motivo = (f"Ceder 1 mesa teria {pct(a['risco_mais_um'])} de chance de deixar alguém com reserva sem mesa, "
                  f"acima do limite de {pct(a['risco_max'])}.")
    else:
        motivo = "Não há reservas no turno."
    st.info(f"**Não ceda mesas reservadas agora.** {motivo}", icon="🪑")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Reservas no turno", a["reservas_ativas"],
          help="Sem contar canceladas e faltas. Quem já chegou conta com chance de falta zero.")
c2.metric("Faltas esperadas", decimal(a["faltas_esperadas"]),
          help="Soma das chances de falta das reservas do turno.")
c3.metric("Mesas para a fila", a["mesas_para_fila"], delta=f"+{k} cedida{'s' if k > 1 else ''}" if k else None,
          help="Mesas livres mais as mesas reservadas que o modelo recomenda ceder.")
c4.metric("Grupos na fila agora", len(a["fila"]))

aba_reservas, aba_fila, aba_porque, aba_ia = st.tabs(
    ["Reservas", "Fila", "Por que essa recomendação", "Resumo com IA"])

# ---------------------------------------------------------------- reservas
with aba_reservas:
    todas = [r for r in dados["reservas"] if str(r.get("turno")) == turno]
    if a["sem_confirmacao"]:
        nomes = ", ".join(f"{r['nome']} ({pct(chance_falta(r))})" for r in a["sem_confirmacao"])
        st.warning(f"Reservas com risco a partir de {pct(a['limite_confirmacao'])} ainda sem mensagem de "
                   f"confirmação: {nomes}.", icon="📲")

    ordem = {"pendente": 0, "confirmada": 1, "chegou": 2, "faltou": 3, "cancelada": 4}
    todas.sort(key=lambda r: (ordem.get(r.get("status"), 9), -chance_falta(r)))
    tabela = pd.DataFrame([{
        "Nome": r.get("nome", ""),
        "Pessoas": int(r.get("tamanho_grupo") or 0),
        "Status": STATUS.get(r.get("status"), r.get("status")),
        "Chance de falta": None if r.get("status") in ("faltou", "cancelada") else round(chance_falta(r) * 100),
        "Confirmação enviada": hora_legivel(r.get("confirmacao_enviada_em")) or "",
        "O que o cliente respondeu (IA)": r.get("ia_interpretacao") or "",
        "Código": r.get("id_reserva", ""),
    } for r in todas])
    if tabela.empty:
        st.write("Nenhuma reserva neste turno.")
    else:
        st.dataframe(tabela, hide_index=True, width="stretch", column_config={
            "Chance de falta": st.column_config.ProgressColumn(format="%d%%", min_value=0, max_value=100),
            "O que o cliente respondeu (IA)": st.column_config.TextColumn(width="large"),
        })

    st.markdown("##### Marcar chegada ou falta")
    marcaveis = {r["id_reserva"]: r for r in todas if r.get("status") != "cancelada"}
    if marcaveis:
        codigo = st.selectbox(
            "Reserva", list(marcaveis), key="reserva_escolhida",
            format_func=lambda c: f"{marcaveis[c]['nome']} · {int(marcaveis[c].get('tamanho_grupo') or 0)} pessoas · "
                                  f"{STATUS.get(marcaveis[c].get('status'), marcaveis[c].get('status'))}")
        escolhida = marcaveis[codigo]
        b1, b2, b3 = st.columns(3)
        if b1.button("Chegou", width="stretch", disabled=not online or escolhida["status"] == "chegou"):
            executar("Marcando a chegada...", acao="chegou", id_reserva=escolhida["id_reserva"])
        if b2.button("Faltou (liberar mesa)", width="stretch", disabled=not online or escolhida["status"] == "faltou"):
            executar("Liberando a mesa...", acao="faltou", id_reserva=escolhida["id_reserva"])
        if b3.button("Desfazer", width="stretch",
                     disabled=not online or escolhida["status"] not in ("chegou", "faltou")):
            executar("Desfazendo...", acao="desfazer", id_reserva=escolhida["id_reserva"])

    with st.expander("Por que a chance de falta de uma reserva é essa?"):
        if marcaveis:
            r = marcaveis[st.selectbox("Reserva", list(marcaveis), key="reserva_explicada",
                                       format_func=lambda c: f"{marcaveis[c]['nome']} ({pct(chance_falta(marcaveis[c]))})")]
            f = fatores_da_reserva(r, dados["modelo"]["coeficientes"], cfg)
            st.write(f"Uma reserva qualquer, sem nenhum dos fatores abaixo, teria **{pct(f['chance_base'])}** de "
                     f"chance de falta. Cada fator multiplica as chances (a razão p / (1 - p)) pelo número da "
                     f"tabela. Juntando tudo, a reserva de {r['nome']} fica com **{pct(f['chance_final'])}**.")
            st.dataframe(pd.DataFrame([{
                "Fator": x["fator"], "Valor": x["valor"],
                "Multiplica as chances por": decimal(x["multiplica_chances"], 2),
                "Efeito": "aumenta" if x["multiplica_chances"] > 1 else "diminui",
            } for x in f["fatores"]]), hide_index=True, width="stretch")
            st.caption("Coeficientes da regressão logística ajustada em 8.000 reservas sintéticas (aba modelo).")

# ---------------------------------------------------------------- fila
with aba_fila:
    fila = a["fila"]
    if not fila:
        st.write(f"Ninguém esperando no turno das {turno}.")
    else:
        st.dataframe(pd.DataFrame([{
            "Posição": i + 1, "Nome": g.get("nome", ""), "Pessoas": int(g.get("tamanho_grupo") or 0),
            "Entrou": hora_legivel(g.get("entrou_em")), "Espera prometida": f"até {int(g.get('espera_ate_min') or 0)} min",
            "Origem": g.get("origem", ""),
        } for i, g in enumerate(fila)]), hide_index=True, width="stretch")
        f1, f2 = st.columns(2)
        if f1.button(f"Sentar o próximo: {fila[0].get('nome', '')}", type="primary", width="stretch",
                     disabled=not online):
            executar("Sentando o grupo...", acao="sentou", id_grupo=fila[0]["id_grupo"])
        grupos = {g["id_grupo"]: g for g in fila}
        desistiu = f2.selectbox("Grupo que desistiu", list(grupos), key="grupo_desistiu",
                                format_func=lambda c: f"{grupos[c].get('nome', '')} ({int(grupos[c].get('tamanho_grupo') or 0)} pessoas)")
        if f2.button("Marcar desistência", width="stretch", disabled=not online):
            executar("Tirando da fila...", acao="desistiu", id_grupo=desistiu)
    st.caption(f"Com {a['mesas_para_fila']} mesas atendendo a fila e {decimal(a['chegadas_por_hora'], 0)} grupos sem "
               f"reserva por hora, a espera média prevista é de {minutos(a['espera_recomendada'])}. Quem entra pelo "
               "formulário recebe a faixa de espera calculada com essas mesmas mesas.")

# ---------------------------------------------------------------- por que
with aba_porque:
    st.markdown(
        "Cada reserva tem a sua própria chance de falta. Somando essas incertezas (distribuição "
        "**Poisson-binomial**), sabemos a chance de faltarem 0, 1, 2 ou mais reservas no turno. "
        f"Ceder **k** mesas só dá errado se faltarem **menos de k** reservas. O restaurante aceita até "
        f"**{pct(a['risco_max'])}** de risco, e o modelo escolhe o menor k que deixa a fila (modelo **M/M/c**, "
        "fórmula de Erlang C) a até 1 minuto da melhor espera possível dentro desse risco.")

    dist = a["distribuicao"]
    limite_grafico = max(6, min(len(dist), int(a["faltas_esperadas"] * 2) + 4))
    grafico = pd.DataFrame({
        "Faltas no turno": list(range(limite_grafico)),
        "Probabilidade": dist[:limite_grafico],
        "Situação": ["alguém com reserva fica sem mesa" if j < k else "dá certo"
                     for j in range(limite_grafico)],
    })
    cores = alt.Scale(domain=["dá certo", "alguém com reserva fica sem mesa"], range=["#9AA5B1", "#B3141F"])
    st.markdown(f"**Quantas das {a['reservas_ativas']} reservas devem faltar**")
    st.altair_chart(alt.Chart(grafico).mark_bar().encode(
        x=alt.X("Faltas no turno:O", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Probabilidade:Q", axis=alt.Axis(format="%", tickCount=4)),
        color=alt.Color("Situação:N", scale=cores,
                        legend=alt.Legend(orient="top", title=None, labelLimit=0, direction="horizontal")),
        tooltip=[alt.Tooltip("Faltas no turno:O"), alt.Tooltip("Probabilidade:Q", format=".1%")],
    ).properties(height=280), width="stretch")
    if k:
        st.caption(f"Em vermelho, os casos em que ceder {k} mesa(s) daria errado: somam {pct(a['risco'])}.")

    opcoes = a["tabela"].head(6)
    st.dataframe(pd.DataFrame([{
        "Mesas cedidas": int(o["mesas_cedidas"]),
        "Mesas para a fila": int(o["mesas_para_fila"]),
        "Risco para quem reservou": pct(o["risco"]),
        "Espera média": minutos(o["espera_media_min"]),
        "Dentro do limite": "sim" if o["risco"] <= a["risco_max"] else "não",
        "Escolha": "✔" if int(o["mesas_cedidas"]) == k else "",
    } for _, o in opcoes.iterrows()]), hide_index=True, width="stretch")

    metricas = {m["metrica"]: m["valor"] for m in dados["modelo"].get("metricas", [])}
    if metricas:
        st.caption(
            f"Qualidade do modelo na base de teste: AUC {decimal(metricas.get('auc', 0), 2)} (0,5 seria acaso), "
            f"Brier {decimal(metricas.get('brier', 0), 3)} contra {decimal(metricas.get('brier_ingenuo', 0), 3)} "
            f"de um chute pela média, {decimal(metricas.get('faltas_previstas', 0), 0)} faltas previstas para "
            f"{decimal(metricas.get('faltas_observadas', 0), 0)} observadas.")

# ---------------------------------------------------------------- resumo com IA
with aba_ia:
    st.write("O Gemini transforma os números do turno num recado curto para a equipe. Ele não decide nada: a "
             "recomendação vem do modelo estatístico, e o n8n só deixa passar números e nomes curtos.")
    numeros = numeros_para_resumo(a)
    chave = f"resumo_{turno}"
    if st.button("Gerar resumo do turno", type="primary", disabled=not online):
        try:
            with st.spinner("Perguntando ao Gemini..."):
                st.session_state[chave] = FONTE.resumo(numeros)
        except FonteErro as erro:
            st.session_state[chave] = {"ok": False, "erro": str(erro)}
    resposta = st.session_state.get(chave)
    if resposta:
        if resposta.get("ok"):
            st.info(resposta["texto"], icon="💬")
            st.caption(f"Gerado por {resposta.get('modelo_ia', 'Gemini')} e registrado na aba log_ia da planilha.")
        else:
            st.error(resposta.get("erro", "Não consegui gerar o resumo agora."))
    with st.expander("Ver exatamente o que é enviado para a IA"):
        st.json(numeros)

st.divider()
st.caption("Mesa Certa · IA nas pontas, estatística no meio · dados fictícios, sem informações reais do iFood "
           "nem dados pessoais.")
