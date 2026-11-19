# Valores iniciais de balanceamento (protótipo)

Todos os valores são `UPROPERTY` editáveis e podem ser ajustados em Blueprint ou nos Data Assets sem mexer no código. São pontos de partida e serão calibrados nos testes.

## Escala do mundo
| Item | Valor | Justificativa |
|---|---|---|
| Cápsula do rato | raio 30, meia-altura 34 (≈68 cm) | Tamanho confortável para a câmera e a colisão da Unreal. Escalas muito pequenas pioram a física e o near-plane. |
| Escala da cozinha | ~8x a real (bancada ≈ 7,5 m, assento da cadeira ≈ 3,6 m, rodapé ≈ 80 cm) | O rato tem cerca de 1/8 da altura do assento. Assim a cozinha parece gigante. |

## Movimento (`URatMovementComponent`)
| Parâmetro | Valor |
|---|---|
| Caminhada (`MaxWalkSpeed`) | 440 cm/s |
| Corrida (`SprintSpeed`) | 760 cm/s |
| Aceleração andando / correndo | 2600 / 3200 cm/s² |
| Frenagem no chão | 2600 cm/s², atrito 8 |
| Pulo (`JumpZVelocity`) | 640 cm/s → ≈1,3 m de altura com gravidade ×1,6 |
| Gravidade | ×1,6 (pulo mais "seco" e responsivo) |
| Controle aéreo | 0,45 |
| Degrau máximo / rampa máxima | 30 cm / 50° |
| Escalada: velocidade / lateral | 280 cm/s / 70% |
| Topo da escalada (mantle) | 320 para frente, 380 para cima |
| Pulo de parede | 480 de afastamento, 520 para cima |

## Rodada (`ARatuchoGameMode`, Config=Game)
| Parâmetro | Valor | Nota |
|---|---|---|
| Duração | 120 s | `RoundDuration` |
| Preparação | 3 s | Sem tiros e sem queijo, mas já dá para se mover |
| Respawn | 4 s | `RespawnDelay` (era 3 s; partida estava letal demais depois da correção da mira) |
| Invulnerabilidade pós-respawn | 2,5 s | O rato pisca e o HUD mostra "PROTEGIDO" |
| Bots | padrão 5, **máximo 7** | Limite inicial conservador. Medido com 6 bots + 2 processos de jogo: ~50 FPS no editor-game. Revisar com o build empacotado. |
| Distância mínima do respawn a inimigos | 9 m | Também penaliza pontos com linha de visão de inimigos e perto do portador |
| Vida | 120 | `MaxHealth` |

## Armas (`RatuchoDefaults::MakeWeaponStats`, editáveis no componente `Weapon`)
| | Estilingue de Rolhas | Lançador de Tampinhas |
|---|---|---|
| Papel | preciso, média/longa distância | rajada, curta/média distância |
| Dano | Pistola de Queijo 16 (0,45 s, pente 10) · Rifle 48 (1,15 s, pente 4) · Canhão de Ketchup 30 + área 24 em 1,7 m (1 s, pente 3) · Pistola de Gosma 9 × 3 por rajada (0,55 s, pente 15) | Vida 120. Medido: ~10 eliminações em 50 s com 5 bots |
| Cadência | 0,62 s | 0,5 s entre rajadas (0,075 s entre tiros) |
| Pente / recarga | 6 / 1,6 s | 18 (6 rajadas) / 2,0 s |
| Projétil | 3600 cm/s, gravidade 0,35 (arco visível) | 5200 cm/s, gravidade 0,08 (reto) |
| Dispersão | 0,4° | 3,2° |
| Alcance | 45 m | 26 m |
| DPS teórico | ~55 | ~66 de perto, mas cai com a dispersão |

## Queijo (`ACheese`)
| Parâmetro | Valor |
|---|---|
| Alcance para pegar (E) | 1,9 m |
| Bots pegam automaticamente a | 1,1 m |
| Lançamento (G) | 750 cm/s para frente + 420 para cima + metade da velocidade do rato |
| Recoleta por quem soltou | bloqueada por 0,8 s |

## Bots (`RatuchoDefaults::MakeBotRoster`, sorteados sem repetir)
| Nome | Traço | Agressão | Queijo | Oportunismo | Flanco | Foge com | Imprevisível | Arma |
|---|---|---|---|---|---|---|---|---|
| Pipoca | agressivo | 0,95 | 0,35 | 0,3 | 0,1 | 10% | 0,10 | tampinhas |
| Queijudo | caçador de queijo | 0,35 | 1,0 | 0,2 | 0 | 20% | 0,05 | estilingue |
| Fubá | oportunista | 0,6 | 0,55 | 1,0 | 0,2 | 25% | 0,10 | estilingue |
| Bigode | flanqueador | 0,7 | 0,5 | 0,4 | 1,0 | 20% | 0,10 | tampinhas |
| Nina | cautelosa | 0,45 | 0,6 | 0,4 | 0,3 | 50% | 0,05 | estilingue |
| Parafuso | imprevisível | 0,6 | 0,6 | 0,3 | 0,5 | 20% | 0,60 | tampinhas |
| Farofa | equilibrado | 0,55 | 0,55 | 0,5 | 0,3 | 30% | 0,15 | estilingue |
| Tampinha | veloz | 0,65 | 0,7 | 0,3 | 0,6 | 30% | 0,20 | tampinhas |

Percepção: visão de 38 m com cone de 150° e linha de visão, "audição" a 6,5 m, memória de 4 s e tempo de reação de 0,35 s. Também sabem quem os atacou. A posição do queijo é pública, porque o HUD de todo jogador mostra a direção e a distância.

## Câmera (`ARatCharacter`)
| Parâmetro | Valor |
|---|---|
| Distância do braço | 320 cm |
| Offset (ombro direito, acima) | Y 45, Z 55 |
| FOV | 85° |
| Colisão do braço | sonda de 14 cm no canal Camera |

## Gato (ARatCat, `Source/Ratucho/Private/AI/RatCat.cpp`)
| Valor | Inicial | Observação |
|---|---|---|
| Patrulha | 300 cm/s | anda pelo chão livre (grafo medido no início da partida) |
| Perseguição | 580 cm/s | rato andando (440) é alcançado; correndo (760) escapa |
| Visão | 2200 cm (portador do queijo: 3600), 70° para cada lado | ouve a 700 cm; dormindo, só acorda com rato a 380 cm |
| A salvo | 140 cm acima do chão | em cima de móveis o gato não alcança |
| Bote | alcance 430 cm, agacha 0,6 s, avança 0,38 s a 1900 cm/s | boca pega num raio de 150 cm |
| Depois de pegar | senta 4–6 s, só caça de novo após 6 s | errar o bote: 3 s sem caçar |
| Desiste | 9 s de perseguição ou 2,5 s sem ver o rato | |
| Susto | 120 de dano de tiros | foge por 4 s; tiro isolado faz ele ir atrás de quem atirou |
| Teste | `?Cat=0` desliga o gato; `RatAutoMove 14` segue o gato com a câmera | ~6 pegas a cada 90 s com 6 ratos |

## Veículos (ARatVehicle, `Source/Ratucho/Private/Gameplay/RatVehicle.cpp`)
E entra/sai; W/S (ou setas) acelera e freia/dá ré; A/D vira; Espaço segurado = freio de mão/derrapagem (aderência 0,08, curva 1,75x). Veículos do tamanho do rato (escala 0,54–0,95 da malha), não sobem em móveis. O rato continua sendo ele: leva tiro, segura o queijo, pode ser pego pelo gato e atira de cima do veículo.
| Veículo | Vel. máx. | Acel. | Curva | Aderência | Vida | Atropelo | Especial |
|---|---|---|---|---|---|---|---|
| Skate | 1450 | 950 | 120°/s | 0,35 (derrapa) | 60 | 22 | o mais rápido |
| Patinete | 1200 | 1150 | 165°/s | 0,8 | 80 | 28 | Shift = turbo |
| Carrinho de Iogurte | 950 | 720 | 100°/s | 0,9 | 170 | 45 | resistente |
| Lata Turbo | 1080 | 820 | 105°/s | 0,85 | 220 | 60 | Shift = turbo |
- Turbo: 1,4x a velocidade por 1,5 s, recarrega em 6 s.
- Portador do queijo dirige a 85% da velocidade.
- Atropelo: acima de 320 cm/s; dano = atropelo × (velocidade/máx.), arremessa o rato.
- Batida forte em parede (acima de 900 cm/s de impacto) machuca o veículo; tiros também. Com vida 0 quebra, arremessa o motorista e volta à vaga em 20 s.
- Os 4 estacionam espalhados no chão livre a cada partida e voltam à vaga numa nova rodada. `?Vehicles=0` desliga; `RatAutoMove 15` faz um test drive (`-RatVehStart=N`); `?RoundTime=N` encurta a rodada (testes).
