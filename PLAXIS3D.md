# Sapatas no PLAXIS 3D · em desenvolvimento

Monta todas as sapatas da locação num só modelo do PLAXIS 3D 2024.2, calcula e mostra os resultados.
**Ainda não rodou no PLAXIS real**: os testes usam um `plxscripting` falso. É independente do programa do GEO5.

## Como usar

1. Abra `PROGRAMA_PLAXIS3D.bat` e deixe a janela preta aberta. O app abre em `http://127.0.0.1:8790`.
2. Posicione as sapatas (coordenadas, DXF ou clique) e preencha a **Carga** de serviço na tabela.
3. Na aba **Solo**, informe as camadas, o nível d'água e as opções em **Modelo das sapatas**.
4. Na aba **PLAXIS 3D**, digite a senha do servidor de scripts do 3D e clique em **Rodar no PLAXIS 3D**. O projeto
   aberto no PLAXIS é fechado; o app pede confirmação.

Cada rodada fica numa pasta nova em `resultados\plaxis3d\`. Pela linha de comando:

    python programa_plaxis3d.py --caso exemplos/plaxis3d/sapata_isolada.json
    python programa_plaxis3d.py --caso exemplos/plaxis3d/sapata_isolada.json --sem-plaxis3d

A locação aceita só sapatas. Num arquivo com estacas junto, entram as sapatas e o app avisa quantas estacas ficaram de fora.
O formato do JSON é o `locacao-fundacoes/CONTRATO.md` do
[`plaxis3d-automacao`](https://github.com/victortlacerda/plaxis3d-automacao), com o campo opcional `modelo_sapatas`.
Para **uma** sapata com deslocamento prescrito, volume, momento ou carga horizontal, use a pasta `sapata/` de lá.

## O que o modelo faz

| Parte | Como | Situação |
|---|---|---|
| Sapata | placa elástica na cota da base, com os 4 cantos já girados; E = Ecs da NBR 6118:2014, 8.2.8 (αE = 1,0) | uma sapata sem giro, na superfície: validado em `plaxis3d-automacao/sapata`; várias, giradas ou enterradas: não testado |
| Peso próprio | γ da placa = concreto − solo que ocupa a mesma espessura | recomendação da Bentley |
| Carga | distribuída na placa, vertical, `carga_kN` × fator ÷ área | validado com uma sapata |
| Solo | camadas e modelo constitutivo por camada; o NA vem do borehole | Mohr-Coulomb com 1 camada validado |
| Malha | preset + CoarsenessFactor nas sapatas, conferido no `echo` do servidor; se não pegar, avisa | validado com uma sapata |
| Fases | Initial (K0) → Sapatas (peso próprio) → Carga (zera deslocamentos; passo máximo 1/n) | validado |
| Curva | um ponto no centro de cada sapata, até 20 | validado com um ponto |
| Placas | X, Y, Z, Uz, M11, M22 nos passos em volta da carga de serviço, com interpolação | não testado |

Domínio automático: folga lateral = máx(3 × maior lado, 5 m); fundo = 4 × o maior lado abaixo da sapata mais funda.

## Resultados

- **Carga alcançada**, em múltiplos da de serviço. Se a fase Carga parar antes do pedido, pode ser ruptura do solo ou
  problema numérico: confira os pontos de plastificação no PLAXIS antes de tratar como fator de segurança.
- **Em serviço**: recalque do centro, giro (plano ajustado aos nós da placa), maior |M11| e |M22| e a maior distorção
  entre duas sapatas (diferença de recalque ÷ distância). Não incluem o peso próprio.
- **Carga a 25 mm e a 10 % de B**, tiradas da curva, com todas as sapatas carregadas ao mesmo tempo.
- O recalque da curva é comparado com o da placa; se não baterem, o app avisa que a curva pode estar na sapata errada.

Arquivos: `sapatas_curva.csv/.png`, `sapatas_resumo.csv`, `modelo_info.json` (cada comando e a grafia que funcionou) e
`extracao_log.json`.

## Limitações

Só carga vertical centrada (sem momento nem carga horizontal); a escavação não é simulada: o solo acima da base fica no
lugar, como reaterro; sem interface entre sapata e solo; estacas de um arquivo misto não entram.

## Primeira rodada real

1. `exemplos/plaxis3d/sapata_isolada.json`: uma sapata na superfície, uma camada, malha grossa. Só usa receitas validadas,
   fora a leitura das placas.
2. `exemplos/plaxis3d/quatro_sapatas.json`: enterradas, uma girada, duas camadas, quatro curvas.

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

`python testes_plaxis3d/testar.py` faz o fluxo completo com o PLAXIS simulado.

## Referências

- BENTLEY COMMUNITIES. *Considerations for modelling a thick slab as a plate* (peso da placa menos o do solo).
- ABNT. *NBR 6118:2014*, item 8.2.8.
