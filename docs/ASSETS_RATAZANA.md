# RATAZANA — inventário dos modelos próprios

Modelos criados pela equipe (gerados do zero), recebidos em 19/11/2026. Ficam em `SourceArt/Import/Ratazana/`.
Eles substituem a cozinha, o rato e os props antigos (Tripo de terceiros), que serão removidos depois da troca.

Cada arquivo é **uma malha única** (~1,8–2,0 milhões de triângulos, 3 texturas: cor, normal e rugosidade/metal).
As folhas com várias peças precisam ser **separadas peça a peça**, **reduzidas** (orçamento de jogo) e **reorientadas**.

![Inventário](art/ratazana_inventario.png)

| Arquivo | Conteúdo | Uso no jogo |
|---|---|---|
| `Personagens_Ratos_3x3.glb` | 3 ratos × 3 vistas (frente, lado, costas): **marrom** (bandana vermelha, mochila, cinto), **bege/rosa** (laço rosa, bandana pink), **cinza veterano** (óculos de aviador, colete, bandana verde) | Personagens jogáveis (usar a vista de frente). **Sem esqueleto**: precisamos riggar. |
| `Personagem_Gato_Poses.glb` | Gato laranja em 6 poses (frente, andando, costas, atacando, sentado, dormindo) | Inimigo / ameaça da cozinha (NPC). **Sem esqueleto.** |
| `Queijo_Gorgonzola.glb` | Fatia de gorgonzola | O queijo da partida (objetivo). |
| `Kit_Cozinha.glb` | ~35 móveis/objetos: geladeira vermelha, coifa, armários, fogão, pia, ilha, mesa com toalha xadrez, cadeiras, bancos, barris, micro-ondas, liquidificador, prateleiras, panelas, lixeira, caixotes, vaso de planta | Cenário (cozinha grande). Falta a "casca": piso, paredes, janelas, portas. |
| `Cozinha_Casca.glb` | 3 paredes com rodapé de madeira (reboco, azulejo com faixa xadrez, tijolo), 3 janelas (cortina xadrez, floreira, redonda), 2 portas (madeira, vermelha com vidro), 3 pisos (xadrez, terracota, tábuas) | Casca da cozinha grande (piso, paredes, janelas, portas) |
| `Arma_PistolaQueijo.glb` | Pistola feita de queijo | Arma |
| `Arma_CanhaoKetchup.glb` | Canhão de lata de ketchup | Arma |
| `Arma_PistolaGosma.glb` | Pistola de gosma verde | Arma |
| `Arma_Rifle.glb` | Rifle de madeira com luneta | Arma |
| `Projeteis_4.glb` | Bala de queijo, foguete/bala metálica, bola/bomba azul, gosma verde | Projéteis das 4 armas |
| `Roupas_Acessorios.glb` | **Cabeça:** boné vermelho, chapéu pirata, chapéu de caubói, gorro azul, capacete amarelo, boné verde, óculos de aviador (2), laço rosa · **Tronco:** bandana, moletom preto, moletom rosa, colete jeans, camisa xadrez, jaqueta branca, colete refletivo, camiseta caveira · **Pernas:** bermuda jeans, bermuda camuflada, calça cargo, saia xadrez, short esportivo, calça listrada, moletom cinza, calça jeans · **Acessórios:** cinto de ferramentas, bolsa, cachecol vermelho, cachecol azul, corrente, óculos escuros | Personalização antes da partida |
| `Veiculos_4.glb` | Skate, patinete, carrinho de vaca, barril com rodas e bandeira de queijo | Veículos |
| `Logo_Ratazana.glb` | Logo "RATAZANA" em 3D | Logo do menu e do HUD (render em 2D) |
| `UI_Kit_Menu.glb` | Molduras de madeira, painel vertical de 3 slots, luminária, **pedestal redondo (seletor de personagem)**, grade 4×3 (inventário/roupas), barras, flâmula, 7 ícones redondos (camisa, chapéu, óculos, mochila, queijo, arma, garrafa), botões ✔/✘, botão de queijo, semáforo, placas "Confirmar"/"Voltar" | Menus, seletor de personagem, guarda-roupa |
| `UI_Kit_Molduras.glb` | Moldura de retrato grande e pequena, pedestal, grade 3×2, barra/placa, botão "play" (triângulo), botão redondo com pata | HUD (retrato, vida), botões |

Detalhes: [personagens](art/ratazana_personagens.png) · [roupas](art/ratazana_roupas.png) · [kit de menu](art/ratazana_ui_menu.png)

## Observações técnicas
- **Textos nas placas do kit de menu saíram com erro de grafia** ("Corfiimnar", "Vhltar"): usar as placas lisas e escrever o texto pelo jogo.
- Interface: as peças de UI viram imagens 2D (render ortográfico com fundo transparente), como fizemos com o logo e os retratos.
- Roupas: chapéus, óculos, laço, bolsa, cachecol e corrente são **rígidos** — presos ao osso (cabeça, peito). Camisas e calças precisam ser **ajustadas ao corpo de cada rato e riggadas** (mais trabalho, peça por peça).
- Orçamento sugerido após redução: personagem 40–60 mil triângulos, gato 40 mil, arma 8–15 mil, móvel 3–15 mil, peça de UI irrelevante (vira 2D). Texturas no máximo 2K (`docs/HARDWARE.md`).
