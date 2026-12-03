# Rascunho da apresentação (10 minutos)

Roteiro de slides da Pessoa B. Tempo sugerido entre parênteses. Os dois
apresentam e ensaiam todas as partes: o professor pode perguntar qualquer coisa
a qualquer um. Os números vêm de `resultados/validacao/`, `impacto/resultados/` e da análise
do A sobre o dataset de 19/11 a 02/12/2026 (tag `dados-v1.0`). Se o A regerar
a análise com outro recorte, confiram os valores antes de apresentar.

| # | Slide | Conteúdo | Quem | Tempo |
|---|---|---|---|---|
| 1 | Título | Latência e disponibilidade da Steam, medidas de fora. Dupla, disciplina, data. | B | 0:15 |
| 2 | Por que a Steam | Os 3 critérios da proposta; pico de 38.143.246 usuários no Steam Charts (19/11/2026). | A | 0:35 |
| 3 | Pergunta e hipóteses | H1 pico mais lento (Mann-Whitney + delta de Cliff); H2 usuários × latência (Spearman); H3 falhas na janela de terça (Fisher + razão de chances). | A | 0:45 |
| 4 | GQM e métricas | Objetivo no template de Basili; latência (razão), status (nominal), período (nominal), disponibilidade (derivada). | A | 0:35 |
| 5 | Como medimos | Diagrama: GitHub Actions → `coletar.py` → 7 requisições com 1 s de pausa → CSV → commit do bot. Ética: 1 req/s, robots.txt, nenhum dado de jogador, User-Agent identificado. | B | 0:50 |
| 6 | O que deu errado e como corrigimos | 1ª semana: o agendador do GitHub disparou só a cada 6-12 h (13% de cobertura, 0 rodadas na janela de terça). Correção em 26/11: execução longa com uma rodada por hora; cobertura subiu para 62% dos horários. | B | 0:50 |
| 7 | Qualidade dos dados | Validação: 115 de 317 horários (36%), 0 duplicatas, 0 rodadas incompletas, atraso mediano 0 min após a correção. Dataset congelado na tag `dados-v1.0`. | B | 0:35 |
| 8 | Resultados H1 e H2 | Gráficos: latência por hora (faixa de pico), boxplot pico × fora, dispersão latência × usuários. H1: pico mais lento em todos os endpoints (Δ 25 a 66 ms, Cliff 0,22 a 0,37); após Holm, rejeita H0 em GetServerInfo, loja e CS2. H2: ρ de 0,11 a 0,27, só a loja após Holm. | A | 1:15 |
| 9 | Resultado H3 e Downdetector | 0 falhas em 684 medições; só 3 horas na janela de terça, então H3 fica sem efeito (p = 1). Downdetector: nenhum pico de relatos no período, só um relato sobre a atualização de terça 24/11 (janela que a coleta não mediu); a janela de 01/12 foi medida sem falhas. | A e B | 0:35 |
| 10 | Impacto | Δ × N × R × S; ≈ 1 s por usuário por dia e ≈ 12 mil h/dia somadas no endpoint primário (faixa de 780 a 118 mil h). O que **não** dá para afirmar. | B | 0:50 |
| 11 | Ameaças à validade | Conclusão e construto (A). Interna: agendador do GitHub; externa: medição a partir dos EUA, só endpoints públicos (B). | A e B | 0:50 |
| 12 | O que reaproveitamos | Lab01: coleta via API e Kanban. Lab03: disponibilidade e recuperação. Lab04: testes de hipótese, poder e dashboard. | B | 0:30 |
| 13 | Dashboard ao vivo | Filtros por endpoint e período; testes recalculados no recorte; impacto. | B | 0:45 |
| 14 | Conclusão | Resposta à pergunta em uma frase, com o nível de evidência (correlacional, exploratório). | A | 0:20 |

## Mensagens principais da parte B

- **Instrumentação:** o coletor mede de fora, com conexão nova a cada requisição,
  e grava falhas como dado (sem novas tentativas).
- **O agendador não é confiável:** medir é parte do experimento; a cobertura
  baixa da 1ª semana virou uma ameaça documentada e uma correção.
- **Impacto com faixa, não número único:** R e S são suposições; mudar R de 5
  para 50 multiplica o resultado por 10.

## Perguntas prováveis do professor

- *Por que minuto 17?* Para fugir do minuto 0, quando o agendador do GitHub fica
  mais carregado e atrasa mais.
- *Por que a cobertura não chegou a 100%?* O GitHub só inicia uma nova execução
  quando um disparo do `cron` acontece; entre o fim de uma execução longa e o
  próximo disparo ficaram lacunas de algumas horas.
- *Por que Mann-Whitney e não t?* Latência é assimétrica à direita; a proposta
  definiu testes de postos antes de ver os dados.
- *Autocorrelação?* Horas vizinhas não são independentes. Os valores-p supõem
  independência, por isso são exploratórios; o IC do impacto usa bootstrap por
  dia inteiro.
- *ValveStats × jogadores dos 3 jogos?* O primeiro é o total oficial da
  plataforma; o segundo é uma aproximação via API, guardada para conferência.
- *Uma falha do runner conta como indisponibilidade?* Não: falha simultânea nos
  três domínios é tratada como problema do runner.
- *E se medisse do Brasil?* No teste local, as latências foram 3 a 10 vezes
  maiores; o resultado vale para um cliente em data center nos EUA.
