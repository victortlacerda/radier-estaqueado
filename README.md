# Radier estaqueado no PLAXIS 3D · em desenvolvimento

Monta, calcula e lê o radier com estacas trabalhando juntos: placa apoiada no solo mais estacas *embedded beam*. Mostra
quanto da carga vai para as estacas e quanto vai para o solo sob o radier.

> **Só testado com PLAXIS simulado.** Ainda não rodou no PLAXIS real.

## Pastas

Deixe as três lado a lado. Este programa usa o código das outras duas, sem copiar:

```
C:\Users\User\estacas              estacas3d: solo, material e resistência das estacas
C:\Users\User\radier               radier3d: contorno, placa, cargas e fases
C:\Users\User\radier-estaqueado    este programa
```

Também funciona com um clone de `plaxis3d-automacao` ao lado, se as pastas `estacas` e `radier` estiverem nele.

## Como usar

1. `windows\TESTES_SEM_PLAXIS.bat` confere se tudo roda no computador.
2. Arraste o JSON do caso sobre `windows\CONFERIR_CASO_JSON.bat`: mostra o resumo e os avisos, sem abrir o PLAXIS.
3. Com o PLAXIS 3D Input aberto e o servidor de scripts ativo (porta 10000), arraste sobre `windows\RODAR_CASO_JSON.bat`.
   Ele **fecha o projeto aberto** no PLAXIS.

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
- `estacas_N.csv` e `estacas_resumo.csv`: força normal, atrito e ponta de cada estaca
- `modelo_info.json` e `extracao_log.json`: cada comando enviado e qual grafia funcionou

α = soma das forças no topo das estacas ÷ (carga aplicada + peso aplicado do radier). α = 1: só as estacas carregam; α = 0:
só o solo. O contato é a diferença entre os dois, não uma leitura direta, e inclui a subpressão, se houver.

## O que conferir na primeira rodada real

1. Força normal e coordenadas em `ResultTypes.EmbeddedBeam` (nomes em `extracao_log.json`).
2. Topo da estaca ligado à placa: o recalque do topo e o da placa no mesmo ponto devem ser iguais.
3. Propriedade `Connection`, se usar ligação rotulada ou livre.

## Limites

Estacas verticais e circulares; só carga vertical; sem efeito de instalação; o *embedded beam* não representa bem a
ruptura do solo em volta da estaca. O programa não verifica armadura nem punção.

## Referências

- Bentley, PLAXIS 3D 2025.1, *Reference Manual*, "Embedded beams"; *Tutorial 1*, Caso C (radier estaqueado).
- Bentley, KB0110576, *Embedded pile connections in combination with interfaces* (corrigido no PLAXIS 3D 2011.01).
- ISSMGE TC 212 (2013), *Combined Pile-Raft Foundation Guideline* (coeficiente α).
