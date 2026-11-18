# Arte — estado atual e pipeline

Referência: a captura de gameplay aprovada (cozinha gigante, câmera atrás do rato, ratos com equipamento, luz quente da janela).

## O que existe (18/11/2026)
| Item | Onde | Observação |
|---|---|---|
| Rato (SK_Rat) | `SourceArt/Blender/Characters/Rat.blend` → `/Game/Ratucho/Characters/Rat` | Malha única (~9,6k vértices), 22 ossos, 7 materiais. Barriga e focinho mais claros via cor de vértice. Cor do pelo por jogador (`M_RatFur`). |
| Animação | `URatPuppetComponent` (C++) | Procedural: **anda em 2 patas segurando a arma**, **corre de 4 com Shift** (velocidade acima de 1,15× a caminhada), pula, escala, respira parado, recua ao atirar e cai de lado ao morrer. A cauda e as orelhas balançam o tempo todo. Funciona em rede (deriva da velocidade replicada). |
| Armas | `Weapons_Pickups.blend` | Lançador verde de brinquedo (tampinhas) e estilingue de madeira. A arma vai para as costas quando o rato corre de 4. |
| Queijo, rolha, tampinha | idem | O queijo é uma cunha com furos e brilho. |
| Cozinha | `SourceArt/Blender/Environment/Kitchen.blend` | 11 conjuntos: armários com gavetas e puxadores, tampo de mármore, azulejo, armários altos, prateleira de panelas, geladeira (com ímãs e planta), lixeira, mesa, cadeiras, lata caída, caixas, cereal, frigideira, garrafa, prateleira, tábua (rampa), torradeira, potes, livro, plantas, janela, luminária, relógio e migalhas. |
| Texturas | `SourceArt/Textures` (procedurais, numpy) | Lajota, madeira, mármore, reboco, azulejo, tapete, papelão, rótulo de lata e cereal. Tudo com no máximo 1024 px. |
| Materiais | `Tools/Unreal/setup_materials.py` | `M_RatProp` (UV), `M_RatWorld` (projeção pelo mundo para piso, parede e teto), `M_RatFur`. |
| Luz | `build_levels.py` | Teto fechado, sol entrando pela janela (RectLight), lâmpada pendente, preenchimentos quentes, reflexos e pós-processamento. **Lumen só no preset Alto.** |
| HUD | `RatHUD.cpp` | Logo, lista de ratos com avatar, cronômetro e queijo em pílulas, modo da partida, slots de ação com tecla, minimapa redondo e nomes com seta colorida. |

**Regra de ouro:** o greybox continua no mapa como **colisão invisível** (movimento, escalada, navmesh e bots). A arte não tem colisão e fica exatamente por cima. Para mexer em layout, altere os dois juntos (`build_levels.py` e `Tools/Blender/kitchen_helpers.py`, que usam as mesmas coordenadas).

## Pipeline
1. Blender: os scripts das peças estão no histórico deste trabalho, e os `.blend` ficam em `SourceArt/Blender`. Exporte o FBX para `SourceArt/Export/FBX`.
   Mapeamento de eixos confirmado: **UE (x, y, z) = Blender (x, −y, z) × 100**. Personagens olham para −Y no Blender, o que exige yaw −90° na Unreal.
2. `Tools/Unreal/rebuild_all.ps1` (com o editor fechado): compila, importa, cria materiais e regera `L_Cozinha`.
   Use `-SkipCode` para pular a compilação e `-SkipFbx` para importar só texturas.

## Desempenho medido (editor em modo jogo, 720p, 5 bots)
| Gráficos | FPS | Nota |
|---|---|---|
| Médio | ~80 | Sem Lumen. É o padrão da primeira execução. |
| Alto | ~67 | Com Lumen software. Tem ruído leve nas sombras de contato. |
O build empacotado costuma render mais. Ver o relatório da etapa.

## Distância até a referência (o que falta, em ordem de impacto)
1. **Pelo de verdade** no rato (shell/cards de pelo ou textura de pelo pintada) e **olhos maiores e expressivos** como na referência.
2. **Animações feitas à mão** (keyframes no Blender) para substituir ou complementar as procedurais: pose de mira, troca de marcha mais orgânica.
3. **Mais props de "cozinha viva"**: frutas, legumes, utensílios espalhados, panos, vasos, cortinas, objetos na bancada e estantes cheias.
4. **Texturas pintadas** (ou do Poly Haven via Blender MCP, gratuitas) no lugar das procedurais: madeira, mármore e piso com mais detalhe.
5. **Janela com paisagem**, cortina e feixe de luz volumétrico (a névoa volumétrica pesa na GTX 1050 Ti e precisa de teste).
6. **Iluminação baked** (Lightmass) para o preset Médio ganhar luz rebatida sem custo de GPU.
7. **Gato** (fora do escopo atual).
