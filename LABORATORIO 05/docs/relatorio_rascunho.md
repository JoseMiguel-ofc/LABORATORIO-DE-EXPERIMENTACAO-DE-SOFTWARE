# Lab05 — Latência e disponibilidade dos serviços públicos da Steam

**Rascunho do documento final · Sprint 3 · Pessoa A — Método e Análise · 03/12/2026**

Documento gerado por `analise/gerar_tabelas.py`. A revisão final da dupla deve conferir identificação dos autores, formato exigido pelo professor e coerência com a apresentação. As análises permanecem observacionais e exploratórias.

## Resumo

Foram analisadas 684 tentativas dos 6 serviços, após a seleção horária, no período de 2026-11-19T19:38:13.180000Z a 2026-12-02T22:17:08.110000Z. O endpoint primário apresentou 114 tentativas e 114 latências válidas em 14 dias UTC. Comparam-se horários candidatos de pico, associação com usuários online e falhas na janela candidata de manutenção. São reportados efeitos, testes de referência IID, ajuste de Holm e ICs por reamostragem de dias inteiros. Lacunas, mudança de agendamento, poucos dias e ausência de eventos limitam a inferência.

## 1. Problema, objetivo e critérios de escolha

**Pergunta:** a latência e a disponibilidade observadas dos serviços públicos da Steam variam com o período do dia, o número de usuários online e a janela candidata de manutenção semanal? A escolha considera relevância/volume de uso, observabilidade pública e viabilidade ética da coleta. As evidências, fontes e datas de acesso estão na [proposta da Sprint 1](proposta.md).

**GQM:** analisar os serviços públicos da Steam, com o propósito de caracterizar seu comportamento, com respeito à latência e à disponibilidade, do ponto de vista de um usuário externo, no contexto de medição horária em ambiente real. Q1 compara períodos; Q2 relaciona uso e latência; Q3 examina falhas na janela candidata. Latência e contagens têm escala de razão; status e grupos são nominais; disponibilidade é uma proporção derivada. Não se calcula média dos códigos HTTP.

## 2. Desenho, dados e reprodução

O CSV corresponde à tag local `dados-v1.0`, commit `aef89bb07f795040798f30eea124155404b0b74e`. O corte superior é exclusivo: **2026-12-03T00:00:00Z**. Hash da fonte: `795d71ddc71b5c7118549016890f9ccb6e9e388d0b344be07f2d00858ee98ae1`.

A preparação reaproveita o protocolo anterior: somente endpoints configurados, timestamp real UTC, primeira tentativa de cada endpoint/hora de calendário e exclusão da consulta auxiliar ValveStats. A seleção não prefere sucesso a falha. Valores ausentes não viram zero; timeout é falha e não uma latência de resposta bem-sucedida. `usuarios_online` e a soma `jogadores_top` são variáveis diferentes; H2 usa a primeira.

Foram excluídas 116 consultas auxiliares e 12 repetições por endpoint/hora. No endpoint primário, 114 de 316 horas entre a primeira e a última medição têm dados (36.08%). Esse denominador de calendário observado é explícito e pode diferir do relatório do agendador, que usa o minuto 17 e o corte solicitado.

Pico candidato: 14h ≤ hora UTC < 22h. Manutenção candidata: terça 15h ≤ hora < 18h em America/Los_Angeles, respeitando horário de verão; a janela não certifica uma manutenção ocorrida. A mudança de agendamento em 26/11 e as lacunas fazem parte das limitações. Não houve controle do tráfego da Steam ou da rede do runner.

## 3. Hipóteses e método estatístico

H1 prevê latências relativamente maiores no pico: Mann–Whitney unilateral `greater`, delta de Cliff, diferença e razão descritivas de medianas. O teste de postos não é um teste geral de medianas. H2 prevê associação monotônica positiva entre usuários e latência: Spearman unilateral. H3 prevê mais falhas na janela: Fisher unilateral com razão de chances, preservando zeros. Não rejeição não demonstra igualdade, e correlação não indica causalidade.

Shapiro–Wilk descreve normalidade por serviço e estrato, sem selecionar testes pelo resultado. Os valores-p de H1–H3 continuam sendo referências IID exploratórias, inclusive após Holm. A família primária contém três testes; os outros 5 serviços formam uma família secundária de 15. Hipóteses não estimáveis preservam sua posição no ajuste. Não se somam endpoints como réplicas.

Os ICs percentis de 95% usam **10000 reamostragens**, semente 42, preservando dias completos e os pares usuários/latência. Dias UTC são as unidades usuais; o recorte de terças do Pacífico usa dias locais para não partir uma terça em dois blocos UTC. São exigidos pelo menos três dias contribuintes e 90% de réplicas válidas, com contagens de inválidas. Esses limiares são salvaguardas, não uma demonstração de validade com poucos blocos. ICs são pontuais, sem ajuste simultâneo, e não invertem os testes de Holm.

Quatro sensibilidades são reportadas integralmente: completo, latência sem extremos de Tukey por serviço, terças UTC e terças do Pacífico. O cenário sem extremos remove apenas sua contribuição para latência; tentativas e H3 permanecem intactas. A análise não escolhe o cenário mais favorável como conclusão.

## 4. Resultados

**Tabela 1 — Amostra e latências observadas por serviço.**

| Serviço | Tentativas | Sucessos | Falhas | Latências | Mediana (ms) | IQR (ms) | p95 (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GetServerInfo | 114 | 114 | 0 | 114 | 197.9 | 124.1 | 361.1 |
| GetNumberOfCurrentPlayers_730 | 114 | 114 | 0 | 114 | 98.25 | 93.28 | 276.5 |
| GetNumberOfCurrentPlayers_570 | 114 | 114 | 0 | 114 | 99.65 | 98.8 | 282.4 |
| GetNumberOfCurrentPlayers_578080 | 114 | 114 | 0 | 114 | 100.7 | 77.05 | 237.4 |
| PaginaLoja | 114 | 114 | 0 | 114 | 262.4 | 99.27 | 500.5 |
| appdetails | 114 | 114 | 0 | 114 | 161.7 | 82.98 | 333 |

**Tabela 2 — Hipóteses por serviço, efeitos e valores-p exploratórios.** H1: Cliff; H2: Spearman; H3: OR. n1/n2 significam pico/fora em H1, pares em H2 e janela/fora em H3.

| Serviço | Hipótese | n1 | n2 | Efeito | p IID bruto | p IID Holm | Situação |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GetServerInfo | H1 | 38 | 76 | 0.3605 | 0.0008779 | 0.002634 | ok |
| GetServerInfo | H2 | 113 | 113 | 0.1708 | 0.03526 | 0.07052 | ok |
| GetServerInfo | H3 | 3 | 111 | não estimável | 1 | 1 | sem_falhas |
| GetNumberOfCurrentPlayers_730 | H1 | 38 | 76 | 0.3109 | 0.003478 | 0.04521 | ok |
| GetNumberOfCurrentPlayers_730 | H2 | 113 | 113 | 0.1964 | 0.01856 | 0.1856 | ok |
| GetNumberOfCurrentPlayers_730 | H3 | 3 | 111 | não estimável | 1 | 1 | sem_falhas |
| GetNumberOfCurrentPlayers_570 | H1 | 38 | 76 | 0.2289 | 0.02348 | 0.2113 | ok |
| GetNumberOfCurrentPlayers_570 | H2 | 113 | 113 | 0.1279 | 0.08843 | 0.619 | ok |
| GetNumberOfCurrentPlayers_570 | H3 | 3 | 111 | não estimável | 1 | 1 | sem_falhas |
| GetNumberOfCurrentPlayers_578080 | H1 | 38 | 76 | 0.2164 | 0.03016 | 0.2413 | ok |
| GetNumberOfCurrentPlayers_578080 | H2 | 113 | 113 | 0.1148 | 0.113 | 0.6779 | ok |
| GetNumberOfCurrentPlayers_578080 | H3 | 3 | 111 | não estimável | 1 | 1 | sem_falhas |
| PaginaLoja | H1 | 38 | 76 | 0.3747 | 0.0005731 | 0.008597 | ok |
| PaginaLoja | H2 | 113 | 113 | 0.2666 | 0.002156 | 0.03018 | ok |
| PaginaLoja | H3 | 3 | 111 | não estimável | 1 | 1 | sem_falhas |
| appdetails | H1 | 38 | 76 | 0.2933 | 0.005454 | 0.06544 | ok |
| appdetails | H2 | 113 | 113 | 0.2274 | 0.007722 | 0.08495 | ok |
| appdetails | H3 | 3 | 111 | não estimável | 1 | 1 | sem_falhas |

**Tabela 3 — ICs por dias completos no cenário completo.**

| Serviço | Medida | Estimativa | IC 95% inferior | IC 95% superior | Dias | Situação |
| --- | --- | --- | --- | --- | --- | --- |
| GetServerInfo | Diferença de medianas (ms) | 66.25 | 17.3 | 123.3 | 14 | ok |
| GetServerInfo | Delta de Cliff | 0.3605 | 0.1049 | 0.5703 | 14 | ok |
| GetServerInfo | Rho de Spearman | 0.1708 | -0.07986 | 0.3527 | 14 | ok |
| GetNumberOfCurrentPlayers_730 | Diferença de medianas (ms) | 47.1 | 2.6 | 78.6 | 14 | ok |
| GetNumberOfCurrentPlayers_730 | Delta de Cliff | 0.3109 | 0.03942 | 0.5776 | 14 | ok |
| GetNumberOfCurrentPlayers_730 | Rho de Spearman | 0.1964 | -0.08613 | 0.4859 | 14 | ok |
| GetNumberOfCurrentPlayers_570 | Diferença de medianas (ms) | 41.8 | -7.1 | 90.2 | 14 | ok |
| GetNumberOfCurrentPlayers_570 | Delta de Cliff | 0.2289 | -0.1249 | 0.5123 | 14 | ok |
| GetNumberOfCurrentPlayers_570 | Rho de Spearman | 0.1279 | -0.2299 | 0.4582 | 14 | ok |
| GetNumberOfCurrentPlayers_578080 | Diferença de medianas (ms) | 24.65 | -5.105 | 60.95 | 14 | ok |
| GetNumberOfCurrentPlayers_578080 | Delta de Cliff | 0.2164 | -0.08873 | 0.5193 | 14 | ok |
| GetNumberOfCurrentPlayers_578080 | Rho de Spearman | 0.1148 | -0.2265 | 0.4374 | 14 | ok |
| PaginaLoja | Diferença de medianas (ms) | 50.15 | 17.9 | 81.15 | 14 | ok |
| PaginaLoja | Delta de Cliff | 0.3747 | 0.1448 | 0.6196 | 14 | ok |
| PaginaLoja | Rho de Spearman | 0.2666 | -0.002654 | 0.4999 | 14 | ok |
| appdetails | Diferença de medianas (ms) | 38.1 | 20.4 | 48.7 | 14 | ok |
| appdetails | Delta de Cliff | 0.2933 | 0.1369 | 0.4347 | 14 | ok |
| appdetails | Rho de Spearman | 0.2274 | 0.03239 | 0.3785 | 14 | ok |

No endpoint primário, a diferença de medianas pico menos fora foi 66.25 ms, delta de Cliff 0.3605 e p IID de Holm 0.002634. O IC da diferença foi [17.3, 123.3] ms; o IC de Cliff foi [0.1049, 0.5703]. Esses números descrevem o recorte e as premissas de reamostragem, sem atribuir efeito causal ao uso da plataforma.

H2 apresentou rho 0.1708, p IID de Holm 0.07052 e IC por dias [-0.07986, 0.3527]. O valor-p convencional é limitado pela amostra e pela dependência temporal. O IC e o teste têm referências diferentes; uma divergência entre eles não é resolvida escolhendo o resultado mais favorável.

H3 contou com 3 tentativas do endpoint primário na janela e 111 fora; foram observadas 0 falhas nos serviços. O status é **sem_falhas**, p IID de Fisher 1 e OR não estimável. Sem falhas ou com poucas janelas, p=1 não demonstra ausência de efeito nem disponibilidade contínua. Não se produz IC artificial de OR a partir de uma tabela sem eventos.

**Figura 1 — Latência por hora UTC, mediana e IQR.**

![Latência por hora](../resultados/sprint3/figuras/latencia_por_hora.png)

**Figura 2 — Distribuições no pico e fora do pico.**

![Boxplots por período](../resultados/sprint3/figuras/boxplot_pico_fora.png)

**Figura 3 — Latência e usuários online.**

![Dispersão por serviço](../resultados/sprint3/figuras/dispersao_usuarios_latencia.png)

**Figura 4 — Estimativas e intervalos de efeito por dias.**

![ICs por dias](../resultados/sprint3/figuras/ic_efeitos.png)

## 5. Sensibilidade e robustez

**Tabela 4 — Todos os cenários do endpoint primário.** Os demais serviços estão nas tabelas completas exportadas.

| Cenário | Hipótese | n1 | n2 | Efeito | p IID Holm | Situação |
| --- | --- | --- | --- | --- | --- | --- |
| Completo | H1 | 38 | 76 | 0.3605 | 0.002634 | ok |
| Completo | H2 | 113 | 113 | 0.1708 | 0.07052 | ok |
| Completo | H3 | 3 | 111 | não estimável | 1 | sem_falhas |
| Sem extremos de Tukey | H1 | 38 | 75 | 0.3786 | 0.001564 | ok |
| Sem extremos de Tukey | H2 | 112 | 112 | 0.2011 | 0.03348 | ok |
| Sem extremos de Tukey | H3 | 3 | 111 | não estimável | 1 | sem_falhas |
| Terças UTC | H1 | 2 | 9 | 0.5556 | 0.3579 | ok |
| Terças UTC | H2 | 10 | 10 | 0.2848 | 0.425 | ok |
| Terças UTC | H3 | 1 | 10 | não estimável | 1 | sem_falhas |
| Terças do Pacífico | H1 | 2 | 6 | -0.3333 | 1 | ok |
| Terças do Pacífico | H2 | 7 | 7 | -0.4643 | 1 | ok |
| Terças do Pacífico | H3 | 3 | 5 | não estimável | 1 | sem_falhas |

O quadro de outliers informa limites e horários de cada exclusão de latência. A comparação de decisões IID entre cenários é apenas diagnóstico e não valida o modelo. Recortes de terça com menos de três terças contribuintes mantêm a estimativa descritiva, quando possível, e omitem o IC. Foram observadas 2 terças em UTC e 2 terças no Pacífico; esse número reduzido não sustenta generalização de um padrão semanal de manutenção.

**Sensibilidade do endpoint primário:** a exclusão de 1 extremo(s) levou o p IID de Holm de H2 de 0.07052 para 0.03348, enquanto seu IC por dias no cenário sem extremos foi [-0.02535, 0.3651]. No recorte do Pacífico, Cliff foi -0.3333 e Spearman -0.4643. Essas mudanças de magnitude, sinal ou decisão não devem ser ocultadas escolhendo apenas a versão mais favorável; os recortes pequenos continuam limitados.

## 6. Classificação revisada nas sete categorias

A classificação da [proposta](proposta.md) foi revista à luz da execução da
coleta e das análises. As sete categorias permanecem adequadas, com as
delimitações abaixo. Testar hipóteses e calcular intervalos de confiança não
muda, por si só, o desenho da pesquisa.

| Categoria | Classificação revista | Justificativa a partir do estudo executado |
|---|---|---|
| **1. Natureza/finalidade** | **Aplicada** | O estudo produz informação sobre o acesso externo aos serviços públicos da Steam, útil para planejar novas medições e discutir latência, disponibilidade e impacto. O uso potencial dos resultados não constitui uma intervenção na plataforma. |
| **2. Objetivos** | **Descritiva e correlacional** | A descrição apresenta distribuições de latência, sucesso e cobertura por endpoint e período. H1–H3 investigam diferenças e associações entre horário, utilização, janela candidata e respostas. Não identificam um mecanismo causal. |
| **3. Abordagem dos dados** | **Quantitativa** | São analisados tempos, contagens agregadas, categorias codificadas, proporções, coeficientes e incerteza estatística. Os registros manuais de contexto auxiliam a interpretação, sem constituir uma análise qualitativa sistemática ou transformar o desenho em método misto. |
| **4. Procedimento/ambiente** | **Observacional, com dados de campo** | Os endpoints foram medidos em operação real por requisições externas. Não houve atribuição aleatória de usuários a condições, manipulação da carga da Steam ou intervenção no calendário de manutenção. |
| **5. Dimensão temporal** | **Longitudinal** | O instrumento repete medições ao longo dos dias e conserva seus timestamps. As lacunas e o período limitado restringem a cobertura dos ciclos, mas não tornam a coleta uma observação única transversal. |
| **6. Controle das variáveis** | **Sem controle das variáveis de interesse; protocolo de medição padronizado** | Endpoints, pausa, timeout e formato do CSV são definidos pelo estudo. Carga real, rede, rota, cache, comportamento dos usuários e manutenções não são controlados. A correção do agendamento melhora a instrumentação, sem controlar essas variáveis explicativas. |
| **7. Nível da evidência** | **Correlacional e exploratório** | Comparações e correlações descrevem o recorte observado. Confundimento temporal, seleção das horas medidas e origem única limitam a inferência. O bootstrap por dias é uma análise de incerteza e sensibilidade, sem randomização de tratamentos ou identificação causal. |

### Consequências para as conclusões

O nome da disciplina e o título “experimento em software real” não significam
que esta execução seja um experimento controlado. A unidade de medição é uma
tentativa HTTP de um endpoint em uma hora; os seis serviços não representam
seis réplicas independentes da mesma plataforma.

Uma diferença estável entre cenários, ou um intervalo que não inclua zero,
reforça a descrição de associação sob o método adotado. Não demonstra que o
número de usuários causou a latência, que a manutenção causou uma falha ou que
o resultado se aplica a todos os jogadores e regiões.

Os recortes de terça-feira e a exclusão de valores extremos são análises de
sensibilidade apresentadas junto do cenário completo. Não se escolhe a versão
com menor valor-p para substituir a pergunta inicial. Se os resultados mudam
entre recortes, essa dependência faz parte da conclusão e deve ser reportada.

### Relação com as demais entregas

- O [método de robustez](metodo_robustez_sprint3.md) explicita as condições dos
  intervalos e das comparações.
- Os [conceitos da disciplina](conceitos_disciplina.md) relacionam GQM,
  escalas, validade, SLI/SLO e o uso de indicadores a esse desenho.
- As conclusões numéricas e limitações do recorte são geradas no
  [rascunho do documento](relatorio_rascunho.md), para acompanhar as tabelas e
  figuras da mesma execução.

## 7. Conceitos da disciplina

### 1. GQM: da pergunta à medida

A [proposta](proposta.md) define o objetivo no template de Basili: analisar os
serviços públicos da Steam, para caracterizar seu comportamento, com respeito
à latência e à disponibilidade, do ponto de vista de um usuário externo, no
contexto de medição horária em ambiente real.

O encadeamento **Goal → Questions → Metrics** evita escolher medidas apenas
porque estão disponíveis. Q1 relaciona período e latência; Q2 relaciona uso e
latência; Q3 relaciona a janela candidata e as falhas. Cada questão tem suas
métricas, unidade, hipóteses e restrições de interpretação. A exposição dos
resultados deve conservar esse vínculo, inclusive quando uma questão não é
estimável. O método original é descrito por
[Basili, Caldiera e Rombach](https://www.cs.umd.edu/~basili/publications/technical/T89.pdf).

### 2. Escalas e estatísticas

| Informação | Escala | Aplicação neste laboratório |
|---|---|---|
| Latência em milissegundos | Razão | Medianas, quantis, IQR, diferenças e razões de tempos. Falhas e timeouts não são respostas completas lentas. |
| Contagem de usuários online | Razão, discreta | Associação de postos com a latência, mantendo os pares observados e sem substituir faltantes por zero. |
| Endpoint, status HTTP, sucesso/falha e período | Nominal | Frequências, proporções e estratificação. A média dos códigos HTTP não tem interpretação como qualidade. |
| Timestamp | Intervalar | Ordenação e diferenças entre instantes. Hora do dia é circular: a média aritmética de 23h e 1h não representa o horário central. |
| Disponibilidade observada | Proporção derivada | Sucessos divididos pelas tentativas classificáveis, com numerador, denominador, período e endpoint explícitos. |

A existência de números em uma coluna não implica escala de razão. O código
HTTP identifica uma categoria; o valor de latência tem unidade e zero físico.
Essa diferença explica por que H1/H2 operam sobre postos e H3 sobre contagens
em uma tabela de contingência. A [justificativa dos testes](metodo_analise_sprint2.md)
também considera assimetria, empates, tamanho da amostra e independência.

### 3. Ameaças à validade

| Dimensão | Exemplo no estudo | Tratamento e limite |
|---|---|---|
| **Conclusão** | Dependência entre horas, poucos dias/janelas e comparações múltiplas. | Bootstrap por dias, cenários de sensibilidade e Holm nas famílias planejadas. Nenhum desses procedimentos prova que a referência inferencial é correta com poucos blocos. |
| **Construto** | Latência de uma requisição HTTP usada como indicador da experiência de acesso. | Delimitar endpoints e origem. Não interpretar essa latência como ping, desempenho dentro de partidas ou experiência completa do cliente Steam. |
| **Interna** | Omissões do agendador e mudança do instrumento ao longo do período. | Preservar timestamps reais, reportar cobertura e registrar a mudança. Padronização não remove confundimento entre fases, uso e horário. |
| **Externa** | Uma origem de medição, poucos serviços e um período curto. | Restringir a generalização ao recorte observado. Não atribuir à experiência de usuários no Brasil os tempos de um runner remoto sem medição comparável. |

As ameaças da Pessoa A estão detalhadas em
[conclusão e construto](ameacas_conclusao_construto.md); as da Pessoa B, em
[validade interna e externa](ameacas_interna_externa.md). O
[método da Sprint 3](metodo_robustez_sprint3.md) complementa as mitigações, sem
eliminar a necessidade de discutir o que o desenho não permite afirmar.

### 4. SLI e SLO

Um **SLI** é uma medida operacional de um aspecto do serviço. Um **SLO** é um
objetivo estabelecido para esse indicador, com condições e janela de avaliação.
As definições e a importância de especificar a medição aparecem no capítulo
[Service Level Objectives, do Google SRE](https://sre.google/sre-book/service-level-objectives/).

Neste trabalho, a fração de sucessos das tentativas observadas é um **SLI
externo de disponibilidade amostrada**:

\[
SLI_{obs}=\frac{\text{sucessos observados}}{\text{tentativas classificáveis observadas}}.
\]

A distribuição da latência de sucesso constitui outro indicador externo,
reportado por mediana e quantis. Não se adotou nem verificou um SLO contratual
da Valve. Uma meta como “95% das requisições deste endpoint abaixo de 500 ms
em uma semana” seria **um exemplo hipotético de SLO do projeto**, não uma
promessa da Steam ou uma meta deduzida dos resultados.

Cobertura da coleta e disponibilidade são medidas diferentes. Horas sem
medição não entram como sucesso ou falha. Mesmo todas as tentativas observadas
sendo bem-sucedidas, o instrumento pode ter perdido interrupções entre duas
coletas. O SLI amostrado não demonstra uptime global contínuo.

### 5. Lei de Goodhart e triangulação

A ideia de Goodhart alerta que a relação entre um indicador e o fenômeno pode
se deteriorar quando o indicador passa a ser usado como alvo de controle.
O próprio autor discute esse princípio em
[Goodhart (2006)](https://doi.org/10.1111/j.1468-5965.2006.00661.x).

Aplicado como **risco conceitual**, um status publicado poderia priorizar uma
definição estreita de incidente e deixar de representar parte da experiência
dos usuários. Isso motiva comparar fontes com mecanismos distintos; não é
evidência de que a Valve manipulou indicadores ou subnotificou eventos neste
período. Diferenças de escopo, atraso e critérios também podem explicar uma
divergência entre fontes.

O estudo possui medições externas e um
[registro manual do Downdetector](../dados/downdetector_manual.csv). Relatos
dependem de quem percebe e comunica o problema e da visibilidade mantida pela
plataforma. Contagens de usuários de `ValveStats` são contexto de utilização;
não são uma página oficial de saúde dos endpoints. Não foi produzido um
histórico contínuo de status oficial que permita confrontar cada incidente.

Os registros manuais de 03/12/2026 incluem uma consulta descrita como sem picos
e um relato retrospectivo sobre 24/11, sem horário preciso nem quantidade de
relatos. Uma consulta retrospectiva e uma página com visibilidade limitada
não comprovam ausência de incidentes em todos os dias de 19/11 a 02/12.
Da mesma forma, um comentário sobre atualização não comprova indisponibilidade
dos endpoints medidos. Essa evidência serve de contexto, sem criar falhas
artificiais ou entrar como observação nos testes.

### 6. Evidência e comunicação do resultado

Holm trata a multiplicidade das famílias planejadas, enquanto os intervalos
bootstrap descrevem a incerteza das medidas sob a reamostragem escolhida.
Um intervalo pontual de 95% não é simultâneo entre todos os serviços e cenários,
nem a inversão automática de um teste unilateral ajustado por Holm. Portanto,
um IC que exclua zero e um valor-p ajustado que não rejeite a hipótese podem
coexistir sem inconsistência.

Significância, magnitude e relevância prática devem ser discutidas em conjunto.
As premissas da estimativa de impacto da Pessoa B precisam acompanhar seus
números; medir uma diferença HTTP não comprova que cada usuário a percebeu ou
que a espera somada foi efetivamente vivenciada por toda a plataforma.

Fontes eletrônicas verificadas em **03/12/2026**. Os resultados numéricos do
recorte estão no [rascunho gerado](relatorio_rascunho.md).

## 8. Ameaças à validade e limitações

**Conclusão:** poucos dias/blocos, lacunas, autocorrelação, caudas/extremos e famílias de testes. O bootstrap por dias preserva dependência intradia, mas depende de premissas entre dias e não elimina tendência, sazonalidade ou a mudança de instrumento. **Construto:** latência HTTP externa não mede latência dentro das partidas; disponibilidade entre tentativas não mede uptime; a janela candidata não comprova manutenção real. **Interna:** rede, runner, horários e eventos externos podem confundir associações. **Externa:** os resultados se restringem à origem, serviços e período medidos; não representam todos os jogadores ou regiões.

O registro manual do Downdetector contém uma consulta retrospectiva e um relato sem horário/contagem de relatos. Uma página atual e comentários disponíveis não verificam ausência de incidentes em todas as duas semanas. É uma fonte de contexto e viés de relato, sem cobertura equivalente à medição e sem substituir os testes. Ausência de registro não é ausência de incidente. Falhas simultâneas de serviços, se ocorrerem, exigem investigação; não são automaticamente atribuídas ao runner nem excluídas pelo resultado.

Os testes rejeitam ou não hipóteses sob referências estatísticas, não explicam causas. A análise de poder da Sprint 1 foi prospectiva e sintética; o recorte com lacunas não herda sua garantia de detecção. A origem externa, a mudança de agendamento, o período curto e dias parcialmente observados precisam acompanhar qualquer comparação com o impacto estimado pela Pessoa B.

## 9. Conclusões e continuidade

A resposta sustentada é observacional: no recorte, a diferença de medianas no endpoint primário foi 66.25 ms e o delta de Cliff foi 0.3605. A associação usuários/latência foi 0.1708 por Spearman. As sensibilidades e os ICs acima delimitam a estabilidade dessas estimativas; os valores-p IID não se tornam confirmatórios pela aplicação de bootstrap ou de Holm. H3 permanece limitada pela ausência de eventos e pelo pequeno número de janelas, não permitindo concluir equivalência ou disponibilidade global perfeita.

A coleta e o Kanban reaproveitam o Lab01; disponibilidade e recuperação remetem ao Lab03; simulação de poder, testes e dashboard reaproveitam o Lab04. O impacto e a apresentação ficam com a Pessoa B e devem ser revisados com este mesmo recorte, sem tratar suposições de sessões/requisições como contagens observadas ou declarar perceptibilidade humana a partir de dezenas de milissegundos isolados.

Para entrega final, a dupla deve revisar o texto e a apresentação, conferir suas identificações e o formato exigido, ensaiar ambas as partes e manter todas as conclusões ligadas às premissas e limitações. Este é o rascunho solicitado na Sprint 3, não uma declaração de validação causal do estudo.

## Artefatos, rastreabilidade e referências

Na pasta LABORATORIO 05: `.venv/bin/python -m analise.gerar_tabelas`. O comando gera novamente todos os números deste documento a partir do CSV, sem ler resultados antigos como fonte.

[Tabelas exportadas](../resultados/sprint3/tabelas/README.md) · [Hipóteses de robustez](../resultados/sprint3/robustez/hipoteses.csv) · [Intervalos e réplicas](../resultados/sprint3/robustez/intervalos.csv) · [Outliers](../resultados/sprint3/robustez/outliers.csv)

[Método da robustez](metodo_robustez_sprint3.md) · [Método e referências dos testes](metodo_analise_sprint2.md) · [Ameaças de conclusão/construto](ameacas_conclusao_construto.md) · [Ameaças interna/externa](ameacas_interna_externa.md) · [Impacto da Pessoa B](impacto.md).
