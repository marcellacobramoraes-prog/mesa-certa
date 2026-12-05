# Mesa Certa

Previsão de no-show e gestão de fila para restaurantes com reserva. Protótipo desenvolvido para o case AI Builder do iFood Comer Fora.

## O problema

Em noites cheias, o restaurante convive com duas perdas ao mesmo tempo: **mesas reservadas vazias** por clientes que não aparecem e **fila na porta** de quem chegou sem reserva. Sem saber quem vai faltar, a casa escolhe no escuro entre segurar a mesa (perde receita e aumenta a espera) e liberá-la (arrisca deixar sem lugar quem reservou).

## A solução

1. **Prever** a chance de falta de cada reserva com regressão logística.
2. **Decidir** quantas mesas reservadas podem ser cedidas à fila sem passar do risco que o restaurante aceita, combinando a distribuição Poisson-binomial das faltas com um modelo de fila M/M/c.
3. **Agir** antes do turno: pedir confirmação às reservas de maior risco e interpretar as respostas em texto livre.
4. **Acompanhar** o turno num painel da recepção, com a recomendação, as reservas por risco e a fila.

Princípio de projeto: **IA nas pontas, estatística no meio.** A IA generativa (Gemini) só interpreta as mensagens dos clientes e resume a situação do turno. Toda decisão vem do modelo estatístico e de regras fixas, que são auditáveis.

## Demonstração

| O que | Quem usa | Link |
|---|---|---|
| Painel da recepção | Equipe do restaurante | https://mesa-certa-dwvrblfexfn29t3rhltjrs.streamlit.app |
| Documentação do projeto | Avaliadores | https://docs.google.com/document/d/1HDXCp6AyEXVIcgtiJgkLSBPf_mnvji4rKw8C42fvXu0 |
| Fazer uma reserva | Cliente | https://marcellacobra.app.n8n.cloud/form/mesa-certa-reserva |
| Responder à confirmação (exemplo: reserva N009) | Cliente | https://marcellacobra.app.n8n.cloud/form/mesa-certa-resposta?codigo=N009 |
| Entrar na fila de espera | Cliente | https://marcellacobra.app.n8n.cloud/form/mesa-certa-fila |
| Mensagens de confirmação do turno | Restaurante | https://marcellacobra.app.n8n.cloud/webhook/mesa-certa-confirmacoes |
| Planilha com os dados (somente leitura) | Avaliadores | https://docs.google.com/spreadsheets/d/1RhjyefpenFp-UxMYHl8B-fbKhSTzfYJj8CYDLy5_6S4/edit?usp=sharing |

Abrir a página de mensagens de confirmação registra o envio na planilha. Se o painel ficar mais de 12 horas sem visitas, a primeira abertura leva alguns segundos a mais. Restaurante e clientes são fictícios.

## Arquitetura

```mermaid
flowchart LR
    cliente["Cliente<br/>formulários"] --> n8n["n8n<br/>fluxo com 7 faixas"]
    painel["Painel da recepção<br/>Streamlit"] -- "token" --> n8n
    n8n <--> planilha[("Google Sheets<br/>config, modelo, reservas,<br/>fila, log_ia")]
    n8n <--> gemini["Gemini<br/>classifica e resume"]
    python["Modelo em Python<br/>treinar_modelo.py"] -- "coeficientes" --> planilha
```

| Componente | Papel |
|---|---|
| **Python** (`gerar_dados.py`, `treinar_modelo.py`, `mesa_certa.py`) | Gera os dados sintéticos, ajusta a regressão logística e implementa a regra de decisão |
| **Google Sheets** | Banco de dados. A coluna `p_no_show` da aba `reservas` é calculada pela própria planilha, com os coeficientes do modelo, e muda na hora quando o cliente confirma ou começa a chover |
| **n8n** | Orquestra tudo: formulários do cliente, mensagens de confirmação, chamadas ao Gemini e as rotas usadas pelo painel. Detalhes em [`n8n/README.md`](n8n/README.md) |
| **Gemini** (`gemini-3.1-flash-lite`) | Interpreta respostas em texto livre e escreve o resumo do turno |
| **Streamlit** (`painel/`) | Painel da recepção. Não acessa a planilha nem a chave do Gemini: tudo passa pelo n8n, protegido por token |

## Como a decisão é tomada

1. **Chance de falta de cada reserva** (regressão logística). Variáveis: dias de antecedência, tamanho do grupo, primeira reserva no restaurante, faltas anteriores, fim de semana, chuva e confirmação.
2. **Quantas reservas devem faltar no turno.** Cada reserva é uma Bernoulli com a sua própria probabilidade; a soma segue uma **Poisson-binomial**, calculada exatamente por programação dinâmica.
3. **Risco de ceder k mesas** = P(faltas < k), isto é, a chance de um cliente com reserva chegar e não encontrar mesa.
4. **Espera da fila** com k mesas cedidas: modelo **M/M/c** (fórmula de Erlang C), com chegadas de grupos sem reserva por hora e duração média da refeição.
5. **Regra:** entre as opções com risco até o limite do restaurante (padrão de 10%), escolhe a menor cessão que deixa a espera média a até 1 minuto da melhor espera possível.
6. **Espera informada a quem entra na fila:** com n grupos na frente e c mesas atendendo a fila, a espera segue uma distribuição Erlang(n + 1, c / duração). O cliente vê a faixa entre os percentis 20 e 80.

## Uso de IA generativa

| Onde | O que a IA faz | O que ela não faz |
|---|---|---|
| Resposta do cliente à confirmação | Classifica a mensagem em JSON: vai comparecer, atraso, novo tamanho do grupo, certeza e um resumo | Não escreve na planilha. Uma regra fixa decide: confirma só sem certeza baixa, cancela só com certeza alta e, na dúvida, nada muda e a equipe confere |
| Resumo do turno no painel | Transforma os números já calculados em poucas frases para a equipe | Não calcula nem muda a recomendação. Recebe apenas números e nomes curtos, validados pelo n8n |

**Proteções implementadas**
- Texto do cliente entre delimitadores, com instrução para tratá-lo apenas como dado.
- Segunda camada contra injeção de instruções, no código e sem depender da IA.
- Validação do formato e dos limites de cada campo devolvido.
- Novas tentativas e tempo-limite nas chamadas ao Gemini; se a IA falhar, a reserva fica para a equipe conferir.
- Registro de toda entrada, interpretação, decisão, modelo, versão do prompt e resposta bruta na aba `log_ia`.
- Rotas do painel protegidas por token, guardado numa planilha privada separada; nenhuma chave no repositório nem na planilha compartilhada.

A evolução dos prompts e os testes reais, incluindo uma tentativa de manipulação que levou à versão 2, estão em [`n8n/prompts/HISTORICO.md`](n8n/prompts/HISTORICO.md).

## Painel da recepção

| Aba | Conteúdo |
|---|---|
| Dashboard geral | Indicadores da noite, uso das mesas por turno (reservadas, cedidas à fila, livres), espera média antes e depois da recomendação e resumo por turno |
| Operação do turno | Recomendação, reservas ordenadas por risco com a resposta interpretada do cliente, registro de chegada e decomposição do risco de cada reserva nos fatores do modelo |
| Fila de espera | Grupos em espera, chamada do próximo e desistências |
| Como o modelo decide | Distribuição Poisson-binomial das faltas, tabela risco x espera e qualidade do modelo |
| Resumo com IA | Resumo do turno escrito pelo Gemini a partir dos números do painel |

A opção "Está chovendo" atualiza a planilha, e a chance de falta de todas as reservas é recalculada.

## Resultados do modelo

**Base de teste: 2.400 reservas sintéticas**
- AUC = 0,75: o modelo ordena bem quem tem mais chance de faltar.
- Brier = 0,096, contra 0,107 de um modelo que prevê sempre a taxa média.
- Faltas previstas 284, observadas 291. A soma das probabilidades está calibrada, o que é essencial porque a regra de decisão soma probabilidades.
- Os 8 coeficientes verdadeiros, usados para gerar os dados, ficaram dentro do intervalo de confiança de 95%.

**Leitura das razões de chances** (odds não é probabilidade)
- Cada falta anterior multiplica a chance de faltar por cerca de 2,2.
- Confirmar a reserva multiplica a chance por 0,22, uma redução de cerca de 78%.
- 10 dias a mais de antecedência multiplicam a chance por cerca de 1,8.
- Fim de semana teve p = 0,06: o efeito existe nas premissas (−0,25), mas a amostra não teve poder para detectá-lo a 5% de significância.

**Exemplo: turno das 20h** (20 mesas, 12 reservas, 5 grupos por hora sem reserva, refeição média de 75 min)

| Cenário | Faltas esperadas | Mesas cedidas à fila | Risco | Espera média |
|---|---|---|---|---|
| Sem ceder mesas | 2,4 | 0 | 0% | 17,9 min |
| Recomendação, sem chuva | 2,4 | 1 | 4,6% | 6,4 min |
| Recomendação, com chuva | 3,4 | 2 | 8,0% | 2,5 min |

## Premissas e limitações

1. **Dados sintéticos.** O modelo demonstra que o pipeline funciona, não que prevê o comportamento real. Com dados reais, as mesmas etapas se repetem.
2. **Mesas iguais.** O protótipo não diferencia mesas de 2 e de 6 lugares.
3. **Turnos de 1 hora** analisados separadamente, com taxa de chegada constante.
4. **Duração da refeição exponencial** (premissa do M/M/c). A simulação em `testes.py` mostra que, com duração menos variável, a espera real é menor (10,6 min em vez de 17,9), ou seja, o modelo é conservador. Uma evolução possível é a aproximação de Allen-Cunneen.
5. **Faltas independentes** entre reservas.
6. **A chuva afeta apenas o no-show**, não a quantidade de grupos sem reserva.

## Dados

O case proíbe dados reais do iFood e dados pessoais. Todo o histórico (8.000 reservas) é gerado por `gerar_dados.py` a partir de coeficientes conhecidos, o que permite verificar se o modelo os recupera. Nomes de clientes e o restaurante "Cantina Exemplo" são fictícios.

## Estrutura do repositório

```
mesa-certa/
├── gerar_dados.py          dados sintéticos: histórico de 8.000 reservas e uma sexta-feira de exemplo
├── treinar_modelo.py       regressão logística, métricas, calibração e exportação dos coeficientes
├── mesa_certa.py           chance de falta, Poisson-binomial, Erlang C e regra de decisão
├── testes.py               confere cada peça contra simulações independentes
├── dados/                  dados gerados e parâmetros do restaurante
├── modelo/                 coeficientes.json e gráfico de calibração
├── n8n/                    código dos nós, prompts, geradores dos fluxos e testes
└── painel/                 painel da recepção em Streamlit e seus testes
```

## Como rodar

**Modelo estatístico**
```
pip install -r requirements.txt
python gerar_dados.py      # cria os dados sintéticos em dados/
python treinar_modelo.py   # ajusta o modelo e salva em modelo/
python mesa_certa.py       # exemplo do turno das 20h, com e sem chuva
python testes.py           # testes por caminhos independentes
```

**Painel**
```
pip install -r painel/requirements.txt
streamlit run painel/app.py
```
Sem configuração, o painel abre em modo de demonstração com `painel/exemplo_dados.json`. Para ligá-lo ao n8n, defina `N8N_URL` e `PAINEL_TOKEN` em `.streamlit/secrets.toml` (fora do controle de versão) ou nos Secrets do Streamlit Community Cloud. O token é o valor de `token_painel` numa planilha privada, separada da planilha de dados (ver [`n8n/README.md`](n8n/README.md)).

**Fluxos do n8n:** ver [`n8n/README.md`](n8n/README.md).

**Testes**

| Comando | O que confere |
|---|---|
| `python testes.py` | Poisson-binomial e Erlang C contra simulação; recuperação dos coeficientes |
| `node n8n/testes/testar_cerebro.js n8n/testes/esperado.json` | A estatística em JavaScript dá os mesmos números do Python |
| `node n8n/testes/testar_fluxos.js n8n/testes/esperado.json` | Nós de código das faixas 1 a 4, incluindo os casos de injeção |
| `node n8n/testes/testar_painel.js` | Nós de código das faixas 5 a 7 (dados, ações e resumo do painel) |
| `python painel/testar_painel.py` | Contas do painel, modo de demonstração e integração com um n8n simulado |
