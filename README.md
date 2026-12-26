# Sapata (GEO5 Spread Footing)

Cálculo de sapata em solo com parâmetros de resistência: capacidade de carga, deslizamento, excentricidade, recalque, rotação,
armadura e punção. O programa calcula por conta própria, repete o caso no GEO5 2024 (módulo Spread Footing), compara os dois e
escreve a memória de cálculo em PDF e Word, no estilo ABNT.

## Como usar

1. Abra `PROGRAMA_GEO5.bat`. A interface abre no navegador.
2. Escolha o tipo de sapata, digite as medidas (no formulário ou nas cotas verdes do desenho), o solo e as cargas.
3. Em **Dimensionar**, informe as faixas de medidas para ver as sapatas de menor volume que atendem a tudo.
4. Em **Calcular**, gere a memória, com ou sem a conferência no GEO5.

Durante a conferência o programa usa a tela do GEO5. Não mexa no mouse nem no teclado até ela terminar.

Pela linha de comando:

    python programa_geo5.py --caso exemplos/sapata_centrada.json
    python programa_geo5.py --caso exemplos/sapata_centrada.json --sem-geo5

## Tipos de sapata

Os dez do GEO5: centrada, excêntrica, corrida, com degrau (centrada e excêntrica), circular, circular com degrau, chanfrada
(centrada e excêntrica) e com degrau circular. Os campos têm os nomes do GEO5 (ax, bx, ay, by, avx, avy, bvx, bvy, t, tv).

## Conferência

`python testes/testar.py` roda as conferências. Vinte e dois relatórios reais do GEO5, com os dez tipos de sapata, estão em `testes/geo5`, e o cálculo próprio tem de
bater com todos: tolerância de 2 %, com 3 % na capacidade de carga e na rotação e 4 % na zona de influência.

As regras de cálculo e o que o GEO5 faz em cada uma estão em `GEO5.md`.

## Sapatas no PLAXIS 3D (em desenvolvimento)

`PROGRAMA_PLAXIS3D.bat` abre outro programa, independente do GEO5: loca várias sapatas em planta, monta, calcula e lê os
resultados no PLAXIS 3D 2024.2. Ainda só foi testado com o PLAXIS simulado. Veja `PLAXIS3D.md`.
