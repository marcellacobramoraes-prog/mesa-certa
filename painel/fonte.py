"""
Mesa Certa | de onde o painel tira os dados.

Online: tudo passa pelo n8n (faixas 5, 6 e 7 do fluxo único), que é quem tem acesso à planilha
e ao Gemini. O painel só conhece o endereço do n8n e a senha simples token_painel.
Offline (sem N8N_URL configurado): usa painel/exemplo_dados.json, só leitura.
"""

import json
from pathlib import Path

import requests

EXEMPLO = Path(__file__).parent / "exemplo_dados.json"


class FonteErro(Exception):
    pass


class Fonte:
    def __init__(self, url_n8n=None, token=None, tempo_limite=40):
        self.url = (url_n8n or "").rstrip("/")
        self.token = token or ""
        self.tempo_limite = tempo_limite

    @property
    def online(self):
        return bool(self.url and self.token)

    def _pedir(self, metodo, caminho, corpo=None):
        try:
            resposta = requests.request(metodo, f"{self.url}/webhook/{caminho}", json=corpo,
                                        headers={"x-painel-token": self.token}, timeout=self.tempo_limite)
        except requests.RequestException as erro:
            raise FonteErro(f"Não consegui falar com o n8n ({erro.__class__.__name__}). "
                            "Confira se o fluxo está publicado.") from erro
        if resposta.status_code == 404:
            raise FonteErro("O n8n não achou esse endereço. O fluxo 'Case iFood | Mesa Certa (completo)' está publicado?")
        if resposta.status_code >= 400:
            raise FonteErro(f"O n8n respondeu com erro {resposta.status_code}.")
        try:
            return resposta.json()
        except ValueError as erro:
            raise FonteErro("O n8n respondeu algo que não é JSON.") from erro

    def carregar(self):
        if not self.online:
            dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
            dados["exemplo"] = True
            return dados
        dados = self._pedir("GET", "mesa-certa-painel")
        if not dados.get("ok"):
            raise FonteErro(f"O n8n recusou o pedido: {dados.get('erro', 'motivo desconhecido')}. "
                            "Confira se PAINEL_TOKEN nos Secrets é igual ao token_painel da planilha privada (aba token).")
        return dados

    def acao(self, **corpo):
        if not self.online:
            raise FonteErro("No modo de demonstração as ações ficam desligadas.")
        return self._pedir("POST", "mesa-certa-painel-acao", corpo)

    def resumo(self, numeros):
        if not self.online:
            raise FonteErro("No modo de demonstração o resumo com IA fica desligado.")
        return self._pedir("POST", "mesa-certa-painel-resumo", numeros)
