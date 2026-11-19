#pragma once

#include "CoreMinimal.h"
#include "Game/RatuchoTypes.h"
#include "GameFramework/HUD.h"
#include "RatHUD.generated.h"

class ARatCharacter;
class ARatuchoGameState;
class ARatPlayerState;
class UFont;

/**
 * HUD da partida (Canvas), no estilo da referência aprovada:
 * - topo esquerdo: logo + lista de ratos com avatar, posição e vida do jogador;
 * - topo centro: cronômetro e estado do queijo;
 * - base esquerda: slots de ação (arma, E, G, R) com tecla;
 * - base direita: minimapa redondo (você, queijo e ratos visíveis);
 * - nomes com seta colorida sobre os ratos; feed; Tab = ranking; resultado.
 * Só EXIBE estado replicado; nunca decide regras.
 */
UCLASS()
class RATUCHO_API ARatHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void DrawLogoAndPlayers(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawTimerAndCheese(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawActionSlots(ARatCharacter* Me);
	void DrawMinimap(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawCrosshair(ARatCharacter* Me);
	void DrawNameplates(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawCheeseMarker(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawFeed(const ARatuchoGameState* GS);
	void DrawScoreboard(const ARatuchoGameState* GS, const FString& Title, float TopY);
	void DrawDeathOverlay(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawEndScreen(const ARatuchoGameState* GS);
	void DrawHints(const ARatuchoGameState* GS, ARatCharacter* Me);
	void PlayPhaseSounds(const ARatuchoGameState* GS);

	// Primitivas
	void Text(const FString& Str, float X, float Y, const FLinearColor& Color, float Scale, bool bCenterX = false, bool bCenterY = false);
	FVector2D Measure(const FString& Str, float Scale) const;
	void Panel(float X, float Y, float W, float H, const FLinearColor& Color);
	void RoundPanel(float X, float Y, float W, float H, float R, const FLinearColor& Color);
	void Circle(const FVector2D& C, float R, const FLinearColor& Color, int32 Segments = 24);
	void Ring(const FVector2D& C, float R, float Thickness, const FLinearColor& Color, int32 Segments = 32);
	void Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& Cc, const FLinearColor& Color);
	void RatAvatar(const FVector2D& C, float R, const FLinearColor& Fur, bool bHighlight);
	void CheeseIcon(const FVector2D& C, float S);
	void ClockIcon(const FVector2D& C, float R);
	float S() const { return UIScale; }

	TArray<ARatPlayerState*> GetRanking(const ARatuchoGameState* GS) const;

	float UIScale = 1.f;
	ERatMatchPhase LastPhase = ERatMatchPhase::Warmup;
	int32 LastCountdown = -1;
	bool bPhaseInit = false;
	bool bMinimapCached = false;
	TArray<FBox2D> MinimapBoxes;
};
