# Radier estaqueado no PLAXIS 3D · em desenvolvimento

Monta, calcula e lê o radier com estacas trabalhando juntos: placa apoiada no solo mais estacas *embedded beam*. Mostra
quanto da carga vai para as estacas e quanto vai para o solo sob o radier.

> **Rodou no PLAXIS real** (26/12/2026, PLAXIS 3D 24.02.00.1144): carga em ponto, pilar com seção, contorno em L com escavação e as
> três ligações, sempre com **solo fictício**. Os casos foram montados, calculados e lidos até o fim, com a divisão da carga. **Momentos e cortantes
> junto ao topo das estacas não servem para dimensionar.** O que falta está em "O que ainda não rodou no real".

## Pastas

Deixe as três lado a lado. Este programa usa o código das outras duas, sem copiar:

```
C:\Users\User\estaca               estaca.plaxis3d: solo, material e resistência das estacas
C:\Users\User\radier               radier3d: contorno, placa, cargas, fases e app  
C:\Users\User\radier-estaqueado    este programa
```

Pelo GitHub, na `main`: `estaca` e `radier`, ao lado desta, mais a página do `plaxis3d-automacao` (abaixo).
A pasta antiga `estacas` não é mais usada.

## Como usar

Na primeira vez, instale a biblioteca do mapa em PNG: `pip install -r requirements.txt`.

1. Dois cliques em **`APP_RADIER_ESTAQUEADO.bat`**. O app abre em `http://127.0.0.1:8791`; deixe a janela preta aberta.
2. A tela só tem radier e estacas. Aba **Radier**: contorno, pilares e a ligação. Aba **Estacas** ou **Coordenadas**: as estacas. Aba
   **Solo**: camadas, com q_s e q_b.
3. Com o PLAXIS 3D Input aberto e o servidor de scripts ativo, use a aba **PLAXIS 3D** e **Rodar no PLAXIS 3D**. O projeto
   aberto no PLAXIS **é fechado**; o app pede confirmação antes.
4. A tela mostra a divisão da carga, a força em cada estaca, a curva carga × recalque e os mapas de recalque e momentos.

Sem o app: arraste o JSON sobre `windows\CONFERIR_CASO_JSON.bat` (só o resumo) ou `windows\RODAR_CASO_JSON.bat`.
`windows\TESTES_SEM_PLAXIS.bat` confere se tudo roda no computador, com um PLAXIS simulado.

A página é a `locacao-fundacoes/index.html` do `plaxis3d-automacao` (na `main`),
procurada nesta pasta, ao lado dela ou no clone vizinho. No computador vai uma cópia dentro desta pasta.

O programa só se conecta se quem atende na porta for o PLAXIS 3D. O 2D usa a mesma porta padrão (10000), e criar o projeto
novo nele fecharia o que está aberto. Essa conferência vem da pasta `estaca`; sem ela, o programa se recusa a rodar.

A senha do 3D é pedida a cada rodada, ou lida de `PLAXIS_PASSWORD` ou de `windows\senha_plaxis3d.txt` (fora do Git).

O JSON é o contrato v1 do app de locação, com `radiers`, `estacas` e `solo`
(`locacao-fundacoes/CONTRATO.md`, no `plaxis3d-automacao`). Há oito prontos em `exemplos/`, **todos com
solo fictício**: cinco iguais, exceto pela seção dos pilares e pelo refino; `L_escavado` (contorno em L, escavação, dois tipos de
estaca, estacas fora do eixo dos pilares) e `dois_radiers_ligacoes` (um com ligação rotulada e interface, outro com ligação livre); e
`interface_escavado` (interface e escavação).

## O que o programa faz

| Parte | Como |
|---|---|
| Estacas do radier | as que têm o centro dentro do contorno; as de fora não entram no modelo, com aviso |
| Topo da estaca | levado ao plano da placa, mantendo a ponta, até 1 m de diferença; acima disso o caso é recusado |
| Carga | só pelo radier (distribuída e pilares); a carga digitada em cada estaca não é usada, com aviso |
| Seção do pilar | com `a` e `b`, a carga entra distribuída nessa área; sem eles entra em um ponto, com aviso: os picos de momento e cortante crescem com o refino e não servem para dimensionar |
| Refino dos pilares | em branco, é automático: elemento de 1/3 do menor lado de cada pilar com seção, com fator mínimo de 0,035 (dá 0,035 nos exemplos). `refino_pilares` no JSON, ou o campo na tela, fixa outro valor, de 0,03125 (o menor que o PLAXIS aceita) a 1; fora disso o caso é recusado. O elemento pedido é fator da malha × diagonal do modelo × refino; se passar da metade do lado do pilar, o app avisa |
| Conferência da carga | antes de calcular, o programa `radier` relê as cargas ativas na fase Carga e para se a soma não for a do caso ou se não conseguir ler (`nomes.conferencia_cargas` em `modelo_info.json`). Com uma pasta `radier` antiga, sem isso, o programa se recusa a rodar |
| Ligação | `ligacao_estacas` do radier: `rigida` (padrão do PLAXIS), `rotulada` ou `livre`; se o PLAXIS recusar a escolhida, para antes de calcular |
| Fases | Initial (K0) → [Escavação] → Estacas → Radier (peso próprio) → Carga |
| Domínio | automático: folga lateral de máx(1,5·B; 10·D; 5 m), fundo a máx(5 m; 0,5·L; B) abaixo da ponta e a 2·B abaixo do radier, com B = menor largura do maior radier. Campo preenchido na tela vale no lugar do automático, mas o fundo nunca fica a menos de máx(5 m; 0,5·L) da ponta |

## Resultados (`resultados\<caso>\`)

- `divisao_carga.csv`: carga nas estacas, no contato e α, na fase Radier e ao longo da fase Carga
- `radier_curva.csv`: carga × recalque do centro, dos vértices e dos pilares (sem o peso próprio)
- `radier_placa.csv`, `radier_resumo.csv`: recalque, momentos e cortantes da placa, como no programa do radier
- `estacas_N.csv` e `estacas_resumo.csv`: força normal, atrito e ponta de cada estaca
- `modelo_info.json` e `extracao_log.json`: cada comando enviado e qual grafia funcionou

Se o Output do PLAXIS parar de responder durante a leitura, o programa o abre de novo uma vez. O que ainda faltar faz o resultado
sair como **INCOMPLETO** (saída 1), dizendo o que não veio; o projeto calculado fica salvo. Isso só foi testado com PLAXIS simulado.

α = soma das forças no topo das estacas ÷ (carga aplicada + peso aplicado do radier). α = 1: só as estacas carregam; α = 0:
só o solo. O contato é a diferença entre os dois, não uma leitura direta, e inclui a subpressão, se houver.

## Rodadas no PLAXIS real

Todas em 26/12/2026, no PLAXIS 3D 24.02.00.1144, com os casos de `exemplos/` (solo fictício). Servem para conferir o programa,
não para projeto.

1. **Carga em ponto, primeira vez:** calculou, mas a divisão da carga não saiu e o refino foi recusado. No Output, o nome da
   fase vem com o código ("Radier [Phase_2]"), e no modo Mesh a coleção é `Surfaces`, não `Polygons`.
2. **Carga em ponto, corrigido** (2085244, e de novo no 10bedf1, com a conferência da carga): mesmos resultados nas duas vezes.
3. **Pilar de 0,40 × 0,40 m** (10bedf1, `radier` be73dc0, `estaca` e841c71): o PLAXIS aceitou o topo da estaca dentro da área
   do pilar e a soma das cargas gravada em cada pedaço sobreposto.

4. **Pilar de 0,40 × 0,40 m, refino 0,25 e pilares 0,035, de novo** (198f48f, `radier` 2704999, `estaca` 4b0cd58, já com o aviso de
   leitura incompleta): terminou sem erro e com a leitura completa, α 0,658 e recalque máximo de 6,55 mm, como antes.

| Fim da fase Carga | Carga em ponto | Pilar 0,40 × 0,40 m |
|---|---|---|
| Carga ativa conferida (kN) | 8.560 | 8.560 |
| Carga + peso (kN) | 9.942,4 | 9.942,4 |
| Estacas (kN) | 6.719,5 | 6.595,4 |
| Contato (kN) | 3.222,9 | 3.347,0 |
| α | 0,676 | 0,663 |
| Recalque máximo (mm) | 6,46 | 6,50 |
| M11 mín / máx (kNm/m) | −132 / +1 | −166 / +120 |
| Maior cortante, em módulo (kN/m) | 49 | 1.007 |

**Picos no topo das estacas.** Com a seção do pilar, M11 e M22 chegam a +120 e +117 kNm/m no eixo da estaca, e o cortante, a
1.000 kN/m a 0,14 m dele. A partir de uns 0,5 m do eixo (um diâmetro), os valores voltam à faixa do caso com carga em ponto.
Explicação provável, não testada: a estaca reage em um ponto da placa e a carga do pilar está espalhada; com carga em ponto
bem em cima da estaca, as duas se anulam e o pico não aparece. O app avisa isso na tela.

**A partir de que distância os valores servem.** O caso do pilar rodou com quatro malhas: refino 0,5 e 0,25 no radier todo, e 0,25
com refino próprio dos pilares de 0,05 e 0,035 (5fe41a5). O α ficou entre 0,658 e 0,663, e o recalque máximo, entre 6,50 e 6,55 mm.
Os dois primeiros têm `refino_pilares` igual ao refino no JSON, para repetir aquelas malhas agora que o branco é automático.
Valores extremos na placa, por distância ao eixo da estaca mais próxima (momentos em kNm/m, cortante em kN/m):

| Distância | Grandeza | 0,5 | 0,25 | 0,25 + pilares 0,05 | 0,25 + pilares 0,035 |
|---|---|---|---|---|---|
| até 0,3 m | nós | 78 | 78 | 482 | 504 |
| | M11 máx | +120 | +108 | +228 | +214 |
| | maior cortante | 1.007 | 1.033 | 4.758 | 4.794 |
| 0,3 a 0,5 m | M11 mín | −130 | −129 | −136 | −139 |
| | M22 mín | −65 | −64 | −68 | −70 |
| | maior cortante | 101 | 96 | 108 | 124 |
| mais de 0,5 m | M11 mín | −130 | −125 | −124 | −126 |
| | M22 mín | −66 | −61 | −61 | −61 |
| | maior cortante | 74 | 64 | 58 | 61 |

- **Até 0,3 m: não servem.** Ao refinar, o momento dobrou e o cortante quase quintuplicou. As duas malhas mais finas dão valores
  parecidos porque a seção do pilar ficou com os mesmos 69 nós; isso não é convergência. O cortante tem a ordem de grandeza de
  N ÷ (2πr), o de uma força concentrada, que cresce sem limite perto do ponto (interpretação).
- **De 0,3 a 0,5 m:** ainda crescem com o refino.
- **A mais de 0,5 m:** com refino 0,25 ou menor, os extremos de momento mudam até 2 %, e o maior cortante, até 9 %. Com refino 0,5, os
  momentos ficam até 7 % maiores, e o cortante, cerca de 20 %. Ponto a ponto, o cortante perto de 0,5 m ainda difere entre as
  malhas; a diferença some por volta de 1 m.

Esse limite de 0,5 m vale para o exemplo: estaca de 0,50 m bem no centro de um pilar de 0,40 × 0,40 m, placa de 0,80 m. Não foi testado com
outras medidas nem com estaca fora do pilar. Valor estável com a malha também não substitui a verificação de punção e de flexão
nas seções da norma.

**Contorno em L com escavação, e ligações** (fbdf0af, 26/12/2026; `L_escavado` e `dois_radiers_ligacoes`). Os dois terminaram sem erro,
com a carga conferida e a leitura completa:

| Fim da fase Carga | L escavado, 7 estacas, rígida | R1: rotulada, com interface | R2: livre |
|---|---|---|---|
| Carga + peso (kN) | 11.740,0 | 4.249,6 | 4.249,6 |
| Estacas, no topo (kN) | 7.141,6 | 3.233,1 | −0,2 |
| α | 0,608 | 0,761 | 0,000 |
| Recalque máximo (mm) | 7,81 | 4,47 | 10,71 |
| Placa menos topo da estaca, no mesmo ponto (mm) | 0,0000 | 0,0000 | 7,9 a 8,1 |

- **Ligação:** a placa e o topo da estaca descem juntos na rígida e na rotulada, e se separam na livre, como deve ser.
- **Ligação livre:** α sai zero porque é medido no topo. As estacas trabalham assim mesmo: o solo passa carga pelo fuste, e a força
  normal chegou a 320 kN perto de z = −8 m. O app avisa e mostra esse valor.
- **Pressão na interface: não use como contato total.** Somada na área do radier, ela não dá a carga que falta às estacas. A diferença
  aparece no cortante da placa na borda, que deveria ser zero numa borda livre (kN):

| Caso | Interface | Borda (Q13, Q23) | Soma | Esperado |
|---|---|---|---|---|
| `dois_radiers_ligacoes`, R1 | 1.572 | 614 | 2.186 | 2.104 (contato 1.017 + solo sobre o radier 1.088) |
| `interface_escavado` (784b398: α 0,763, 4,41 mm) | 724 | 605 | 1.329 | 1.212 (só o contato) |

  **Causa confirmada** (caso de teste da 432cd38, com o `radier` c24f3fb): na borda da interface não há par de nós. O deslocamento relativo ali é
  zero, a tensão fica no valor inicial e a força passa direto da placa ao solo. Com a interface 1 m além da borda, a pressão dentro do
  contorno soma 948 kN, e a parte que os nós da borda levam aos elementos de fora, 227 kN: 1.175 kN, contra 1.168 esperados
  (+0,6 %). O radier sem estacas também fecha (−0,6 %). Somar só dentro do contorno ainda deixa de fora 19 % aqui e 10 % lá.
  A folga era só do teste e saiu do código: não evita essa falta. Com ela, α foi de 0,763 para 0,772, e o recalque máximo, de 4,41 para 4,45 mm. O contato total continua vindo da diferença entre a
  carga e as estacas, e α não usa essa pressão.

**Pela tela** (cc875a6, `interface_escavado`): terminou, mas com recalque de 4,21 mm, contra 4,41 mm pela linha de comando. A página mandava
o domínio automático dela (19 m de profundidade) como se a pessoa o tivesse escolhido, e o programa deixava de usar 21 m. Corrigido: o
que fica em "auto" é calculado aqui, igual nos dois caminhos. Repetido pela tela no real em 02/01/2027 (8fb5cfd, `radier` 0cd63e2,
`estaca` 669bae4): 21 m, 4,41 mm, 3.907,7 kN nas estacas e α 0,763, iguais aos da linha de comando.

## O que ainda não rodou no real

1. Outras medidas de estaca, pilar e placa, para saber se o limite de 0,5 m acompanha o diâmetro da estaca ou a espessura da placa.

## Limites

Estacas verticais e circulares; só carga vertical; sem efeito de instalação; o *embedded beam* não representa bem a
ruptura do solo em volta da estaca. O programa não verifica armadura nem punção.

## Referências

- Bentley, PLAXIS 3D 2025.1, *Reference Manual*, "Embedded beams"; *Tutorial 1*, Caso C (radier estaqueado).
- Bentley, KB0110576, *Embedded pile connections in combination with interfaces* (corrigido no PLAXIS 3D 2011.01).
- ISSMGE TC 212 (2013), *Combined Pile-Raft Foundation Guideline* (coeficiente α).
