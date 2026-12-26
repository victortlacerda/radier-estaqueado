# Radier estaqueado no PLAXIS 3D · em desenvolvimento

Monta, calcula e lê o radier com estacas trabalhando juntos: placa apoiada no solo mais estacas *embedded beam*. Mostra
quanto da carga vai para as estacas e quanto vai para o solo sob o radier.

> **Rodou no PLAXIS real** (26/12/2026, PLAXIS 3D 24.02.00.1144): o exemplo, com **solo fictício**, foi montado, calculado e
> lido até o fim, com a divisão da carga. Só esse caso rodou no real; o que falta está em "O que ainda não rodou no real".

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
(`locacao-fundacoes/CONTRATO.md`, no `plaxis3d-automacao`). Há dois prontos em `exemplos/`, iguais
exceto pela seção dos pilares; **o solo deles é fictício**.

## O que o programa faz

| Parte | Como |
|---|---|
| Estacas do radier | as que têm o centro dentro do contorno; as de fora não entram no modelo, com aviso |
| Topo da estaca | levado ao plano da placa, mantendo a ponta, até 1 m de diferença; acima disso o caso é recusado |
| Carga | só pelo radier (distribuída e pilares); a carga digitada em cada estaca não é usada, com aviso |
| Seção do pilar | com `a` e `b`, a carga entra distribuída nessa área; sem eles entra em um ponto, com aviso: os picos de momento e cortante crescem com o refino e não servem para dimensionar. **Seção junto com carga distribuída está bloqueada** (ver abaixo) |
| Conferência da carga | antes de calcular, relê as cargas ativas na fase Carga e para se a soma diferir mais de 0,5 % da do caso; os valores vão para `modelo_info.json` |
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

As duas em 26/12/2026, no PLAXIS 3D 24.02.00.1144, com `exemplos/radier_estaqueado_exemplo_plaxis3d.json` (solo fictício).

1. **Primeira:** calculou todas as fases, mas `divisao_carga.csv` não saiu e o comando de refino foi recusado. No Output, o
   nome da fase vem com o código ("Radier [Phase_2]"), e no modo Mesh a coleção é `Surfaces`, não `Polygons`.
2. **Segunda**, com as correções (`radier-estaqueado` 2085244, `radier` 5e545c7, `estaca` e841c71): nenhum comando recusado.

| Fim da fase | Carga + peso (kN) | Estacas (kN) | Contato (kN) | α |
|---|---|---|---|---|
| Radier | 1.382,4 | 911,7 | 470,7 | 0,659 |
| Carga | 9.942,4 | 6.719,5 | 3.222,9 | 0,676 |

Durante a fase Carga, α ficou entre 0,67 e 0,68. O fator de refino da face do radier era 0,5 antes e depois do comando:
o exemplo pede o mesmo valor que o PLAXIS já usa ali. Também foram aceitos `Connection` = `Rigid` e a leitura de `X`, `Y`,
`Z`, `N` e `Tskin` em `ResultTypes.EmbeddedBeam`. Os números servem para conferir o programa, não para projeto.

## O que ainda não rodou no real

1. Refino diferente de 0,5 (campo **Refino**; menos de 0,5 refina mais).
2. Ligação rotulada ou livre, escavação e interface sob a placa.
3. A conferência da carga antes de calcular, testada só com PLAXIS simulado. No exemplo, `nomes.carga_conferida` deve dar
   8.560 kN. Se o PLAXIS não deixar reler as cargas, sai um aviso e, com pilar de seção informada, o programa para.
4. Pilar com seção. No PLAXIS real, com o programa do radier, a carga dos pilares **se perdeu** quando havia também carga
   distribuída: cargas sobrepostas são fundidas e ficam com o valor da distribuída (entraram 2.160 de 8.560 kN). O programa
   recusa essa combinação até a correção sair no `radier`; por isso `radier_estaqueado_exemplo_pilar_040_plaxis3d.json` não roda.
   Deixe a seção em branco ou zere a carga distribuída.
5. Mais de um radier, contorno não retangular e estacas de tipos diferentes.

Falta também comparar, no Output, o recalque do topo da estaca com o da placa no mesmo ponto: devem ser iguais.

## Limites

Estacas verticais e circulares; só carga vertical; sem efeito de instalação; o *embedded beam* não representa bem a
ruptura do solo em volta da estaca. O programa não verifica armadura nem punção.

## Referências

- Bentley, PLAXIS 3D 2025.1, *Reference Manual*, "Embedded beams"; *Tutorial 1*, Caso C (radier estaqueado).
- Bentley, KB0110576, *Embedded pile connections in combination with interfaces* (corrigido no PLAXIS 3D 2011.01).
- ISSMGE TC 212 (2013), *Combined Pile-Raft Foundation Guideline* (coeficiente α).
