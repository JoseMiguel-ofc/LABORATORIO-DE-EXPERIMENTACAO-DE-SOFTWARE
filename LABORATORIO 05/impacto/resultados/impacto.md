# Estimativa de impacto

Gerado por `python -m impacto.estimativa_impacto`. Não editar à mão.

- Dados: 2026-11-19T19:38:13.180000Z a 2026-12-02T22:17:08.110000Z; SHA256 do CSV `795d71ddc71b5c71…`
- Fórmula: espera extra (h/dia) = Δ (ms) × N × R × S / 3.600.000

## Premissas

| Símbolo | Valor | Origem | Fonte |
|---|---|---|---|
| N | 33.519.532 usuários (mediana no pico) | medido | https://www.valvesoftware.com/en/about/stats (campo users_online), consultado de hora em hora pelo coletor. Referência: pico de 38.143.246 em https://store.steampowered.com/charts/ (acesso 2026-11-19) |
| R | 5 / 20 / 50 | suposição | Suposição dos autores: não há número público. Baixo = abrir o cliente e uma página da loja; alto = navegação ativa na loja e na comunidade. |
| S | 1 / 1 / 2 | suposição | Suposição dos autores: cada usuário online no pico conta como uma sessão; o cenário alto admite que ele volte uma vez. |

## Resultado por endpoint

| Endpoint | n pico / fora | Δ mediano (ms) | IC 95% por dia (ms) | s por usuário (central) | h/dia (central) | faixa h/dia |
|---|---|---|---|---|---|---|
| GetServerInfo | 38 / 76 | 66,2 | [16,7; 127,1] | 1,3 | 12.337 | 777 a 118.343 |
| GetNumberOfCurrentPlayers_730 | 38 / 76 | 47,1 | [1,5; 79,4] | 0,9 | 8.771 | 72 a 73.929 |
| GetNumberOfCurrentPlayers_570 | 38 / 76 | 41,8 | [-8,4; 91,1] | 0,8 | 7.784 | 0 a 84.823 |
| GetNumberOfCurrentPlayers_578080 | 38 / 76 | 24,6 | [-5,4; 63,4] | 0,5 | 4.590 | 0 a 59.032 |
| PaginaLoja | 38 / 76 | 50,1 | [17,6; 81,9] | 1,0 | 9.339 | 819 a 76.258 |
| appdetails | 38 / 76 | 38,1 | [19,9; 48,4] | 0,8 | 7.095 | 926 a 45.065 |

Leitura: quando o IC do Δ inclui zero, a faixa começa em 0 h/dia e não dá para afirmar que o pico causa espera extra naquele endpoint. Δ negativo conta como 0. O IC por dia é mais largo que um bootstrap de horas soltas, porque horas do mesmo dia não são independentes.
