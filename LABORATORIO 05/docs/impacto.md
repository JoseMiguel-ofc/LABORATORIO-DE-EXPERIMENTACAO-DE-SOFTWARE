# Impacto: o que o resultado significa para quem usa a Steam

Parte da Pessoa B. Números de `impacto/resultados/impacto.md`, gerado por
`python -m impacto.estimativa_impacto --fim 2026-12-03T00:00:00Z` sobre o
dataset de 19/11/2026 19:38 a 02/12/2026 22:17 UTC (114 horas com medição por
endpoint: 38 no pico e 76 fora). Os testes citados são os de `analise/analise.py`
(Pessoa A) no mesmo recorte.

## Como a estimativa é feita

Uma diferença de latência entre pico e fora do pico só importa se, somada sobre
todos os usuários, vira um tempo de espera relevante:

> espera extra por dia (h) = Δ × N × R × S / 3.600.000

| Símbolo | O que é | Valor | Origem |
|---|---|---|---|
| Δ | Latência mediana no pico − fora do pico, por endpoint | 25 a 66 ms (tabela abaixo) | Medido |
| N | Usuários online simultâneos no pico (mediana por hora) | 33.519.532 | Medido na página de estatísticas da Valve; o Steam Charts mostrava pico de 38.143.246 em 19/11/2026 |
| R | Requisições equivalentes às medidas, por sessão | 5 / 20 / 50 | **Suposição** (não há número público) |
| S | Sessões por usuário dentro do pico | 1 / 1 / 2 | **Suposição** |

O IC de 95% do Δ vem de um bootstrap que sorteia **dias inteiros** (14 dias),
para não tratar horas vizinhas como independentes.

## Resultado

| Endpoint | Δ mediano | IC 95% | H1 após Holm | Espera extra por usuário (central) | Horas somadas por dia (central) | Faixa |
|---|---|---|---|---|---|---|
| GetServerInfo (primário) | 66,2 ms | 16,7 a 127,1 | rejeita H0 (p = 0,003; Cliff 0,36) | 1,3 s | ≈ 12.300 h | 780 a 118.000 h |
| PaginaLoja | 50,1 ms | 17,6 a 81,9 | rejeita H0 (p = 0,009; Cliff 0,37) | 1,0 s | ≈ 9.300 h | 820 a 76.000 h |
| GetNumberOfCurrentPlayers (CS2) | 47,1 ms | 1,5 a 79,4 | rejeita H0 (p = 0,045; Cliff 0,31) | 0,9 s | ≈ 8.800 h | 70 a 74.000 h |
| appdetails | 38,1 ms | 19,9 a 48,4 | não rejeita (p = 0,065) | 0,8 s | ≈ 7.100 h | 930 a 45.000 h |
| GetNumberOfCurrentPlayers (Dota 2) | 41,8 ms | −8,4 a 91,1 | não rejeita | 0,8 s | ≈ 7.800 h | 0 a 85.000 h |
| GetNumberOfCurrentPlayers (PUBG) | 24,6 ms | −5,4 a 63,4 | não rejeita | 0,5 s | ≈ 4.600 h | 0 a 59.000 h |

**Leitura.** Em todos os endpoints a mediana do pico foi maior. Em quatro deles o
IC do Δ fica inteiro acima de zero. Para um usuário, a diferença é de dezenas de
milissegundos por requisição, abaixo dos ~100 ms a partir dos quais uma pessoa
costuma perceber atraso numa interação isolada. No cenário central, isso soma
cerca de 1 segundo por usuário por dia. O número só fica grande quando é
multiplicado por 33,5 milhões de pessoas: da ordem de 10 mil horas de espera
somadas por dia no endpoint primário. A faixa vai de algumas centenas a mais de
100 mil horas porque depende do IC do Δ e, principalmente, de R e S. Mudar R de
5 para 50 multiplica o resultado por 10.

**Disponibilidade.** Nenhuma falha em 684 medições dos serviços (114 horas × 6
endpoints). A janela candidata de manutenção teve 3 horas medidas, todas com
sucesso, então H3 não mostra efeito (Fisher p = 1). Isso não prova que não há
falhas na manutenção: 3 horas é muito pouco.

**Downdetector.** A consulta manual de 03/12 (`dados/downdetector_manual.csv`)
não mostrou picos de relatos no período. O único registro foi um relato sobre a
atualização de terça, 24/11, justamente uma janela que a coleta não mediu (ainda
antes da correção do agendamento). A janela de 01/12 foi medida inteira, sem
falhas, e o Downdetector também não registra nada nesse dia. As duas fontes
concordam: não houve incidente visível no período. Não dá para saber se a
atualização de 24/11 afetou a Web API ou a loja.

## O que dá para afirmar

- No período medido, **vistos de um data center nos EUA**, os serviços públicos
  da Steam responderam algumas dezenas de milissegundos mais devagar entre 14h
  e 22h UTC. O efeito é de tamanho pequeno a médio (delta de Cliff 0,22 a 0,37).
- Para um usuário isolado, a diferença é imperceptível. Somada sobre todos, é da
  ordem de milhares de horas por dia, dentro das premissas declaradas.
- A disponibilidade externa observada foi de 100% nas horas medidas, um SLI de
  disponibilidade medido de fora.

## O que **não** dá para afirmar

- **Que o número de usuários causa a lentidão.** O estudo é observacional. O pico
  de usuários coincide com o horário comercial nos EUA e na Europa, com mais
  tráfego geral na internet e com rotinas internas da Valve. A correlação entre
  usuários e latência (H2) foi fraca (ρ de 0,11 a 0,27) e só se manteve após
  Holm na página da loja.
- **Que o jogador sente isso dentro do jogo.** A Web API e a loja não são os
  servidores das partidas, do matchmaking nem dos downloads.
- **Que um usuário no Brasil vê o mesmo.** A medição saiu dos EUA. No teste
  local feito do Brasil, as latências foram de 3 a 10 vezes maiores.
- **Que as horas somadas são exatas.** R e S são suposições; a faixa mostra o
  quanto o resultado depende delas.
- **Que a Steam é 100% disponível.** Só 36% das horas do período foram medidas
  (62% depois da correção do agendamento de 26/11), e "sucesso entre medições"
  não é o uptime global.
- **Que a manutenção de terça não causa falhas.** Foram só 3 horas na janela
  candidata, sem nenhuma falha em todo o período.

## Para quem o resultado é útil

- **Quem desenvolve sobre a Steam Web API** (bots, sites de estatísticas): no
  período, a mediana ficou entre 80 e 300 ms conforme o endpoint, cerca de 25 a
  65 ms a mais no pico, e não houve falhas. Isso serve de base para timeouts.
  Tarefas pesadas podem ser agendadas fora do intervalo de 14h a 22h UTC
  (11h a 19h em Brasília).
- **Usuários comuns:** o horário não muda nada perceptível na loja e na API.
