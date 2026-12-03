# Lab05 — Método de robustez da Sprint 3

**Pessoa A — Método e Análise · 03/12/2026**

Esta etapa repete as análises em cenários declarados e acrescenta intervalos
bootstrap para as magnitudes de H1/H2. A preparação, as hipóteses e os testes
da [Sprint 2](metodo_analise_sprint2.md) são preservados. As conclusões continuam
observacionais e exploratórias; reamostragem não transforma o desenho em
experimento controlado.

## 1. Fonte, recorte e unidade

O recorte padrão termina antes de **03/12/2026 00:00:00 UTC**: o limite final
é exclusivo. Ele acompanha o corte usado pela Pessoa B e a referência
`dados-v1.0`. A execução registra a origem e seu hash; a correspondência com
a versão congelada deve ser conferida pelo manifesto, não presumida a partir
do nome de um arquivo.

Mantém-se a primeira tentativa de cada endpoint em cada hora de calendário
UTC, sem preferir sucesso ou menor latência. `ValveStats` e nomes não
configurados ficam fora das estatísticas dos serviços. Ausências e tentativas
não classificáveis continuam separadas; não há interpolação de horas.
Todos os endpoints são analisados individualmente.

## 2. Cenários de sensibilidade

| Cenário | Seleção | Pergunta de sensibilidade |
|---|---|---|
| `completo` | Todas as tentativas selecionadas no recorte. | Qual é a descrição de referência com os extremos válidos preservados? |
| `sem_outliers` | Limites de Tukey de 1,5 IQR calculados por endpoint sobre as latências de sucesso válidas do recorte completo. Observações abaixo de Q1 − 1,5 IQR ou acima de Q3 + 1,5 IQR deixam de entrar em H1/H2 e seus ICs. | A descrição de latência/associação depende dos valores extremos? |
| `tercas_utc` | Tentativas cuja data UTC cai em terça-feira. | O comportamento descrito nas terças UTC difere do cenário completo? |
| `tercas_pacifico` | Tentativas cuja data em `America/Los_Angeles` cai em terça-feira. | A descrição muda ao preservar a terça no fuso da janela candidata, que pode atravessar a meia-noite UTC? |

Os limites de outliers não são recalculados separadamente para pico e fora do
pico, nem escolhidos após comparar valores-p. O CSV bruto permanece intacto.
São necessárias ao menos quatro latências válidas por endpoint para calcular
esse diagnóstico; a insuficiência é registrada sem inventar limites.
A observação marcada como outlier continua uma tentativa válida para a análise
de **falha/sucesso de H3**. Remover respostas lentas desse denominador poderia
alterar artificialmente a disponibilidade; somente sua utilização na análise
de latência e nos pares de H2 é suspensa nesse cenário.

O recorte de todas as terças não equivale ao recorte da janela candidata de
manutenção. H3 ainda compara as horas dentro e fora da janela definida na
proposta. Ambos os cenários de terça são apresentados, sem escolher o fuso
que produza a maior diferença.

## 3. Intervalos bootstrap por dias inteiros

Para cada endpoint/cenário, são estimados intervalos bilaterais de **95%** para:

- Diferença das medianas de latência, pico menos fora, em milissegundos.
- Delta de Cliff: positivo quando o pico tende a apresentar maior latência.
- Correlação de Spearman entre `usuarios_online` e latência, em pares completos.

O método é **percentil**, com **10.000 reamostragens e semente 42** por padrão.
Em cada réplica, sorteia-se com reposição o mesmo número de dias observados e
concatena-se todo o conteúdo dos dias escolhidos. Um dia pode aparecer mais de
uma vez. As horas, seus rótulos de período e os pares usuários/latência viajam
juntos; não se sorteiam separadamente grupos ou colunas. As mesmas sequências
de dias são usadas para as três medidas de um endpoint/cenário.

O bloco é a **data UTC** em `completo`, `sem_outliers` e `tercas_utc`. Em
`tercas_pacifico`, o bloco é a **data em America/Los_Angeles**, mantendo a terça
local inteira. Uma terça que atravessa duas datas UTC não passa a contar como
dois episódios independentes nessa sensibilidade.

Os limites correspondem aos percentis 2,5 e 97,5 da distribuição bootstrap
válida. A [documentação do SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html)
descreve o método percentil e a necessidade de preservar correspondências em
estatísticas pareadas. Neste projeto, a unidade sorteada é o dia inteiro,
implementada explicitamente; não é o bootstrap IID de linhas individuais.

### Réplicas inválidas e limites de precisão

Há indicação explícita de número de blocos, réplicas solicitadas, válidas e
inválidas por medida. Uma réplica sem ambos os grupos necessários ou com
Spearman indefinido não recebe um valor artificial. O intervalo é omitido
quando há **menos de três blocos observados** ou **menos de 90% das réplicas
válidas**. Também são exigidos ao menos três dias com dados utilizáveis da
medida; dias somente com falhas permanecem nos blocos observados, mas não criam
latências ou pares válidos. Esses limiares são regras operacionais de cautela, não garantias de
cobertura estatística. Quando há réplicas inválidas e o IC é exibido, ele usa
as válidas e sua condição fica registrada; essa seleção pode limitar sua leitura.
Se o intervalo não tem amplitude, o resultado é identificado como degenerado,
sem interpretar a repetição dos mesmos valores como certeza populacional.

Não se criam dias ou horas para completar o calendário. Dias com poucas
medições continuam incompletos. O estimador é calculado sobre as observações
concatenadas, sem afirmar que todos os dias tiveram o mesmo número de horas.
Poucos dias, fronteiras parciais e cobertura desigual podem produzir intervalos
instáveis. Dois episódios de terça não sustentam o IC deste procedimento,
mesmo que juntos contenham várias linhas de endpoints.

Reamostrar dias preserva a dependência dentro deles, mas assume que os blocos
são unidades aproximadamente representativas para a inferência pretendida.
Dependência entre dias, tendências, sazonalidade e mudança do agendamento não
são automaticamente resolvidas. A orientação do
[NIST sobre autocorrelação](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35c.htm)
reforça a importância de conservar a estrutura temporal; um diagnóstico por
posição no arquivo não deve comprimir uma lacuna em um atraso de uma hora.

## 4. Testes repetidos e leitura conjunta

H1 usa Mann–Whitney unilateral e H2 usa Spearman unilateral; H3 usa Fisher
unilateral. Os valores-p convencionais continuam pressupostos IID e são
marcados como **exploratórios**. O bootstrap acrescenta incerteza às magnitudes;
não fornece um novo valor-p corrigido para autocorrelação.

Em cada cenário, Holm conserva as famílias planejadas: H1–H3 do endpoint
primário e as hipóteses dos demais endpoints na família secundária. Hipóteses
não estimáveis mantêm sua posição no ajuste e continuam ausentes na saída.
Não se escolhe um cenário como teste confirmatório com base no resultado.
Comparações entre cenários são sensibilidades, sem um controle simultâneo de
todos os intervalos e recortes.

Um IC pontual de 95% não é a inversão de um teste unilateral após Holm. Não
rejeitar H0 não demonstra equivalência; repetir uma rejeição em vários recortes
não identifica causalidade. A interpretação deve mostrar direção, magnitude,
incerteza, n de observações, n de dias e mudanças entre cenários.

Para H3, a tabela de contagens continua essencial. Sem falhas em nenhum grupo,
Fisher pode produzir p = 1 e a OR 0/0 permanece indefinida. Reamostrar esses
mesmos sucessos não cria informação sobre falhas não observadas. Portanto,
não se apresenta um IC bootstrap degenerado como prova de disponibilidade
perfeita ou de ausência de efeito de manutenção.

## 5. Reprodução e vínculo com o documento

Na pasta `LABORATORIO 05`, o comando geral é:

```bash
.venv/bin/python -m analise.gerar_tabelas
```

Ele gera as tabelas e figuras em `resultados/sprint3/` e o
[rascunho do documento](relatorio_rascunho.md). A execução isolada da robustez
está disponível em:

```bash
.venv/bin/python -m analise.robustez
```

Sua saída padrão é `resultados/robustez/`. No Windows, substituir
`.venv/bin/python` por `.venv\Scripts\python`. Os parâmetros de reprodução,
versões, hashes e limites usados ficam nos metadados. As opções de diagnóstico
com menos reamostragens devem ser salvas separadamente e não apresentadas como
a execução de 10.000 réplicas.

Fontes eletrônicas verificadas em **03/12/2026**. Os valores atuais devem ser
lidos nas tabelas da mesma execução do documento.
