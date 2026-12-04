# Mesa Certa | Etapa 1: cérebro estatístico

Solução para o case AI Builder do iFood Comer Fora.
A dor: **mesa reservada vazia enquanto existe fila na porta.**
O princípio: **IA nas pontas, estatística no meio.** Quem decide é a conta deste repositório; o Claude (nas próximas etapas) só interpreta mensagens e explica a recomendação.

## Como rodar

**No computador**
```
pip install -r requirements.txt
python gerar_dados.py      # cria os dados sintéticos em dados/
python treinar_modelo.py   # ajusta o modelo e salva em modelo/
python mesa_certa.py       # demonstração do turno das 20h, com e sem chuva
python testes.py           # confere tudo por caminhos independentes
```

**No Google Colab**: suba os arquivos `.py` e o `requirements.txt`, rode `!pip install statsmodels` e depois `!python gerar_dados.py`, `!python treinar_modelo.py`, e assim por diante.

## Mapa dos arquivos

| Arquivo | O que faz |
|---|---|
| `gerar_dados.py` | Cria 8.000 reservas históricas a partir de premissas escolhidas por nós, mais uma sexta-feira de exemplo com 28 reservas |
| `treinar_modelo.py` | Regressão logística, odds ratios, AUC, Brier, calibração e exportação dos coeficientes |
| `mesa_certa.py` | Probabilidade de falta, distribuição de faltas (Poisson-binomial), fila (Erlang C) e a regra de decisão |
| `testes.py` | Confere cada peça contra uma simulação independente |
| `modelo/coeficientes.json` | O que o n8n e o painel vão usar para calcular o risco de cada reserva |
| `modelo/calibracao.png` | Gráfico para o slide: previsto x observado |

## Resultados

**Modelo de no-show (base de teste, 2.400 reservas)**
- AUC = 0,75: o modelo ordena bem quem tem mais chance de faltar.
- Brier = 0,096, contra 0,107 de um modelo que chuta sempre a média.
- Faltas previstas 284, observadas 291: a soma das probabilidades bate com a realidade. Isso é essencial, porque o painel soma probabilidades.
- Os 8 coeficientes verdadeiros caíram dentro do IC 95% no treino.

**Como ler as odds ratios** (cuidado: odds não é probabilidade)
- Cada falta anterior multiplica a *chance* (odds) de faltar por cerca de 2,2.
- Confirmar a reserva multiplica a chance por 0,22, ou seja, reduz cerca de 78%.
- 10 dias a mais de antecedência multiplicam a chance por cerca de 1,8 (1,063 elevado a 10).
- Fim de semana teve p = 0,06: o efeito existe nas premissas (-0,25), mas a amostra não teve poder para detectá-lo com 5% de significância. Bom exemplo para comentar.

**Decisão no turno das 20h** (20 mesas, 12 reservas, 5 grupos/h sem reserva, refeição de 75 min)

| Cenário | Faltas esperadas | Mesas cedidas à fila | Risco | Espera média |
|---|---|---|---|---|
| Sem ceder mesas | 2,4 | 0 | 0% | 17,9 min |
| Sem chuva | 2,4 | 1 (Lia, 62%) | 4,6% | 6,4 min |
| Com chuva | 3,4 | 2 (Lia e Karen) | 8,0% | 2,5 min |

"Risco" = chance de um cliente com reserva chegar e não encontrar mesa. O dono escolhe o máximo aceitável (padrão: 10%).
A virada "começou a chover" é uma ótima mudança ao vivo para a demo.

## Premissas e limitações (fale delas antes que perguntem)

1. **Dados sintéticos.** O modelo prova que o pipeline funciona, não que prevê o mundo real. Com dados reais, as mesmas etapas se repetem.
2. **Mesas iguais.** Não diferenciamos mesa de 2 e de 6 lugares.
3. **Turnos de 1 hora** analisados separadamente, com chegada constante dentro do turno.
4. **Refeição com duração exponencial** (premissa do M/M/c). O `testes.py` mostra que, se a duração variar menos (mais realista), a espera real é menor: 10,6 min em vez de 17,9. Ou seja, o modelo é **conservador**. Uma evolução possível é a aproximação de Allen-Cunneen, que multiplica a espera por (1 + CV²)/2.
5. **Faltas independentes** entre reservas (um grupo de amigos que desiste junto quebraria isso).
6. **Chuva só mexe no no-show**, não na quantidade de gente que chega sem reserva.

## Etapa 2: banco de dados (Google Sheets)

Planilha "Mesa Certa Base", com 5 abas:
- `config`: parâmetros do restaurante (valores em azul são entradas, como mesas, risco máximo, chuva e o modelo de IA).
- `modelo`: coeficientes da regressão, odds ratios por fórmula e métricas de teste.
- `reservas`: uma linha por reserva. A coluna `p_no_show` é calculada pela própria planilha, com a mesma fórmula do Python, e muda na hora se a chuva mudar ou o cliente confirmar.
- `fila`: grupos esperando mesa.
- `log_ia`: tudo o que a IA recebeu e respondeu, com a decisão tomada e a versão do prompt.

## Etapa 3: fluxos do n8n

Veja `n8n/README.md`: quatro fluxos (nova reserva, confirmações, resposta do cliente com Gemini e fila), o passo a passo para importar e o roteiro de teste.

## Próximas etapas

- **Etapa 4:** painel da recepção no Streamlit, publicado num link.
- **Etapa 5:** business case no Excel, slide do processo e ensaio.
