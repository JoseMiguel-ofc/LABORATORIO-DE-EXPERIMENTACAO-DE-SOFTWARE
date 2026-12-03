# Lab05 — Conceitos da disciplina aplicados ao estudo

**Sprint 3 · Pessoa A — Método e Análise · 03/12/2026**

## 1. GQM: da pergunta à medida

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

## 2. Escalas e estatísticas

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

## 3. Ameaças à validade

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

## 4. SLI e SLO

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

## 5. Lei de Goodhart e triangulação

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

## 6. Evidência e comunicação do resultado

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
