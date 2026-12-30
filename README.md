# Calcula Área

Programa para dimensionamento dos elementos de coleta de Sistemas Prediais de Aproveitamento de Águas Pluviais (SPAAP) em residências unifamiliares, conforme a ABNT NBR 10844:1989.

**Usar agora:** https://renatalimabarros.github.io/calcula-area/

---

## O que faz

O programa dimensiona a **etapa de coleta** de um SPAAP: calhas, condutores verticais e condutores horizontais. O usuário descreve a cobertura plano a plano, informando área em projeção horizontal, inclinação e material, monta a rede de condução associando cada elemento às superfícies que o alimentam, e obtém as vazões de projeto acumuladas e os diâmetros resultantes.

A delimitação é deliberada. O dimensionamento de um SPAAP organiza-se em três etapas normativas: coleta (NBR 10844), armazenamento (NBR 15527) e distribuição (NBR 5626). É na coleta, e apenas nela, que a geometria da cobertura determina diretamente o porte dos componentes, razão pela qual o programa se concentra nessa etapa e nas variáveis que o arquiteto define nas fases iniciais do projeto.

## Base de cálculo

**Intensidade pluviométrica.** Para Goiânia, `i = 903,0 · T^0,1970 / (t + 13,8)^0,7682`. Com T = 25 anos e t = 5 min resulta 178,76 mm/h. Há também equação genérica de quatro parâmetros para outras localidades e entrada manual da intensidade.

**Vazão de projeto.** `Q = i · A / 60`, conforme o item 5.3.1. O programa permite ativar o coeficiente de escoamento, passando a `Q = i · A · C / 60`, opção que deve ser declarada quando adotada.

**Chuva inclinada.** `f = cos |α ∓ β| / (cos α · cos β)`, avaliada nos dois sentidos para cada ângulo ativo (item 5.1.5). Adota-se o caso mais desfavorável por plano.

**Calhas.** Manning-Strickler, seção retangular, busca iterativa da menor largura que atende à vazão acumulada.

**Condutores verticais.** A NBR 10844 não tabela capacidades de condutores verticais: o item 5.6.4 remete aos ábacos da Figura 3, lidos a partir da vazão, da altura da lâmina na calha e do comprimento do condutor. Nas vazões correntes em residências unifamiliares a vertical de Q não intercepta as curvas de H e L, e prevalece o diâmetro interno mínimo de 70 mm do item 5.6.3, atendido pelo DN 75. Acima de 1.000 L/min o programa sinaliza consulta ao ábaco.

**Condutores horizontais.** Manning com lâmina a dois terços do diâmetro, conforme o item 5.7.2: `D = [Q · n / (0,2443 · S^0,5)]^(3/8)`. A formulação reproduz a Tabela 4 da norma com desvio máximo de 0,9% nos oito diâmetros tabelados.

## Hipóteses declaradas

- As calhas são dimensionadas com seção plena, sem borda livre.
- Não se aplica o coeficiente de majoração da Tabela 1 para saída a menos de 4 m de mudança de direção.
- O fator de captação em fachadas, `f = sen α`, é simplificação assumida, sem respaldo normativo direto.
- A Tabela 5 da NBR 10844 indica 192 mm/h para Goiânia com T = 25 anos, contra 178,76 mm/h da equação IDF local adotada.

## Como usar

A página roda inteiramente no navegador. Não há servidor, cadastro nem envio de dados: o que é digitado fica apenas no navegador do usuário.

1. Ajuste os parâmetros de chuva e de condução no painel à esquerda.
2. Lance os planos de cobertura, um por linha, com área em projeção horizontal.
3. Lance os elementos de condução e associe a cada um as fontes que o alimentam, com o percentual de contribuição.
4. Copie os resultados para planilha ou copie o memorial de cálculo.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `index.html` | Versão web, autocontida, sem dependências externas além das fontes |
| `calcula_area.py` | Versão desktop em Python 3, interface em tkinter, exportação em planilha |

A versão em Python usa `tkinter`, `pandas`, `openpyxl` e `math`, e é executada diretamente pelo interpretador.

## Como citar

BARROS, R. L. **Calcula Área**: programa para dimensionamento dos elementos de coleta de sistemas prediais de aproveitamento de águas pluviais. Versão 1.0.0. Goiânia: Universidade Federal de Goiás, 2026. Disponível em: https://renatalimabarros.github.io/calcula-area/

## Autoria

Renata Lima Barros, arquiteta e urbanista, doutoranda em Engenharia Civil na Escola de Engenharia Civil e Ambiental da Universidade Federal de Goiás. O programa constitui produto técnico-científico da tese sobre a influência das decisões arquitetônicas no desempenho dos Sistemas Prediais de Aproveitamento de Águas Pluviais em residências unifamiliares de Goiânia.

Orientação: Prof. Marcus André Siqueira Campos. Coorientação: Prof. Ricardo Prado Abreu Reis.

## Licença

MIT. Ver [LICENSE](LICENSE).

