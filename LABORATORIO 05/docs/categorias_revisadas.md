# Lab05 — Revisão das sete categorias de pesquisa

**Sprint 3 · Pessoa A — Método e Análise · 03/12/2026**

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

## Consequências para as conclusões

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

## Relação com as demais entregas

- O [método de robustez](metodo_robustez_sprint3.md) explicita as condições dos
  intervalos e das comparações.
- Os [conceitos da disciplina](conceitos_disciplina.md) relacionam GQM,
  escalas, validade, SLI/SLO e o uso de indicadores a esse desenho.
- As conclusões numéricas e limitações do recorte são geradas no
  [rascunho do documento](relatorio_rascunho.md), para acompanhar as tabelas e
  figuras da mesma execução.
