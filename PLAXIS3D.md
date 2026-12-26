# Sapatas no PLAXIS 3D · em desenvolvimento

Monta todas as sapatas da locação num só modelo do PLAXIS 3D 2024.2, calcula e mostra os resultados.
**No PLAXIS 3D real rodou só a sapata isolada** (`sapata_isolada.json`, versão 24.02.00.1144, em 25/12/2026). Os demais casos,
inclusive divisa, associada e corrida, foram testados apenas com um `plxscripting` falso. É independente do programa do GEO5.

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
| Isolada | carga na tabela | carga distribuída em toda a base |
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
- **Armadura** pela NBR 6118 (CA-50, γf = γc = 1,4, γs = 1,15, estribo pelo modelo I), para o maior M e o maior V entre a
  estática e o PLAXIS. O momento da divisa traciona a face de cima. É preliminar: não verifica fissuração, ancoragem,
  torção nem a ligação com os pilares. A armadura das sapatas não é calculada.
- O alívio entra inteiro no pilar interno. Para dimensionar a sapata dele, há quem use só metade do alívio; isso fica a
  critério do projetista.

## O que o modelo faz

| Parte | Como | Situação |
|---|---|---|
| Sapata | placa elástica na cota da base, com os 4 cantos já girados; E = Ecs da NBR 6118:2014, 8.2.8 (αE = 1,0) | uma sapata sem giro, na superfície: rodou no PLAXIS real; várias, giradas ou enterradas: não testado |
| Peso próprio | γ da placa = concreto − solo que ocupa a mesma espessura | recomendação da Bentley |
| Carga | distribuída na placa, vertical, `carga_kN` × fator ÷ área | validado com uma sapata |
| Solo | camadas e modelo constitutivo por camada; o NA vem do borehole | Mohr-Coulomb com 1 camada validado |
| Malha | preset + CoarsenessFactor nas sapatas, conferido no `echo` do servidor; se não pegar, avisa | validado com uma sapata |
| Fases | Initial (K0) → Sapatas (peso próprio) → Carga (zera deslocamentos; passo máximo 1/n) | validado |
| Curva | um ponto no centro de cada sapata, até 20 | validado com um ponto |
| Pilares e paredes | superfície própria dentro da base, com a carga | não testado |
| Viga de equilíbrio | `beam` com `beammat` elástico; M2, M3, Q12 e Q13 na carga de serviço | não testado |
| Placas | X, Y, Z, Uz, M11, M22 nos passos em volta da carga de serviço, com interpolação | rodou no PLAXIS real com uma sapata |

Domínio automático: folga lateral = máx(3 × maior lado, 5 m); fundo = 4 × o maior lado abaixo da sapata mais funda.
Na corrida, o lado que conta é no máximo 1,5 × a largura; na contínua, não há folga nas pontas.

## Resultados

- **Carga alcançada**, em múltiplos da de serviço. Se a fase Carga parar antes do pedido, pode ser ruptura do solo ou
  problema numérico: confira os pontos de plastificação no PLAXIS antes de tratar como fator de segurança.
- **Em serviço**: recalque do centro, giro (plano ajustado aos nós da placa), maior |M11| e |M22| e a maior distorção
  entre duas sapatas (diferença de recalque ÷ distância). Não incluem o peso próprio.
- **Carga a 25 mm e a 10 % de B**, tiradas da curva, com todas as sapatas carregadas ao mesmo tempo.
- **Nos pilares**: recalque sob cada pilar das sapatas de divisa e associadas.
- **Vigas de equilíbrio**: redistribuição, M e V por estática e pelo PLAXIS, e armadura.
- O recalque da curva é comparado com o da placa; se não baterem, o app avisa que a curva pode estar na sapata errada.

Arquivos: `sapatas_curva.csv/.png`, `sapatas_resumo.csv`, `sapatas_pilares.csv`, `sapatas_vigas.csv`, `modelo_info.json` (cada comando e a grafia que funcionou) e
`extracao_log.json`.

## Limitações

Só carga vertical (sem momento nem carga horizontal nos pilares); a escavação não é simulada: o solo acima da base fica no
lugar, como reaterro; sem interface entre sapata e solo; estacas de um arquivo misto não entram.

## Rodadas no PLAXIS real

| Caso | Situação |
|---|---|
| `sapata_isolada.json` | rodou em 25/12/2026: todas as fases com LogInfo 0; 9,85 mm a 400 kN e 27,8 mm a 800 kN, sem ruptura |
| `quatro_sapatas.json`: enterradas, uma girada, duas camadas | falta |
| `associada.json`, `divisa_viga.json`, `corrida_trecho.json`, nesta ordem | falta |

Nessa rodada, `activate` da placa e da carga foi recusado com o objeto criado no modo Structures e aceito com o mesmo nome
buscado de novo em `g_i` (opção 2 de `api.ativar`). As demais grafias passaram na primeira opção.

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
- ABNT. *NBR 6118:2014*, item 8.2.8 e dimensionamento à flexão e ao cisalhamento.
- DURLO. Trabalho de conclusão, Unipampa, 2023 (redistribuição com viga de equilíbrio).
