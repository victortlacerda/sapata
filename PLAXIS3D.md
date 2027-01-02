# Sapatas no PLAXIS 3D · em desenvolvimento

Monta todas as sapatas da locação num só modelo do PLAXIS 3D 2024.2, calcula e mostra os resultados.
**Os cinco exemplos já calcularam até o fim no PLAXIS 3D real** (24.02.00.1144, em 25 e 26/12/2026), com solo fictício.
Os testes automáticos usam um `plxscripting` falso. É independente do programa do GEO5.

## Como usar

1. Abra `PROGRAMA_PLAXIS3D.bat` e deixe a janela preta aberta. O app abre em `http://127.0.0.1:8790`.
2. Posicione as sapatas (coordenadas, DXF ou clique) e preencha a **Carga** de serviço na tabela.
3. Na aba **Solo**, informe as camadas, o nível d'água e as opções em **Modelo das sapatas**.
4. Na aba **PLAXIS 3D**, digite a senha do servidor de scripts do 3D e clique em **Rodar no PLAXIS 3D**. O projeto
   aberto no PLAXIS é fechado; o app pede confirmação.

**Porta.** O PLAXIS 2D e o 3D usam a mesma porta padrão, 10000. Antes de enviar a senha ou qualquer comando, o programa confere
no Windows que programa atende na porta e só segue se for o PLAXIS 3D deste computador. Se for o 2D, outro programa ou um que não dê para
identificar, ele recusa. Com o 2D aberto na 10000, ponha o 3D em outra porta, como 10010, em *Expert > Configure remote
scripting server*, e informe a mesma na aba **PLAXIS 3D** (ou `--porta-plaxis 10010`).

Cada rodada fica numa pasta nova em `resultados\plaxis3d\`. Pela linha de comando:

    python programa_plaxis3d.py --caso exemplos/plaxis3d/sapata_isolada.json
    python programa_plaxis3d.py --caso exemplos/plaxis3d/sapata_isolada.json --sem-plaxis3d

A locação aceita só sapatas. Num arquivo com estacas junto, entram as sapatas e o app avisa quantas estacas ficaram de fora.
O formato do JSON é o `locacao-fundacoes/CONTRATO.md` do
[`plaxis3d-automacao`](https://github.com/victortlacerda/plaxis3d-automacao), com o campo opcional `modelo_sapatas`.
Para **uma** sapata com deslocamento prescrito, volume, momento ou carga horizontal, use a pasta `sapata/` de lá.

## Tipos de sapata

Escolha o tipo ao lado do botão **Sapata**, antes de lançar, ou depois, na tabela e na aba **Sapatas**.

| Tipo | O que informar | Como entra no PLAXIS |
|---|---|---|
| Isolada | carga na tabela e, para ter momentos, a seção do pilar (vale para várias selecionadas de uma vez) | carga na área do pilar; sem a seção, em toda a base |
| De divisa | lado da divisa, folga, pilar e, se houver, a viga de equilíbrio | carga só na área do pilar, na posição real |
| Associada | dois ou mais pilares, cada um com posição, seção e carga. Dá para juntar isoladas já lançadas e centrar a base na resultante | carga na área de cada pilar |
| Corrida | carga em kN/m, largura e desvio da parede. A parede corre ao longo de L | carga na faixa da parede. Com **sapata contínua**, o modelo termina nas pontas do trecho, que funcionam como planos de simetria |

### Viga de equilíbrio

Vai do pilar de divisa ao pilar mais próximo da outra sapata, ou ao centro dela se for isolada. As duas bases precisam
estar na mesma cota.

- **Redistribuição por estática**, só para informar e conferir: com vão l entre pilares e excentricidade e,
  R1 = P1·l/(l − e) na sapata de divisa e alívio ΔP = P1·e/(l − e) no pilar interno.
- **No modelo** entram as cargas originais dos pilares e a viga, como elemento `beam` elástico ligado às placas na cota da
  base. O solo sob ela também ajuda a apoiá-la. A redistribuição sai do cálculo.
- **Armadura** pela NBR 6118:2023 (CA-50, γf = γc = 1,4, γs = 1,15, redutor ηc na flexão com fck acima de 40 MPa, estribo pelo modelo I), para o maior M e o maior V entre a
  estática e o PLAXIS. O momento da divisa traciona a face de cima. É preliminar: não verifica fissuração, ancoragem,
  torção nem a ligação com os pilares. A armadura das sapatas não é calculada.
- O alívio entra inteiro no pilar interno. Para dimensionar a sapata dele, há quem use só metade do alívio; isso fica a
  critério do projetista.

## O que o modelo faz

| Parte | Como | Situação |
|---|---|---|
| Sapata | placa elástica na cota da base, com os 4 cantos já girados; E = Ecs da NBR 6118:2023, 8.2.8 (αE = 1,0) | uma sapata sem giro, na superfície: rodou no PLAXIS real, inclusive várias, giradas e enterradas |
| Peso próprio | γ da placa = concreto − solo que ocupa a mesma espessura | recomendação da Bentley |
| Carga | distribuída na placa, vertical, `carga_kN` × fator ÷ área | validado com uma sapata |
| Solo | camadas e modelo constitutivo por camada; o NA vem do borehole | Mohr-Coulomb com 1 camada validado |
| Malha | preset + CoarsenessFactor nas sapatas, conferido no `echo` do servidor; se não pegar, avisa | validado com uma sapata |
| Fases | Initial (K0) → Sapatas (peso próprio) → Carga (zera deslocamentos; passo máximo 1/n) | validado |
| Curva | um ponto no centro de cada sapata, até 20 | validado com um ponto |
| Pilares e paredes | superfície própria dentro da base, com a carga | rodou no PLAXIS real; o refino próprio dessas áreas ainda não (ver *Malha sob os pilares*) |
| Viga de equilíbrio | `beam` com `beammat` elástico; M2, M3, Q12 e Q13 na carga de serviço | rodou no PLAXIS real |
| Placas | X, Y, Z, Uz, M11, M22 nos passos em volta da carga de serviço, com interpolação | rodou no PLAXIS real com uma sapata |

Domínio automático: folga lateral = máx(3 × maior lado, 5 m); fundo = 4 × o maior lado abaixo da sapata mais funda.
Na corrida, o lado que conta é no máximo 1,5 × a largura; na contínua, não há folga nas pontas.

## Resultados

- **Carga alcançada**, em múltiplos da de serviço. Se a fase Carga parar antes do pedido, pode ser ruptura do solo ou
  problema numérico: confira os pontos de plastificação no PLAXIS antes de tratar como fator de segurança.
- **Em serviço**: recalque do centro, giro (plano ajustado aos nós da placa), maior |M11| e |M22| e a maior distorção
  entre duas sapatas (diferença de recalque ÷ distância). Não incluem o peso próprio.
- **Carga a 25 mm e a 10 % de B**, tiradas da curva, com todas as sapatas carregadas ao mesmo tempo. Se a curva termina antes,
  a tabela mostra "não atingida", com o último recalque e a carga dele. Se o cálculo
  não parou antes, um múltiplo maior da carga pode chegar lá.
- **Nos pilares**: recalque sob cada pilar das sapatas de divisa e associadas.
- **Vigas de equilíbrio**: redistribuição, M e V por estática e pelo PLAXIS, e armadura.
- O recalque da curva é comparado com o da placa; se não baterem, o app avisa que a curva pode estar na sapata errada.

Arquivos: `sapatas_curva.csv/.png`, `sapatas_resumo.csv`, `sapatas_pilares.csv`, `sapatas_vigas.csv`, `sapatas_vigas_esforcos.csv` (V e M ao longo da viga), `modelo_info.json` (cada comando e a grafia que funcionou) e
`extracao_log.json`.

## Limitações

Só carga vertical (sem momento nem carga horizontal nos pilares); a escavação não é simulada: o solo acima da base fica no
lugar, como reaterro; sem interface entre sapata e solo; estacas de um arquivo misto não entram.

## Rodadas no PLAXIS real

Todas as fases terminaram com LogInfo 0 e chegaram à carga máxima pedida.

| Caso | Carga de serviço | Recalque do centro em serviço |
|---|---|---|
| `sapata_isolada.json` | 400 kN | 9,85 mm |
| `quatro_sapatas.json` | 350 a 600 kN cada | 7,4 a 10,6 mm |
| `associada.json` | 1.300 kN | 17,3 mm |
| `divisa_viga.json` | 600 kN na divisa e 1.000 kN na interna | 15,5 e 15,9 mm |
| `corrida_trecho.json` | 180 kN/m | 20,0 mm |

Associada, divisa e corrida são da segunda rodada. Na corrida, a carga a 10 % de B não saiu porque a curva terminou em 119,88 mm, e o
limite é 120 mm.

### Malha sob os pilares

Cada área de pilar ou parede tem refino próprio (`refino_pilares`). Em branco, é automático: elemento de 1/3 do menor lado. O PLAXIS
aceita de 0,03125 a 8; o programa recusa fora de 0,03125 a 1. Nas duas primeiras rodadas esse refino não existia e a malha ali ficou
mínima ("antes"). Maiores |M11| / |M22| em serviço, em kNm/m, no PLAXIS real:

| Caso | Antes | Automático | 0,035 | Nós na área: antes, automático, 0,035 |
|---|---|---|---|---|
| Associada | 138,3 / 126,0 | 140,4 / 131,9 | 143,7 / 137,3 | P1: 9, 65, 101; P2: 9, 101, 163 |
| Divisa, S1 (M11 bruto) | 191,6 / 181,4 | 195,8 / 197,5 | 315,7 / 195,8 | P1: 16, 76, 217 |
| Divisa, S2 (M11 bruto) | 78,0 / 59,0 | 81,8 / 60,4 | 82,5 / 58,8 | |
| Corrida | 6,1 / 27,0 | 5,9 / 26,8 | não rodada | parede: 99, 539, – |

**M11 e M22 já podem ser usados?** Em estudo preliminar, e com estas margens sobre a malha automática:

- **Associada: some 10 %.** Do automático para 0,035 os momentos ainda subiram 2,3 % e 4,1 %. Numa conta independente (placa em
  elementos finitos sobre molas) eles param de crescer com a malha, e com elementos de 0,075 a 0,10 m o M22 ficou de 4 a 10 % abaixo do limite.
- **Corrida: some 10 %.** Só há duas malhas, mas de 99 para 539 nós a mudança foi menor que 5 %, e para baixo.
- **Divisa, S1: some 10 % às médias em faixa**, M11 67,6 e M22 142,6 kNm/m em 1,00 m. O valor num ponto do M11 não serve; o motivo está em
  "Ligação da viga com a placa".
- **Isoladas sem a seção do pilar, como a S2 da divisa: não use para armadura.** A carga entra por igual na base toda e a flexão do pilar não
  aparece: a S2 dá 17 kNm/m, e o balanço de 1,2 m com 174 kPa daria 125.
- **Isolada com a seção do pilar: some 10 %.** Em `isolada_pilar.json` (400 kN, pilar 0,30 × 0,30 m), o PLAXIS real deu 89,7 / 88,9 kNm/m no
  automático (65 nós) e 90,1 / 89,8 com 0,035 (189 nós), com recalque de 9,93 e 9,94 mm. Uma conta independente (placa em elementos
  finitos) deu 89,9 com o solo como semiespaço elástico e 78,9 com o solo como molas. As molas dão pressão quase uniforme; no solo contínuo
  a pressão cresce nas bordas e o momento sobe. Por isso, não confira o PLAXIS com um modelo de molas esperando o mesmo momento.
  Repetido pela tela do app no PLAXIS real em 02/01/2027: 88,7 / 89,7 kNm/m e 9,97 mm. No mesmo teste, **Abrir o PLAXIS 3D** ligou o Input
  na porta 10010 com a senha já configurada, sem digitar.
- **Outro projeto:** a margem vale para estes exemplos. Rode com o automático e com 0,035 e compare; se a diferença passar de 5 %, a
  malha ainda manda no resultado.

A margem cobre só a malha. O solo dos exemplos é fictício, o máximo sai dentro da área do pilar (a norma define a seção de cálculo) e o
programa não calcula a armadura das sapatas.

O recalque da associada foi 17,3, 18,2 e 17,7 mm nas três malhas. Na viga da divisa, M = 318, 325 e 330 kNm e
V = 205, 198 e 201 kN; a armadura usa o V da estática, 464 kN, que não depende da malha.

O tamanho pedido é fator × fator da malha geral × diagonal do modelo, conferido com o `data.mesher3d.log`. Os nós foram contados na
malha gravada pelo PLAXIS (`data.mesh.plxml`). O resultado mostra os nós de cada área e avisa quando há menos de dois elementos no menor lado.

### Ligação da viga com a placa

A viga é uma linha. Ela passa momento para a placa em pontos: na ponta, no eixo do pilar, e onde cruza a borda da sapata. Momento
concentrado num ponto não tem valor limite: quanto mais fina a malha, maior o pico. Na rodada real com 0,035, o M11 da S1 vai a −315,7 num
nó da ponta (+31 no elemento vizinho, no mesmo nó) e a −199 na borda. O da S2 vai a −82,4 na borda.

Cortar um raio em volta não resolve: o M11 cresce ao longo de toda a linha da viga (−140, −167, −199), e o máximo passa a ser o valor na
beira do corte. Por isso, nas sapatas com viga, o |M11| e o |M22| do resumo são **a maior média numa faixa de largura fixa**, procurada em
todas as seções da placa. A largura é a da viga mais a espessura da placa (0,40 + 0,60 = 1,00 m no exemplo), ou seja, 45° a partir da viga até
meia espessura de cada lado. Essa largura é critério deste programa, não de norma. O maior valor num ponto e o lugar dele continuam na
tela, nos avisos e no CSV (`M11_pico_kNm_m`, `M11_pico_x_m`, `M11_pico_y_m`, `faixa_m`).

Conta independente da S1 (placa e viga em elementos finitos, solo como molas), em kNm/m, conforme o tamanho do elemento:

| | 0,15 | 0,075 | 0,05 | 0,0375 | 0,025 m |
|---|---|---|---|---|---|
| M11 num ponto, na ponta da viga | 46 | 82 | 114 | 139 | 182 |
| M11 num ponto, na borda | 189 | 216 | 234 | 247 | 267 |
| **M11, média em 1,00 m** | 68,1 | 68,1 | 67,9 | 67,8 | 67,8 |
| M22 num ponto, sob o pilar | 160 | 173 | 175 | 177 | 180 |
| **M22, média em 1,00 m** | 116,6 | 121,9 | 122,6 | 122,8 | 122,8 |

A média não depende da malha, mas depende da largura escolhida. Com os dados reais da S1:

| Largura da faixa | 0,40 m | 0,70 m | 1,00 m | largura toda |
|---|---|---|---|---|
| M11 | 103,4 | 81,7 | 67,6 | 38,1 |
| M22 | 168,2 | 151,6 | 142,6 | 145,4 |

A armadura calculada com a média vale para aquela faixa. O M22 num ponto sob o pilar (195,8) converge e pode ser usado por quem quiser
ficar do lado mais alto. O momento da viga é dimensionado à parte, e o detalhe da ligação fica com o projetista. A direção de M11 foi conferida
só com sapata sem rotação e viga em x. Se os nós lidos não tiverem a forma esperada, a média não sai e o app avisa.

Confirmado no PLAXIS real em 26/12/2026, rodando pela tela do app (solo fictício). A malha saiu diferente da rodada anterior, e só a média ficou estável:

| S1, refino 0,035 | Malha com 217 nós em P1 | Malha com 205 nós em P1 |
|---|---|---|
| M11, média em 1,00 m | 67,6 | 67,0 |
| M22, média em 1,00 m | 142,6 | 143,6 |
| M11 num ponto | 315,7 | 197,9 |

Os valores da primeira malha estão em `testes_plaxis3d/dados/`.

### Leitura incompleta

Na divisa com 0,035 o PLAXIS calculou até o fim em 127 s, mas o Output parou de responder durante a leitura. O programa insistiu por 772 s
e terminou com "OK", sem placas nem viga e com fator 2,15 no lugar de 3. **Os números dessa rodada não valem.** Agora:

- se o Output cair, o programa abre de novo uma vez e relê a etapa; se cair outra vez, para na hora;
- faltando curva, placas ou esforços da viga, o resultado sai como **INCOMPLETO**, com o que faltou, e a saída do programa é 1;
- resultados antigos com a curva cortada também aparecem como incompletos na tela.

A repetição no PLAXIS real leu tudo, em 234 s. Não sei por que o Output caiu na primeira vez. A queda foi depois provocada no PLAXIS real
(26/12/2026, `isolada_pilar.json`, linha de comando):

- uma queda durante a leitura das curvas: o app reabriu o Output, releu tudo e deu os mesmos números da rodada sem queda, com saída 0;
- cinco quedas seguidas: saída 1, INCOMPLETO, recalque "–" e resumo vazio. O PLAXIS devolveu a porta 0 ao reabrir; o log agora diz isso
  (esse texto foi testado só com PLAXIS simulado).

O que as rodadas mostraram sobre os nomes do PLAXIS:

- **Nome dos pedaços.** No modo Mesh, `Polygon_N` é um grupo de pedaços. O da base é `Polygon_1_1`; o da área do pilar é
  `Polygon_1_Polygon_2_1`, e `Polygon_2_1` não existe. O programa pergunta ao grupo quais são os pedaços.
- **Fase Carga no Output.** O nome vem com sufixo (`Carga [Phase_2]`), que o programa ignora.
- **`activate`** da placa, da viga e das cargas só é aceito com o objeto buscado de novo em `g_i` (opção 2 de `api.ativar`).

### Cortante da viga de equilíbrio

Em `divisa_viga.json`, o PLAXIS deu M = 318 kNm e V = 205 kN; a estática dá 306 kNm e 464 kN. A diferença não indica erro:

- A estática supõe que só a viga leva a carga do pilar até a sapata. No modelo, a placa da sapata trabalha junto, e ela é mais rígida:
  2,4 × 0,6³/12 = 0,043 m⁴, contra 0,024 m⁴ da viga. Parte do cortante passa pela placa e não aparece na viga.
- Fora da sapata a placa acaba, e a viga leva tudo sozinha. Por isso o momento, que é máximo perto dessa borda, quase coincide.
- Uma conta independente (placa e viga em elementos finitos, solo como molas ou semiespaço elástico) deu V de 170 a 190 kN e M de
  260 a 320 kNm. Com a placa mil vezes menos rígida, V na viga subiu para 314 kN.

O diagrama lido na segunda rodada (`sapatas_vigas_esforcos.csv`; s medido do pilar de divisa) confirma isso:

- O maior V está na face do pilar (s = 0,15 m) e o maior M na borda interna da sapata (s = 1,35 m), como na estática.
- Dentro da sapata, o cortante da viga explica só 187 dos 318 kNm. Outros 118 kNm entram em saltos nos nós, passados pela placa, e
  13 kNm já estão na ponta da viga. Fora da sapata não há saltos, e a variação de M é igual à área de V.
- No vão livre, V vai de 33 a 138 kN, enquanto a estática dá 82 kN constantes. São 105 kN de reação do solo sob a viga, que a estática não tem.

A armadura usa o maior M e o maior V em toda a viga: os estribos continuam dimensionados para 464 kN. **Não encurte as barras de cima
pelo diagrama da estática**: no vão, o momento do PLAXIS chega a ser maior (218 contra 169 kNm em s = 2,93 m).

Os solos dos exemplos são inventados, só para teste. Se algo falhar, o motivo fica em `modelo_info.json` e `extracao_log.json`.

## Arquivos

| Do GEO5 | Do PLAXIS 3D |
|---|---|
| `PROGRAMA_GEO5.bat`, `programa_geo5.py` | `PROGRAMA_PLAXIS3D.bat`, `programa_plaxis3d.py` |
| `GEO5.md` | `PLAXIS3D.md` |
| `interface/` | `interface_plaxis3d/` |
| `sapata/geo5/` | `sapata/plaxis3d/` (`base/` é o código comum, copiado do modelador de estacas) |
| `exemplos/` | `exemplos/plaxis3d/` |
| `testes/`, `testes_geo5/` | `testes_plaxis3d/` |
| `resultados/` | `resultados/plaxis3d/` |

## Testes

`python testes_plaxis3d/testar.py` faz o fluxo completo com o PLAXIS simulado, e `python testes_plaxis3d/tipos.py`
confere os quatro tipos, a redistribuição, a armadura e a tela. `python testes_plaxis3d/conexao.py` confere a trava da porta.

## Referências

- BENTLEY COMMUNITIES. *Considerations for modelling a thick slab as a plate* (peso da placa menos o do solo).
- BENTLEY COMMUNITIES. *Fixities and deformation boundary conditions* (simetria nas pontas da corrida contínua).
- BENTLEY SYSTEMS. *PLAXIS 3D Tutorial 02: Excavation in sand* (comandos de `beam` e `beammat`).
- ABNT. *NBR 6118:2023*, item 8.2.8 e dimensionamento à flexão e ao cisalhamento.
- DURLO. Trabalho de conclusão, Unipampa, 2023 (redistribuição com viga de equilíbrio).
