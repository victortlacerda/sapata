# Como o GEO5 Spread Footing calcula e como o programa o opera

## Caminho
Sheeting Check importa o XML (solos, camadas e configuração Brasil) e copia os dados; o Spread Footing cola em projeto novo. O
nível d'água não vem na cópia. Depois o programa preenche Foundation, Geometry, Material, GWT + subsoil, Footing bottom e
Load - LC, abre Bearing cap., Settlement e Dimensioning e salva o relatório em texto.

## Regras observadas nos relatórios (GEO5 2024, configuração Brasil)
- **Cargas:** aplicadas no topo da sapata. V·ex = −My + Hx·t + N·px; V·ey = Mx + Hy·t + N·py, com t = altura total. O sinal de ey sai trocado no relatório.
- **Solo equivalente:** superfície de Prandtl com a largura **total** da base, não a efetiva; φ e c ponderados pelo comprimento, γ pela área.
- **Sapata corrida:** entra na capacidade de carga e no recalque com o comprimento informado; κ1 da corrida.
- **Base circular:** quadrado de mesma área, tanto na área efetiva (lado − 2e; lado) quanto no recalque. O GEO5 não dimensiona a armadura dela.
- **Earth resistance:** pressão na altura t do bloco da base (sem o degrau) vezes a menor dimensão da base. As opções "1/3 e 2/3" usam na conta os pesos 0,3 e 0,7.
- **Recalque:** Boussinesq com a tensão de contato linear menos a geostática; ponto característico a 0,37 da dimensão.
- **Rigidez da sapata no recalque (k):** a ajuda diz que Edef é a média até a zona de influência, mas o GEO5 2024 usa o da **primeira camada do perfil**, mesmo que a base esteja em outra camada
  (casos ZA e ZB em `testes/geo5`). O módulo do concreto é o Eci (5600 √fck). O programa usa a média e o Ecs; quando a sapata sai rígida num e flexível no outro, a comparação é refeita pela regra do GEO5 e a memória avisa.
- **Momento na sapata:** seção na face do pilar. A tensão é a de contato vezes (V − G)/V: o peso da terra não é descontado. O trapézio de tensões do balanço
  é tomado sempre com o valor maior na ponta, mesmo no lado em que ele fica junto ao pilar.
- **Degrau e chanfro:** a seção fica na borda do degrau, com a altura só da base, e a punção usa essa borda como se fosse o pilar.
  No degrau circular o braço da flexão vai até a face do pilar. O programa verifica também a face do pilar com a altura total.
- **Punção:** NBR 6118, com o momento resultante no pilar (sem H·t), K e Wp na direção da excentricidade, d médio e ρ = As das barras em x / (h · (x + y)/2). O programa dimensiona com a menor taxa das duas direções.
  Quando o contorno passa da borda, esse lado some, os dois cantos dele ficam retos e as linhas vizinhas vão até a borda.
- **Corrida, cisalhamento:** duas linhas de 1 m, K pela relação cx/1 m e Wp = cx + 2a.
- **Settings > Edit:** o programa abre a janela só quando método, zona de influência, γc, excentricidade ou FS diferem da configuração Brasil. Vesic é o item 10 da lista.
- **γf:** o GEO5 usa a carga Design como digitada. O programa aplica o γf informado e compara os esforços sem ele.

## Uso do GEO5 por vários programas
`sapata/geo5/trava.py` cria `geo5_testes/GEO5_EM_USO.lock`; quem não consegue criar espera a vez.
