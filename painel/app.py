"""
Mesa Certa | painel da recepção (Streamlit)

Os números (chance de falta, quantas mesas ceder, espera da fila) vêm do modelo estatístico.
O Gemini só transforma esses números num recado curto para a equipe (aba "Resumo com IA").

Rodar no computador:  streamlit run painel/app.py
Sem N8N_URL e PAINEL_TOKEN configurados, abre em modo de demonstração com dados de exemplo.
"""

import os
import sys
from datetime import datetime
from html import escape
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analise import (TURNOS, analisar_turno, chance_falta, fatores_da_reserva, hora_legivel,  # noqa: E402
                     numeros_para_resumo)
from fonte import Fonte, FonteErro  # noqa: E402

st.set_page_config(page_title="Mesa Certa | Painel da recepção", page_icon=":material/table_restaurant:",
                   layout="wide")

# ---------------------------------------------------------------- identidade visual
VERMELHO = "#EA1D2C"
TEXTO = "#3E3E3E"
TEXTO_2 = "#717171"
CINZA_ESCURO = "#3F3F46"
CINZA_CLARO = "#C8C8CC"
CINZA_GRADE = "#EEEEEE"
FONTE_GRAFICO = "Plus Jakarta Sans, sans-serif"

st.markdown(f"""
<style>
  .block-container {{ padding-top: 1.6rem; max-width: 1280px; }}
  h1, h2, h3, h4 {{ letter-spacing: -0.01em; }}
  [data-testid="stSidebar"] {{ border-right: 1px solid #EDEDED; }}
  .mc-marca {{ display: flex; align-items: center; gap: 10px; margin: 4px 0 18px; }}
  .mc-marca .selo {{ width: 36px; height: 36px; border-radius: 10px; background: {VERMELHO}; color: #fff;
                     display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 15px; }}
  .mc-marca .nome {{ font-weight: 800; font-size: 17px; color: #2B2B2B; line-height: 1.1; }}
  .mc-marca .sub {{ font-size: 12px; color: {TEXTO_2}; }}
  .mc-rotulo-lateral {{ font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
                        color: {TEXTO_2}; margin: 16px 0 6px; }}
  .mc-cabecalho {{ display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 12px;
                   padding-bottom: 14px; border-bottom: 1px solid #EDEDED; margin-bottom: 14px; }}
  .mc-sobretitulo {{ font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: {VERMELHO}; }}
  .mc-titulo {{ font-size: 30px; font-weight: 800; color: #2B2B2B; line-height: 1.15; margin: 2px 0 4px; }}
  .mc-meta {{ font-size: 14px; color: {TEXTO_2}; }}
  .mc-chip {{ display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 600;
              border: 1px solid #E3E3E3; background: #fff; color: {TEXTO}; margin-left: 6px; }}
  .mc-chip.ativo {{ background: #FFF1F2; border-color: #F6C6CA; color: #B3141F; }}
  .mc-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 6px 0 16px; }}
  .mc-kpi {{ background: #fff; border: 1px solid #E8E8E8; border-radius: 12px; padding: 14px 16px; }}
  .mc-kpi .rotulo {{ font-size: 13px; color: {TEXTO_2}; font-weight: 600; }}
  .mc-kpi .valor {{ font-size: 30px; font-weight: 800; color: #2B2B2B; line-height: 1.15; margin-top: 6px; }}
  .mc-kpi .nota {{ font-size: 12px; color: {TEXTO_2}; margin-top: 4px; }}
  .mc-kpi.destaque .valor {{ color: {VERMELHO}; }}
  .mc-card {{ background: #fff; border: 1px solid #E8E8E8; border-radius: 12px; padding: 18px 20px; margin: 6px 0 16px; }}
  .mc-rec {{ border-left: 4px solid {VERMELHO}; }}
  .mc-rec.neutra {{ border-left-color: {CINZA_ESCURO}; }}
  .mc-rec .chamada {{ font-size: 22px; font-weight: 800; color: #2B2B2B; margin: 6px 0 4px; }}
  .mc-rec .motivo {{ font-size: 14px; color: {TEXTO}; }}
  .mc-rec .numeros {{ display: flex; flex-wrap: wrap; gap: 28px; margin-top: 14px; }}
  .mc-rec .numeros .rot {{ display: block; font-size: 12px; color: {TEXTO_2}; font-weight: 600; }}
  .mc-rec .numeros b {{ font-size: 18px; color: #2B2B2B; }}
  .mc-rec .numeros .comp {{ font-size: 12px; color: {TEXTO_2}; }}
  .mc-aviso {{ background: #FFF8F0; border: 1px solid #F7DDBF; border-radius: 12px; padding: 12px 16px;
               font-size: 14px; color: {TEXTO}; margin-bottom: 12px; }}
  .mc-aviso b {{ color: #2B2B2B; }}
  .mc-ia {{ font-size: 16px; line-height: 1.55; color: #2B2B2B; }}
  .mc-nota {{ font-size: 12px; color: {TEXTO_2}; }}
  .mc-cartao-titulo {{ font-size: 16px; font-weight: 700; color: #2B2B2B; }}
</style>
""", unsafe_allow_html=True)

STATUS = {"pendente": "Pendente", "confirmada": "Confirmada", "chegou": "Chegou",
          "faltou": "Não veio", "cancelada": "Cancelada"}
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
        return f"{DIAS[d.weekday()].capitalize()}, {d:%d/%m/%Y}"
    except ValueError:
        return str(texto)


def kpis(itens):
    """itens: (rótulo, valor, nota, destaque)"""
    blocos = "".join(
        f'<div class="mc-kpi{" destaque" if destaque else ""}"><div class="rotulo">{escape(rotulo)}</div>'
        f'<div class="valor">{escape(str(valor))}</div><div class="nota">{escape(nota)}</div></div>'
        for rotulo, valor, nota, destaque in itens)
    st.markdown(f'<div class="mc-kpis">{blocos}</div>', unsafe_allow_html=True)


def cartao_titulo(titulo, sub=""):
    st.markdown(f'<div class="mc-cartao-titulo">{escape(titulo)}</div>'
                + (f'<div class="mc-nota">{escape(sub)}</div>' if sub else ""), unsafe_allow_html=True)


def estilo(grafico):
    return (grafico.configure(font=FONTE_GRAFICO)
            .configure_view(stroke=None)
            .configure_axis(labelColor=TEXTO_2, titleColor=TEXTO_2, gridColor=CINZA_GRADE, domain=False,
                            ticks=False, labelFontSize=12, titleFontSize=12, titleFontWeight=600, labelPadding=8)
            .configure_legend(orient="top", title=None, labelColor=TEXTO, labelFontSize=12, symbolType="square",
                              symbolSize=120, labelLimit=0, columnPadding=18))


# ---------------------------------------------------------------- dados
def segredo(nome):
    try:
        valor = st.secrets.get(nome)
    except Exception:  # sem arquivo de segredos
        valor = None
    return valor or os.environ.get(nome, "")


FONTE = Fonte(segredo("N8N_URL"), segredo("PAINEL_TOKEN"))


@st.cache_data(ttl=30, show_spinner="Carregando dados do restaurante...")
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
    st.markdown('<div class="mc-marca"><div class="selo">MC</div><div><div class="nome">Mesa Certa</div>'
                '<div class="sub">Painel da recepção</div></div></div>', unsafe_allow_html=True)
    turno = st.segmented_control("Turno em análise", TURNOS, default="20:00", key="turno") or "20:00"

    chuva_agora = int(cfg.get("chuva") or 0) == 1
    st.session_state.chuva = chuva_agora  # o botão sempre mostra o que está na planilha
    st.toggle("Está chovendo", key="chuva", on_change=mudar_chuva, disabled=not online,
              help="Atualiza a chuva na planilha. A chance de falta de todas as reservas é recalculada.")

    if st.button("Atualizar dados", width="stretch", icon=":material/refresh:"):
        carregar.clear()
        st.rerun()
    st.caption("Dados de exemplo" if dados.get("exemplo") else f"Atualizado em {dados.get('gerado_em', '')}")

    if url_n8n:
        st.markdown('<div class="mc-rotulo-lateral">Experiência do cliente</div>', unsafe_allow_html=True)
        st.link_button("Fazer uma reserva", f"{url_n8n}/form/mesa-certa-reserva", width="stretch",
                       icon=":material/event_available:")
        st.link_button("Entrar na fila", f"{url_n8n}/form/mesa-certa-fila", width="stretch",
                       icon=":material/groups:")
        st.link_button("Mensagens de confirmação", f"{url_n8n}/webhook/mesa-certa-confirmacoes?turno={turno}",
                       width="stretch", icon=":material/sms:")
        st.caption("Abrir as mensagens de confirmação registra o envio na planilha.")

    st.markdown('<div class="mc-rotulo-lateral">Protótipo</div>'
                '<div class="mc-nota">Case iFood Comer Fora</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- cabeçalho
noite = [analisar_turno(dados, t) for t in TURNOS]
a = noite[TURNOS.index(turno)]

chips = (f'<span class="mc-chip{" ativo" if chuva_agora else ""}">{"Chovendo" if chuva_agora else "Sem chuva"}</span>'
         f'<span class="mc-chip">{"Dados de exemplo" if dados.get("exemplo") else "Dados ao vivo"}</span>')
st.markdown(f"""
<div class="mc-cabecalho">
  <div>
    <div class="mc-sobretitulo">Painel da recepção</div>
    <div class="mc-titulo">{escape(str(cfg.get('restaurante', '')))}</div>
    <div class="mc-meta">{escape(data_da_noite(cfg.get('data_noite', '')))} · {int(cfg.get('mesas_total') or 0)} mesas · risco aceito de {pct(a['risco_max'])}</div>
  </div>
  <div>{chips}</div>
</div>""", unsafe_allow_html=True)

if dados.get("exemplo"):
    st.info("Modo de demonstração com dados de exemplo. Para ligar ao n8n, configure N8N_URL e PAINEL_TOKEN nos "
            "Secrets do app.")

aviso = st.session_state.pop("aviso", None)
if aviso:
    (st.success if aviso[0] == "ok" else st.error)(aviso[1])

aba_geral, aba_turno, aba_fila, aba_modelo, aba_ia = st.tabs(
    ["Dashboard geral", "Operação do turno", "Fila de espera", "Como o modelo decide", "Resumo com IA"])

# ---------------------------------------------------------------- dashboard geral
with aba_geral:
    mesas_total = int(cfg.get("mesas_total") or 20)
    kpis([
        ("Reservas na noite", sum(x["reservas_ativas"] for x in noite),
         f"{sum(x['confirmadas'] for x in noite)} confirmadas · {sum(x['chegaram'] for x in noite)} chegaram", False),
        ("Faltas esperadas", decimal(sum(x["faltas_esperadas"] for x in noite)), "soma das chances de falta", False),
        ("Mesas liberadas para a fila", sum(x["mesas_cedidas"] for x in noite),
         f"sem passar de {pct(a['risco_max'])} de risco", True),
        ("Confirmações a enviar", sum(len(x["sem_confirmacao"]) for x in noite),
         f"risco a partir de {pct(a['limite_confirmacao'])}", False),
        ("Grupos na fila", sum(len(x["fila"]) for x in noite), "esperando agora", False),
    ])

    col_mesas, col_espera = st.columns([3, 2], gap="medium")
    with col_mesas, st.container(border=True):
        cartao_titulo("Uso das mesas por turno",
                      f"As {mesas_total} mesas: reservadas, cedidas à fila pelo modelo e livres para quem chega sem reserva")
        partes = ["Reservadas", "Cedidas à fila", "Livres"]
        linhas = []
        for x in noite:
            k = x["mesas_cedidas"]
            valores = [x["reservas_ativas"] - k, k, max(0, mesas_total - x["reservas_ativas"])]
            linhas += [{"Turno": x["turno"], "Parte": p, "Mesas": v, "ordem": i}
                       for i, (p, v) in enumerate(zip(partes, valores))]
        base = (alt.Chart(pd.DataFrame(linhas))
                .transform_stack(stack="Mesas", as_=["inicio", "fim"], groupby=["Turno"],
                                 sort=[alt.SortField("ordem")])
                .transform_calculate(meio="(datum.inicio + datum.fim) / 2"))
        eixo_y = alt.Y("Turno:N", sort=TURNOS, title=None,
                       axis=alt.Axis(labelColor=TEXTO, labelFontWeight=700, labelFontSize=13))
        barras = base.mark_bar(height=30, stroke="#FFFFFF", strokeWidth=2, cornerRadius=4).encode(
            y=eixo_y,
            x=alt.X("inicio:Q", title="Mesas", scale=alt.Scale(domain=[0, mesas_total]), axis=alt.Axis(tickCount=5)),
            x2="fim:Q",
            color=alt.Color("Parte:N", scale=alt.Scale(domain=partes, range=[CINZA_ESCURO, VERMELHO, CINZA_CLARO]),
                            sort=partes),
            tooltip=[alt.Tooltip("Turno:N"), alt.Tooltip("Parte:N"), alt.Tooltip("Mesas:Q")])
        rotulos = base.transform_filter("datum.Mesas >= 1").mark_text(fontSize=13, fontWeight=700).encode(
            y=eixo_y, x="meio:Q", text="Mesas:Q",
            color=alt.condition(f"datum.Parte == '{partes[2]}'", alt.value(TEXTO), alt.value("#FFFFFF")))
        st.altair_chart(estilo((barras + rotulos).properties(height=260)), width="stretch")

    with col_espera, st.container(border=True):
        cartao_titulo("Espera média na fila", "Sem ceder mesas e com a recomendação")
        momentos = ["Sem ceder mesas", "Com a recomendação"]
        pontos = []
        for x in noite:
            for m, v in zip(momentos, [x["espera_sem_ceder"], x["espera_recomendada"]]):
                if v == v and v != float("inf"):
                    pontos.append({"Turno": x["turno"], "Momento": m, "Minutos": round(v, 1), "Texto": minutos(v)})
        df_pontos = pd.DataFrame(pontos)
        eixo_y2 = alt.Y("Turno:N", sort=TURNOS, title=None,
                        axis=alt.Axis(labelColor=TEXTO, labelFontWeight=700, labelFontSize=13))
        ligacao = alt.Chart(df_pontos).mark_rule(color="#D6D6DA", strokeWidth=2).encode(
            y=eixo_y2, x="min(Minutos):Q", x2="max(Minutos):Q")
        marcas = alt.Chart(df_pontos).mark_circle(size=170, opacity=1, stroke="#FFFFFF", strokeWidth=2).encode(
            y=eixo_y2, x=alt.X("Minutos:Q", title="Minutos", scale=alt.Scale(domainMin=0, nice=True)),
            color=alt.Color("Momento:N", scale=alt.Scale(domain=momentos, range=["#A1A1AA", VERMELHO]), sort=momentos),
            tooltip=[alt.Tooltip("Turno:N"), alt.Tooltip("Momento:N"), alt.Tooltip("Texto:N", title="Espera")])
        valores = alt.Chart(df_pontos).transform_filter(f"datum.Momento == '{momentos[1]}'").mark_text(
            dy=-17, dx=-6, align="left", fontSize=12, fontWeight=700, color=TEXTO).encode(
            y=eixo_y2, x="Minutos:Q", text="Texto:N")
        st.altair_chart(estilo((ligacao + marcas + valores).properties(height=260)), width="stretch")

    st.dataframe(pd.DataFrame([{
        "Turno": x["turno"],
        "Reservas": x["reservas_ativas"],
        "Faltas esperadas": decimal(x["faltas_esperadas"]),
        "Recomendação": (f"Ceder {x['mesas_cedidas']} mesa" + ("s" if x["mesas_cedidas"] > 1 else "")
                         if x["mesas_cedidas"] else "Manter reservas"),
        "Risco para quem reservou": pct(x["risco"]),
        "Espera média": (f"{minutos(x['espera_sem_ceder'])} → {minutos(x['espera_recomendada'])}"
                         if x["mesas_cedidas"] else minutos(x["espera_recomendada"])),
        "Na fila agora": len(x["fila"]),
        "Confirmações a enviar": len(x["sem_confirmacao"]),
    } for x in noite]), hide_index=True, width="stretch")

# ---------------------------------------------------------------- operação do turno
with aba_turno:
    k = a["mesas_cedidas"]
    if a["alerta"]:
        classe, chamada = "mc-rec", "Pare de aceitar grupos sem reserva"
        motivo = (f"Mesmo cedendo mesas dentro do risco aceito, a fila não para de crescer com "
                  f"{a['mesas_para_fila']} mesas. Ofereça reserva em outro horário.")
    elif k > 0:
        classe, chamada = "mc-rec", f"Ceder {k} mesa{'s' if k > 1 else ''} reservada{'s' if k > 1 else ''} para a fila"
        motivo = "As faltas esperadas no turno cobrem essa cessão dentro do risco aceito."
    else:
        classe, chamada = "mc-rec neutra", "Manter todas as mesas reservadas"
        if a["espera_sem_ceder"] <= 2:
            motivo = f"A fila já anda bem com {a['mesas_para_fila']} mesas livres."
        elif a["risco_mais_um"] is not None:
            motivo = (f"Ceder 1 mesa teria {pct(a['risco_mais_um'])} de risco de deixar alguém com reserva sem mesa, "
                      f"acima do limite de {pct(a['risco_max'])}.")
        else:
            motivo = "Não há reservas ativas no turno."
    st.markdown(f"""
<div class="mc-card {classe}">
  <div class="mc-sobretitulo">Recomendação · turno das {turno}</div>
  <div class="chamada">{escape(chamada)}</div>
  <div class="motivo">{escape(motivo)}</div>
  <div class="numeros">
    <div><span class="rot">Risco para quem reservou</span><b>{pct(a['risco'])}</b> <span class="comp">de {pct(a['risco_max'])} aceitos</span></div>
    <div><span class="rot">Espera média na fila</span><b>{minutos(a['espera_sem_ceder'])} → {minutos(a['espera_recomendada'])}</b></div>
    <div><span class="rot">Mesas para a fila</span><b>{a['mesas_livres_sem_ceder']} → {a['mesas_para_fila']}</b></div>
    <div><span class="rot">Faltas esperadas</span><b>{decimal(a['faltas_esperadas'])}</b> <span class="comp">de {a['reservas_ativas']} reservas</span></div>
  </div>
</div>""", unsafe_allow_html=True)

    todas = [r for r in dados["reservas"] if str(r.get("turno")) == turno]
    if a["sem_confirmacao"]:
        nomes = " · ".join(f"<b>{escape(str(r['nome']))}</b> {pct(chance_falta(r))}" for r in a["sem_confirmacao"])
        c_aviso, c_botao = st.columns([4, 1], vertical_alignment="center")
        c_aviso.markdown(f'<div class="mc-aviso">Confirmar antes do turno: {nomes}</div>', unsafe_allow_html=True)
        if url_n8n:
            c_botao.link_button("Enviar confirmações", f"{url_n8n}/webhook/mesa-certa-confirmacoes?turno={turno}",
                                type="primary", width="stretch")

    ordem = {"pendente": 0, "confirmada": 1, "chegou": 2, "faltou": 3, "cancelada": 4}
    todas.sort(key=lambda r: (ordem.get(r.get("status"), 9), -chance_falta(r)))
    tabela = pd.DataFrame([{
        "Cliente": r.get("nome", ""),
        "Pessoas": int(r.get("tamanho_grupo") or 0),
        "Status": STATUS.get(r.get("status"), r.get("status")),
        "Risco de falta": None if r.get("status") in ("faltou", "cancelada") else round(chance_falta(r) * 100),
        "Confirmação enviada": hora_legivel(r.get("confirmacao_enviada_em")) or "",
        "Resposta do cliente": r.get("ia_interpretacao") or "",
        "Código": r.get("id_reserva", ""),
    } for r in todas])
    if tabela.empty:
        st.write("Nenhuma reserva neste turno.")
    else:
        st.dataframe(tabela, hide_index=True, width="stretch", column_config={
            "Risco de falta": st.column_config.ProgressColumn(format="%d%%", min_value=0, max_value=100),
            "Resposta do cliente": st.column_config.TextColumn(width="large"),
        })

    marcaveis = {r["id_reserva"]: r for r in todas if r.get("status") != "cancelada"}
    if marcaveis:
        st.markdown('<div class="mc-cartao-titulo" style="margin-top:8px">Registrar chegada</div>',
                    unsafe_allow_html=True)
        c_sel, c1, c2, c3 = st.columns([3, 1, 1, 1], vertical_alignment="bottom")
        codigo = c_sel.selectbox(
            "Reserva", list(marcaveis), key="reserva_escolhida",
            format_func=lambda c: f"{marcaveis[c]['nome']} · {int(marcaveis[c].get('tamanho_grupo') or 0)} pessoas · "
                                  f"{STATUS.get(marcaveis[c].get('status'), marcaveis[c].get('status'))}")
        escolhida = marcaveis[codigo]
        if c1.button("Chegou", type="primary", width="stretch",
                     disabled=not online or escolhida["status"] == "chegou"):
            executar("Registrando a chegada...", acao="chegou", id_reserva=escolhida["id_reserva"])
        if c2.button("Não veio", width="stretch", disabled=not online or escolhida["status"] == "faltou",
                     help="Libera a mesa para a fila."):
            executar("Liberando a mesa...", acao="faltou", id_reserva=escolhida["id_reserva"])
        if c3.button("Desfazer", width="stretch",
                     disabled=not online or escolhida["status"] not in ("chegou", "faltou")):
            executar("Desfazendo...", acao="desfazer", id_reserva=escolhida["id_reserva"])

        with st.expander("Detalhar o risco de uma reserva"):
            r = marcaveis[st.selectbox("Reserva", list(marcaveis), key="reserva_explicada",
                                       format_func=lambda c: f"{marcaveis[c]['nome']} ({pct(chance_falta(marcaveis[c]))})")]
            f = fatores_da_reserva(r, dados["modelo"]["coeficientes"], cfg)
            st.markdown(f"Ponto de partida: **{pct(f['chance_base'])}**. Cada fator multiplica as chances "
                        f"(p / (1 − p)) pelo valor da tabela. Resultado para {escape(str(r['nome']))}: "
                        f"**{pct(f['chance_final'])}**.")
            st.dataframe(pd.DataFrame([{
                "Fator": x["fator"], "Valor": x["valor"],
                "Multiplica as chances por": decimal(x["multiplica_chances"], 2),
                "Efeito": "Aumenta" if x["multiplica_chances"] > 1 else "Diminui",
            } for x in f["fatores"]]), hide_index=True, width="stretch")
            st.caption("Regressão logística ajustada em 8.000 reservas sintéticas (aba modelo da planilha).")

# ---------------------------------------------------------------- fila
with aba_fila:
    fila = a["fila"]
    kpis([
        ("Grupos esperando", len(fila), f"turno das {turno}", False),
        ("Mesas atendendo a fila", a["mesas_para_fila"],
         f"{a['mesas_cedidas']} cedida(s) pelas reservas" if a["mesas_cedidas"] else "sem ceder reservas", False),
        ("Espera média prevista", minutos(a["espera_recomendada"]),
         f"{decimal(a['chegadas_por_hora'], 0)} grupos sem reserva por hora", True),
    ])
    if not fila:
        st.write(f"Ninguém esperando no turno das {turno}.")
    else:
        st.dataframe(pd.DataFrame([{
            "Posição": i + 1, "Cliente": g.get("nome", ""), "Pessoas": int(g.get("tamanho_grupo") or 0),
            "Entrou": hora_legivel(g.get("entrou_em")),
            "Espera informada": f"até {int(g.get('espera_ate_min') or 0)} min",
            "Origem": str(g.get("origem", "")).capitalize(),
        } for i, g in enumerate(fila)]), hide_index=True, width="stretch")
        c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment="bottom")
        if c1.button(f"Chamar o próximo: {fila[0].get('nome', '')}", type="primary", width="stretch",
                     disabled=not online):
            executar("Registrando...", acao="sentou", id_grupo=fila[0]["id_grupo"])
        grupos = {g["id_grupo"]: g for g in fila}
        desistiu = c2.selectbox("Grupo que desistiu", list(grupos), key="grupo_desistiu",
                                format_func=lambda c: f"{grupos[c].get('nome', '')} ({int(grupos[c].get('tamanho_grupo') or 0)} pessoas)")
        if c3.button("Desistiu", width="stretch", disabled=not online):
            executar("Registrando...", acao="desistiu", id_grupo=desistiu)

# ---------------------------------------------------------------- como o modelo decide
with aba_modelo:
    k = a["mesas_cedidas"]
    st.markdown(
        f"Cada reserva tem sua própria chance de falta (regressão logística). Somadas, elas formam a distribuição "
        f"do número de faltas no turno (Poisson-binomial). Ceder **k** mesas só dá errado se faltarem **menos de k** "
        f"reservas. Entre as opções com risco até **{pct(a['risco_max'])}**, o modelo escolhe a que deixa a fila "
        f"(M/M/c, Erlang C) mais rápida, sem ceder mesas à toa.")

    with st.container(border=True):
        cartao_titulo(f"Quantas das {a['reservas_ativas']} reservas devem faltar no turno das {turno}",
                      f"Em vermelho, os cenários em que ceder {k} mesa(s) deixaria alguém sem mesa: {pct(a['risco'])}"
                      if k else "Probabilidade de cada número de faltas")
        dist = a["distribuicao"]
        limite_grafico = max(6, min(len(dist), int(a["faltas_esperadas"] * 2) + 4))
        situacoes = ["Ceder daria certo", "Alguém com reserva ficaria sem mesa"]
        grafico = pd.DataFrame({
            "Faltas": list(range(limite_grafico)),
            "Probabilidade": dist[:limite_grafico],
            "Situação": [situacoes[1] if j < k else situacoes[0] for j in range(limite_grafico)],
        })
        st.altair_chart(estilo(alt.Chart(grafico).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4,
                                                            width={"band": 0.7}).encode(
            x=alt.X("Faltas:O", title="Número de faltas no turno", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Probabilidade:Q", title=None, axis=alt.Axis(format="%", tickCount=4)),
            color=alt.Color("Situação:N", scale=alt.Scale(domain=situacoes, range=[CINZA_CLARO, VERMELHO])),
            tooltip=[alt.Tooltip("Faltas:O"), alt.Tooltip("Probabilidade:Q", format=".1%")],
        ).properties(height=260)), width="stretch")

    st.dataframe(pd.DataFrame([{
        "Mesas cedidas": int(o["mesas_cedidas"]),
        "Mesas para a fila": int(o["mesas_para_fila"]),
        "Risco para quem reservou": pct(o["risco"]),
        "Espera média": minutos(o["espera_media_min"]),
        "Dentro do limite": "Sim" if o["risco"] <= a["risco_max"] else "Não",
        "Escolha do modelo": "Recomendada" if int(o["mesas_cedidas"]) == k else "",
    } for _, o in a["tabela"].head(6).iterrows()]), hide_index=True, width="stretch")

    metricas = {m["metrica"]: m["valor"] for m in dados["modelo"].get("metricas", [])}
    if metricas:
        st.markdown('<div class="mc-cartao-titulo" style="margin-top:8px">Qualidade do modelo</div>',
                    unsafe_allow_html=True)
        kpis([
            ("AUC", decimal(metricas.get("auc", 0), 2), "0,5 seria acaso; 1 seria perfeito", False),
            ("Brier", decimal(metricas.get("brier", 0), 3),
             f"contra {decimal(metricas.get('brier_ingenuo', 0), 3)} de um chute pela média", False),
            ("Faltas previstas x observadas",
             f"{decimal(metricas.get('faltas_previstas', 0), 0)} x {decimal(metricas.get('faltas_observadas', 0), 0)}",
             "base de teste com 2.400 reservas", False),
        ])

# ---------------------------------------------------------------- resumo com IA
with aba_ia:
    st.markdown("O Gemini transforma os números do turno num recado curto para a equipe. A recomendação continua "
                "vindo do modelo estatístico: a IA recebe apenas números e nomes curtos, validados pelo n8n.")
    numeros = numeros_para_resumo(a)
    chave = f"resumo_{turno}"
    if st.button(f"Gerar resumo do turno das {turno}", type="primary", disabled=not online):
        try:
            with st.spinner("Gerando o resumo..."):
                st.session_state[chave] = FONTE.resumo(numeros)
        except FonteErro as erro:
            st.session_state[chave] = {"ok": False, "erro": str(erro)}
    resposta = st.session_state.get(chave)
    if resposta:
        if resposta.get("ok"):
            st.markdown(f'<div class="mc-card mc-rec"><div class="mc-sobretitulo">Resumo do turno das {turno}</div>'
                        f'<div class="mc-ia" style="margin-top:8px">{escape(resposta["texto"])}</div>'
                        f'<div class="mc-nota" style="margin-top:12px">Gerado por '
                        f'{escape(resposta.get("modelo_ia", "Gemini"))} · registrado na aba log_ia</div></div>',
                        unsafe_allow_html=True)
        else:
            st.error(resposta.get("erro", "Não foi possível gerar o resumo agora."))
    with st.expander("Dados enviados para a IA"):
        st.json(numeros)
