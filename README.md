# Radier estaqueado no PLAXIS 3D · em desenvolvimento

Monta, calcula e lê o radier com estacas trabalhando juntos: placa apoiada no solo mais estacas *embedded beam*. Mostra
quanto da carga vai para as estacas e quanto vai para o solo sob o radier.

> **Rodou no PLAXIS real** (26/12/2026, PLAXIS 3D 24.02.00.1144): os exemplos com carga em ponto e com pilar de 0,40 × 0,40 m,
> todos com **solo fictício**, foram montados, calculados e lidos até o fim, com a divisão da carga. **Momentos e cortantes
> junto ao topo das estacas não servem para dimensionar.** O que falta está em "O que ainda não rodou no real".

## Pastas

Deixe as três lado a lado. Este programa usa o código das outras duas, sem copiar:

```
C:\Users\User\estaca               estaca.plaxis3d: solo, material e resistência das estacas
C:\Users\User\radier               radier3d: contorno, placa, cargas, fases e app  
C:\Users\User\radier-estaqueado    este programa
```

Pelo GitHub: `estaca` (ramo `feat/plaxis3d`), `radier` (ramo `feat/radier`) e `plaxis3d-automacao` (página), ao lado desta.
A pasta antiga `estacas` não é mais usada.

## Como usar

1. Dois cliques em **`APP_RADIER_ESTAQUEADO.bat`**. O app abre em `http://127.0.0.1:8791`; deixe a janela preta aberta.
2. A tela só tem radier e estacas. Aba **Radier**: contorno, pilares e a ligação. Aba **Estacas** ou **Coordenadas**: as estacas. Aba
   **Solo**: camadas, com q_s e q_b.
3. Com o PLAXIS 3D Input aberto e o servidor de scripts ativo, use a aba **PLAXIS 3D** e **Rodar no PLAXIS 3D**. O projeto
   aberto no PLAXIS **é fechado**; o app pede confirmação antes.
4. A tela mostra a divisão da carga, a força em cada estaca, a curva carga × recalque e os mapas de recalque e momentos.

Sem o app: arraste o JSON sobre `windows\CONFERIR_CASO_JSON.bat` (só o resumo) ou `windows\RODAR_CASO_JSON.bat`.
`windows\TESTES_SEM_PLAXIS.bat` confere se tudo roda no computador, com um PLAXIS simulado.

A página é a `locacao-fundacoes/index.html` do `plaxis3d-automacao` (por enquanto, no ramo `feat/radier-estaqueado`),
procurada nesta pasta, ao lado dela ou no clone vizinho. No computador vai uma cópia dentro desta pasta.

O programa só se conecta se quem atende na porta for o PLAXIS 3D. O 2D usa a mesma porta padrão (10000), e criar o projeto
novo nele fecharia o que está aberto. Essa conferência vem da pasta `estaca`; sem ela, o programa se recusa a rodar.

A senha do 3D é pedida a cada rodada, ou lida de `PLAXIS_PASSWORD` ou de `windows\senha_plaxis3d.txt` (fora do Git).

O JSON é o contrato v1 do app de locação, com `radiers`, `estacas` e `solo`
(`locacao-fundacoes/CONTRATO.md`, no `plaxis3d-automacao`). Há cinco prontos em `exemplos/`, iguais
exceto pela seção dos pilares e pelo refino; **o solo deles é fictício**.

## O que o programa faz

| Parte | Como |
|---|---|
| Estacas do radier | as que têm o centro dentro do contorno; as de fora não entram no modelo, com aviso |
| Topo da estaca | levado ao plano da placa, mantendo a ponta, até 1 m de diferença; acima disso o caso é recusado |
| Carga | só pelo radier (distribuída e pilares); a carga digitada em cada estaca não é usada, com aviso |
| Seção do pilar | com `a` e `b`, a carga entra distribuída nessa área; sem eles entra em um ponto, com aviso: os picos de momento e cortante crescem com o refino e não servem para dimensionar |
| Refino dos pilares | `refino_pilares`, opcional, vale só nas áreas dos pilares com seção. O elemento pedido ali é fator da malha × diagonal do modelo × refino e precisa ficar bem menor que o lado do pilar; se não ficar, o app avisa e sugere um valor |
| Conferência da carga | antes de calcular, o programa `radier` relê as cargas ativas na fase Carga e para se a soma não for a do caso ou se não conseguir ler (`nomes.conferencia_cargas` em `modelo_info.json`). Com uma pasta `radier` antiga, sem isso, o programa se recusa a rodar |
| Ligação | `ligacao_estacas` do radier: `rigida` (padrão do PLAXIS), `rotulada` ou `livre`; se o PLAXIS recusar a escolhida, para antes de calcular |
| Fases | Initial (K0) → [Escavação] → Estacas → Radier (peso próprio) → Carga |
| Fundo do modelo | pelo menos máx(5 m; 0,5·L) abaixo da ponta |

## Resultados (`resultados\<caso>\`)

- `divisao_carga.csv`: carga nas estacas, no contato e α, na fase Radier e ao longo da fase Carga
- `radier_curva.csv`: carga × recalque do centro, dos vértices e dos pilares (sem o peso próprio)
- `radier_placa.csv`, `radier_resumo.csv`: recalque, momentos e cortantes da placa, como no programa do radier
- `estacas_N.csv` e `estacas_resumo.csv`: força normal, atrito e ponta de cada estaca
- `modelo_info.json` e `extracao_log.json`: cada comando enviado e qual grafia funcionou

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

**Malha mais fina.** O caso do pilar rodou também com refino 0,25 (e17df0e): α 0,661 e recalque máximo de 6,53 mm, quase iguais.
Valores extremos na placa, por distância ao eixo da estaca mais próxima:

| Distância | Nós, 0,5 → 0,25 | M11 mín / máx, 0,5 | M11 mín / máx, 0,25 | M22 mín / máx, 0,5 | M22 mín / máx, 0,25 | Maior cortante, 0,5 → 0,25 |
|---|---|---|---|---|---|---|
| até 0,3 m | 78 → 78 | −166 / +120 | −161 / +108 | −97 / +117 | −95 / +104 | 1.007 → 1.033 |
| 0,3 a 0,5 m | 23 → 48 | −130 / +6 | −129 / 0 | −65 / +2 | −64 / −6 | 101 → 96 |
| 0,5 a 1 m | 143 → 172 | −130 / 0 | −125 / −6 | −62 / −5 | −60 / −10 | 74 → 64 |
| mais de 1 m | 497 → 1.163 | −122 / +1 | −117 / 0 | −66 / +1 | −61 / +1 | 45 → 49 |

Momentos em kNm/m e cortantes em kN/m. A mais de 0,5 m do eixo, os momentos extremos mudaram de 4 a 7 %, e o maior cortante,
14 %. **Até 0,3 m, a comparação não prova que os picos convergem:** o número de nós ali é o mesmo nas duas malhas, ou seja, o
refino não chegou ao trecho do pico. O aviso da tela continua valendo.

## O que ainda não rodou no real

1. Malha mais fina dentro da área dos pilares, onde ficam também os topos das estacas do exemplo, para saber se os picos
   convergem. São dois casos, iguais ao de refino 0,25 no resto: `radier_estaqueado_exemplo_pilar_040_refino_025_pilares_0050_plaxis3d.json`
   (elemento pedido de 0,19 m) e `..._pilares_0035_plaxis3d.json` (0,13 m). Se os picos mudarem pouco de um para o outro, convergem;
   se crescerem, vêm da estaca reagindo em um ponto. Confira que `nos_secao`, em `resultado.json`, passa bem de 9 e cresce.
2. Ligação rotulada ou livre, escavação e interface sob a placa.
3. Mais de um radier, contorno não retangular, estacas de tipos diferentes e estacas fora do eixo dos pilares.

Falta também comparar, no Output, o recalque do topo da estaca com o da placa no mesmo ponto: devem ser iguais.

## Limites

Estacas verticais e circulares; só carga vertical; sem efeito de instalação; o *embedded beam* não representa bem a
ruptura do solo em volta da estaca. O programa não verifica armadura nem punção.

## Referências

- Bentley, PLAXIS 3D 2025.1, *Reference Manual*, "Embedded beams"; *Tutorial 1*, Caso C (radier estaqueado).
- Bentley, KB0110576, *Embedded pile connections in combination with interfaces* (corrigido no PLAXIS 3D 2011.01).
- ISSMGE TC 212 (2013), *Combined Pile-Raft Foundation Guideline* (coeficiente α).
