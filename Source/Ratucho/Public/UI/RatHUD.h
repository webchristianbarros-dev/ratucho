#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Game/RatuchoTypes.h"
#include "GameFramework/HUD.h"
#include "RatHUD.generated.h"

class ARatCharacter;
class ARatuchoGameState;
class ARatPlayerState;
class UTexture2D;
class UFont;

/**
 * HUD da partida (Canvas), no estilo da referência aprovada:
 * - topo esquerdo: logo RATUCHO + lista de ratos (retrato, nome, vida, posição);
 * - topo centro: cronômetro e estado do queijo (com distância em metros);
 * - base esquerda: cartão com o seu retrato e a sua vida; base centro: armas;
 * - base direita: minimapa redondo (planta da cozinha, ratos, queijo, túneis);
 * - sobre os ratos: nome colorido, seta e vida; marcador do queijo / portador;
 * - Tab: ranking com retratos; tela de resultado.
 * Só EXIBE estado replicado; nunca decide regras.
 */
UCLASS()
class RATUCHO_API ARatHUD : public AHUD
{
	GENERATED_BODY()

public:
	ARatHUD();
	virtual void DrawHUD() override;

private:
	void DrawLogoAndPlayers(const ARatuchoGameState* GS, ARatCharacter* Me, bool bExpanded);
	void DrawTimerAndCheese(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawStatusCard(ARatCharacter* Me);
	void DrawWeapons(ARatCharacter* Me);
	void DrawMinimap(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawCrosshair(ARatCharacter* Me);
	void DrawNameplates(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawCheeseMarker(const ARatuchoGameState* GS, ARatCharacter* Me);
	void DrawFeed(const ARatuchoGameState* GS);
	void DrawScoreboard(const ARatuchoGameState* GS, const FString& Title, float TopY);
	void DrawDeathOverlay(const ARatuchoGameState* GS, ARatCharacter* Me);
	/** Cartão de medalha (dupla, sequência, vingança...) na coluna direita, só quando há medalha. */
	void DrawKillBanner(const ARatuchoGameState* GS);
	/** Cartão compacto da coluna direita: faixa de destaque à esquerda, texto alinhado. Avança RightColY. */
	void SideCard(const FString& Title, const FLinearColor& TitleCl, float TitleScale, const FString& Sub, float Alpha, float Slide, float BarFrac = -1.f);
	void DrawEndScreen(const ARatuchoGameState* GS);
	void DrawHints(const ARatuchoGameState* GS, ARatCharacter* Me);
	/** Placa do objetivo da partida (coluna direita). */
	void DrawObjectiveAndTip(const ARatuchoGameState* GS, ARatCharacter* Me);
	/** "da geladeira", "do fogão"... o móvel da cozinha mais perto do ponto (vazio se nenhum). */
	FString NearestLandmark(const FVector& P);
	void PlayPhaseSounds(const ARatuchoGameState* GS);

	// Primitivas
	void Text(const FString& Str, float X, float Y, const FLinearColor& Color, float Scale, bool bCenterX = false, bool bCenterY = false, bool bBold = true);
	FVector2D Measure(const FString& Str, float Scale, bool bBold = true) const;
	FSlateFontInfo Font(float Scale, bool bBold) const;
	void Panel(float X, float Y, float W, float H, const FLinearColor& Color);
	void RoundPanel(float X, float Y, float W, float H, float R, const FLinearColor& Color);
	/** Pílula com borda clara fina e sombra (o "cartão" padrão da referência). */
	void Pill(float X, float Y, float W, float H, const FLinearColor& Fill, const FLinearColor& Border = FLinearColor(1.f, 1.f, 1.f, 0.10f));
	void Bar(float X, float Y, float W, float H, float Frac, const FLinearColor& Fill);
	void Circle(const FVector2D& C, float R, const FLinearColor& Color, int32 Segments = 24);
	void Ring(const FVector2D& C, float R, float Thickness, const FLinearColor& Color, int32 Segments = 32);
	void Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& Cc, const FLinearColor& Color);
	void Poly(const TArray<FVector2D>& Pts, const FLinearColor& Color);
	void Tex(UTexture2D* T, float X, float Y, float W, float H, const FLinearColor& Tint = FLinearColor::White);
	/** Textura centrada em C, girada (graus, horário). */
	void TexRot(UTexture2D* T, const FVector2D& C, float W, float H, float AngleDeg, const FLinearColor& Tint = FLinearColor::White);
	/** Retrato redondo do personagem com anel colorido. */
	void Portrait(const FVector2D& C, float R, const ARatPlayerState* PS, const FLinearColor& RingColor, bool bDim = false);
	void CheeseIcon(const FVector2D& C, float S);
	void ClockIcon(const FVector2D& C, float R);
	void HeartIcon(const FVector2D& C, float R, const FLinearColor& Color);
	void Crown(const FVector2D& C, float W);
	float S() const { return UIScale; }

	TArray<ARatPlayerState*> GetRanking(const ARatuchoGameState* GS) const;
	/** Cor de destaque fixa por rato (anel, nome, ponto no minimapa). Você = verde. */
	FLinearColor AccentFor(const ARatPlayerState* PS) const;
	ARatCharacter* PawnOf(const ARatPlayerState* PS) const;
	UTexture2D* PortraitTexture(ERatCharacterType Type) const;

	UPROPERTY(Transient) TObjectPtr<UTexture2D> LogoTex;
	UPROPERTY(Transient) TObjectPtr<UFont> UIFont;
	UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> WeaponIcons;
	// peças do kit de interface RATAZANA (renderizadas do modelo 3D)
	UPROPERTY(Transient) TObjectPtr<UTexture2D> TimerTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> CheesePlateTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> PlayersTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> PinTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> CheeseTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> ArrowTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> MapFrameTex;
	UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> PortraitTex;
	// placar (UI_Kit_Placar)
	UPROPERTY(Transient) TObjectPtr<UTexture2D> HealthCardTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> PlayersCardTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> ObjectiveTex;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> TipTex;
	TArray<TPair<FVector, FString>> Landmarks;
	bool bLandmarksInit = false;

	float UIScale = 1.f;
	/** Próximo Y livre da coluna direita (objetivo → cartões de morte/medalha → feed). */
	float RightColY = 0.f;
	ERatMatchPhase LastPhase = ERatMatchPhase::Warmup;
	int32 LastCountdown = -1;
	bool bPhaseInit = false;
	/** Música da partida (loop) enquanto a rodada está valendo. */
	UPROPERTY(Transient) TObjectPtr<class UAudioComponent> MusicComp;

	// vista de cima real da cozinha (capturada uma vez, sem o teto)
	void EnsureMinimapCapture();
	UPROPERTY(Transient) TObjectPtr<class UTextureRenderTarget2D> MinimapRT;
	UPROPERTY(Transient) TObjectPtr<class ASceneCapture2D> MinimapCapture;
	float MinimapOrthoW = 4000.f;
	FVector2D MinimapCenterW = FVector2D::ZeroVector;
	double MinimapCaptureAt = -1.0;
	int32 MinimapCaptures = 0;

	// planta do minimapa (lida do mapa uma vez)
	bool bMinimapCached = false;
	FBox2D MinimapRoom = FBox2D(FVector2D(-1800.f, -1400.f), FVector2D(1800.f, 1400.f));
	TArray<FBox2D> MinimapBoxes;
	TArray<FVector2D> MinimapHoles;
};
