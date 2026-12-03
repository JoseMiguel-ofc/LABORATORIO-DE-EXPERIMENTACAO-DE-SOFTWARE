# Relatório de validação da coleta

Nenhum problema estrutural encontrado.

## Resumo

- Arquivo: `coleta.csv`
- Linhas: 812
- Primeira medição: 2026-11-19 19:38 UTC; última: 2026-12-02 22:17 UTC
- Endpoints fora do config.json: nenhum

## Valores faltantes

| verificação | linhas | % |
|---|---|---|
| endpoint vazio | 0 | 0.0% |
| latência ausente ou negativa | 0 | 0.0% |
| status vazio com erro registrado (falha sem resposta) | 0 | 0.0% |
| status vazio **sem** erro registrado | 0 | 0.0% |
| usuarios_online ausente | 7 | 0.9% |
| jogadores_top ausente | 0 | 0.0% |

Status vazio com erro preenchido é uma falha registrada (timeout, conexão recusada) e conta como indisponibilidade. `usuarios_online` e `jogadores_top` ficam vazios quando a fonte falhou naquela rodada.

## Duplicatas

- Linhas idênticas: 0
- Mesmo timestamp e endpoint: 0
- Rodadas com um endpoint medido duas vezes: 1

## Execuções do agendador

- Período avaliado: 2026-11-19 19:17 a 2026-12-02 23:17 UTC (317 horários de coleta)
- Rodadas observadas: 115; horários com pelo menos uma rodada: 115; **execuções puladas: 202**
- Maior sequência de horários seguidos sem coleta: 14 h
- Rodadas extras no mesmo horário (ex.: disparo manual): 0
- Rodadas incompletas (menos de 7 medições): 0
- Rodadas em que tudo falhou (provável problema do runner, não da Steam): 0
- Atraso do início da rodada em relação ao minuto 17: mediana 0.0 min, p90 35.5 min, máximo 57.0 min; acima de 30 min: 16

O atraso é medido contra o minuto 17 do próprio horário, porque o GitHub não informa qual disparo do `cron` originou cada execução: uma execução que começou com horas de atraso aparece como rodada daquele horário posterior, e os horários anteriores contam como pulados.

## Outliers de latência (só requisições com sucesso)

| endpoint | n | mediana_ms | Q3 + 1,5 IQR (ms) | outliers 1,5 IQR | extremos 3 IQR | máximo (ms) |
|---|---|---|---|---|---|---|
| GetNumberOfCurrentPlayers_570 | 116 | 99.6 | 302.2 | 5 | 0 | 434.5 |
| GetNumberOfCurrentPlayers_578080 | 116 | 102.0 | 255.5 | 3 | 0 | 294.9 |
| GetNumberOfCurrentPlayers_730 | 116 | 98.2 | 291.3 | 4 | 0 | 345.9 |
| GetServerInfo | 116 | 199.3 | 447.9 | 1 | 0 | 488.3 |
| PaginaLoja | 116 | 262.4 | 460.8 | 8 | 2 | 2425.5 |
| ValveStats | 115 | 285.0 | 661.0 | 3 | 0 | 755.5 |
| appdetails | 116 | 163.0 | 325.2 | 7 | 1 | 488.0 |

Critério de Tukey por endpoint. Nada é removido aqui; a análise de robustez repete os testes com e sem esses valores.

## Cobertura

**115 de 317 horários com dados (36.3%).**

| grupo | horários | com coleta | cobertura |
|---|---|---|---|
| pico (14h-22h UTC) | 107 | 40 | 37.4% |
| fora do pico | 210 | 75 | 35.7% |
| janela candidata de manutenção | 6 | 3 | 50.0% |
| fora da janela | 311 | 112 | 36.0% |

| endpoint | medicoes | sucessos | sucesso entre medições | horários cobertos |
|---|---|---|---|---|
| GetNumberOfCurrentPlayers_570 | 116 | 116 | 100.0% | 36.6% |
| GetNumberOfCurrentPlayers_578080 | 116 | 116 | 100.0% | 36.6% |
| GetNumberOfCurrentPlayers_730 | 116 | 116 | 100.0% | 36.6% |
| GetServerInfo | 116 | 116 | 100.0% | 36.6% |
| PaginaLoja | 116 | 116 | 100.0% | 36.6% |
| appdetails | 116 | 116 | 100.0% | 36.6% |

Horário sem coleta não é falha da Steam: a taxa de sucesso usa como denominador só as medições feitas. `ValveStats` (fonte de usuários online) fica fora desta tabela.
