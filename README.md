# Radier estaqueado no PLAXIS 3D · em desenvolvimento

Monta, calcula e lê o radier com estacas trabalhando juntos: placa apoiada no solo mais estacas *embedded beam*. Mostra
quanto da carga vai para as estacas e quanto vai para o solo sob o radier.

> **Rodou uma vez no PLAXIS real** (26/12/2026, PLAXIS 3D 24.02.00.1144): o exemplo, com **solo fictício**, calculou todas as
> fases até o fim. Faltaram o comando de refino da malha sob o radier e a leitura da divisão de carga. Os dois já foram
> corrigidos, mas **só testados com PLAXIS simulado**. Falta rodar de novo no real.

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
(`locacao-fundacoes/CONTRATO.md`, no `plaxis3d-automacao`). Há um pronto em `exemplos/`; **o solo dele é fictício**.

## O que o programa faz

| Parte | Como |
|---|---|
| Estacas do radier | as que têm o centro dentro do contorno; as de fora não entram no modelo, com aviso |
| Topo da estaca | levado ao plano da placa, mantendo a ponta, até 1 m de diferença; acima disso o caso é recusado |
| Carga | só pelo radier (distribuída e pilares); a carga digitada em cada estaca não é usada, com aviso |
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

## O que a primeira rodada real mostrou

| Item | PLAXIS 3D 24.02.00.1144 |
|---|---|
| Placa, 6 *embedded beams*, cargas e fases | todos os comandos aceitos; ΣMstage = 1 na fase Carga |
| `Connection` = `Rigid` | aceita |
| `ResultTypes.EmbeddedBeam` com `X`, `Y`, `Z`, `N` e `Tskin` | lidos; o nó mais alto fica no plano da placa |
| Nome da fase no Output | vem com o código, "Radier [Phase_2]"; no Input vem só "Radier". Por isso `divisao_carga.csv` não saiu; corrigido |
| Refino da malha sob o radier | comando recusado: `Polygons` não existe no modo Mesh. Corrigido no programa `radier`, que agora usa `Surfaces` |

Conta feita à parte com as forças lidas: 6.720 kN no topo das estacas ÷ 9.942 kN = α de 0,68. Serve só para conferir o
programa, porque o solo é fictício.

## O que conferir na próxima rodada real

1. `divisao_carga.csv` aparece, com a fase Radier e a fase Carga. No exemplo, o α final deve dar cerca de 0,68:
   o refino pedido nele é 0,5, que segundo o README do `radier` já é o que o PLAXIS usa sozinho sob estruturas.
2. Em `modelo_info.json`, `nomes.refino` lista as faces do radier com o fator antes e depois, sem aviso de refino não
   aplicado. Para refinar mais, use um valor menor que 0,5 no campo **Refino**.
3. Topo da estaca ligado à placa: o recalque do topo e o da placa no mesmo ponto devem ser iguais.
4. `Connection` com ligação rotulada ou livre, se for usar.

## Limites

Estacas verticais e circulares; só carga vertical; sem efeito de instalação; o *embedded beam* não representa bem a
ruptura do solo em volta da estaca. O programa não verifica armadura nem punção.

## Referências

- Bentley, PLAXIS 3D 2025.1, *Reference Manual*, "Embedded beams"; *Tutorial 1*, Caso C (radier estaqueado).
- Bentley, KB0110576, *Embedded pile connections in combination with interfaces* (corrigido no PLAXIS 3D 2011.01).
- ISSMGE TC 212 (2013), *Combined Pile-Raft Foundation Guideline* (coeficiente α).
