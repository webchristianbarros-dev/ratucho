#include "UI/RatHUD.h"

#include "Camera/PlayerCameraManager.h"
#include "CanvasItem.h"
#include "Characters/RatCharacter.h"
#include "Characters/RatMovementComponent.h"
#include "Combat/RatWeaponComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "EngineUtils.h"
#include "Game/RatuchoGameState.h"
#include "Gameplay/Cheese.h"
#include "Player/RatPlayerController.h"
#include "Player/RatPlayerState.h"
#include "UI/RatSfx.h"
#include "World/ClimbVolume.h"

namespace HudColors
{
	const FLinearColor Cheese(1.f, 0.8f, 0.12f);
	const FLinearColor CheeseDark(0.85f, 0.55f, 0.05f);
	const FLinearColor Panel(0.08f, 0.06f, 0.05f, 0.62f);
	const FLinearColor PanelLight(0.15f, 0.12f, 0.1f, 0.55f);
	const FLinearColor White(1.f, 1.f, 1.f);
	const FLinearColor Dim(0.8f, 0.78f, 0.74f);
	const FLinearColor Health(0.35f, 0.92f, 0.35f);
	const FLinearColor HealthLow(0.95f, 0.3f, 0.25f);
	const FLinearColor Local(0.35f, 0.95f, 0.45f);
	const FLinearColor Enemy(0.75f, 0.45f, 1.f);
}

static FString FormatTime(float Seconds)
{
	const int32 T = FMath::CeilToInt(FMath::Max(0.f, Seconds));
	return FString::Printf(TEXT("%02d:%02d"), T / 60, T % 60);
}

// ============================================================================
// Primitivas
// ============================================================================

void ARatHUD::Text(const FString& Str, float X, float Y, const FLinearColor& Color, float Scale, bool bCenterX, bool bCenterY)
{
	if (!Canvas)
	{
		return;
	}
	FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(Str), GEngine->GetLargeFont(), Color);
	Item.Scale = FVector2D(Scale * UIScale, Scale * UIScale);
	Item.bOutlined = true;
	Item.OutlineColor = FLinearColor(0.f, 0.f, 0.f, 0.9f);
	Item.bCentreX = bCenterX;
	Item.bCentreY = bCenterY;
	Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.45f));
	Canvas->DrawItem(Item);
}

FVector2D ARatHUD::Measure(const FString& Str, float Scale) const
{
	float W = 0.f, H = 0.f;
	const_cast<ARatHUD*>(this)->GetTextSize(Str, W, H, GEngine->GetLargeFont(), Scale * UIScale);
	return FVector2D(W, H);
}

void ARatHUD::Panel(float X, float Y, float W, float H, const FLinearColor& Color)
{
	DrawRect(Color, X, Y, W, H);
}

void ARatHUD::Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& Cc, const FLinearColor& Color)
{
	FCanvasUVTri Tri;
	Tri.V0_Pos = A; Tri.V1_Pos = B; Tri.V2_Pos = Cc;
	Tri.V0_Color = Tri.V1_Color = Tri.V2_Color = Color;
	TArray<FCanvasUVTri> List;
	List.Add(Tri);
	FCanvasTriangleItem Item(List, GWhiteTexture);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void ARatHUD::Circle(const FVector2D& C, float R, const FLinearColor& Color, int32 Segments)
{
	TArray<FCanvasUVTri> List;
	List.Reserve(Segments);
	for (int32 i = 0; i < Segments; ++i)
	{
		const float A0 = 2.f * PI * i / Segments;
		const float A1 = 2.f * PI * (i + 1) / Segments;
		FCanvasUVTri Tri;
		Tri.V0_Pos = C;
		Tri.V1_Pos = C + FVector2D(FMath::Cos(A0), FMath::Sin(A0)) * R;
		Tri.V2_Pos = C + FVector2D(FMath::Cos(A1), FMath::Sin(A1)) * R;
		Tri.V0_Color = Tri.V1_Color = Tri.V2_Color = Color;
		List.Add(Tri);
	}
	FCanvasTriangleItem Item(List, GWhiteTexture);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void ARatHUD::Ring(const FVector2D& C, float R, float Th, const FLinearColor& Color, int32 Segments)
{
	TArray<FCanvasUVTri> List;
	for (int32 i = 0; i < Segments; ++i)
	{
		const float A0 = 2.f * PI * i / Segments;
		const float A1 = 2.f * PI * (i + 1) / Segments;
		const FVector2D D0(FMath::Cos(A0), FMath::Sin(A0)), D1(FMath::Cos(A1), FMath::Sin(A1));
		FCanvasUVTri T1, T2;
		T1.V0_Pos = C + D0 * R; T1.V1_Pos = C + D1 * R; T1.V2_Pos = C + D0 * (R - Th);
		T2.V0_Pos = C + D1 * R; T2.V1_Pos = C + D1 * (R - Th); T2.V2_Pos = C + D0 * (R - Th);
		T1.V0_Color = T1.V1_Color = T1.V2_Color = Color;
		T2.V0_Color = T2.V1_Color = T2.V2_Color = Color;
		List.Add(T1); List.Add(T2);
	}
	FCanvasTriangleItem Item(List, GWhiteTexture);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void ARatHUD::RoundPanel(float X, float Y, float W, float H, float R, const FLinearColor& Color)
{
	R = FMath::Min(R, FMath::Min(W, H) * 0.5f);
	Panel(X + R, Y, W - 2 * R, H, Color);
	Panel(X, Y + R, R, H - 2 * R, Color);
	Panel(X + W - R, Y + R, R, H - 2 * R, Color);
	// cantos (quartos de círculo)
	const FVector2D Cs[4] = { {X + R, Y + R}, {X + W - R, Y + R}, {X + W - R, Y + H - R}, {X + R, Y + H - R} };
	const float Start[4] = { PI, 1.5f * PI, 0.f, 0.5f * PI };
	for (int32 k = 0; k < 4; ++k)
	{
		TArray<FCanvasUVTri> List;
		for (int32 i = 0; i < 6; ++i)
		{
			const float A0 = Start[k] + 0.5f * PI * i / 6.f, A1 = Start[k] + 0.5f * PI * (i + 1) / 6.f;
			FCanvasUVTri T;
			T.V0_Pos = Cs[k]; T.V1_Pos = Cs[k] + FVector2D(FMath::Cos(A0), FMath::Sin(A0)) * R; T.V2_Pos = Cs[k] + FVector2D(FMath::Cos(A1), FMath::Sin(A1)) * R;
			T.V0_Color = T.V1_Color = T.V2_Color = Color;
			List.Add(T);
		}
		FCanvasTriangleItem Item(List, GWhiteTexture);
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas->DrawItem(Item);
	}
}

void ARatHUD::RatAvatar(const FVector2D& C, float R, const FLinearColor& Fur, bool bHighlight)
{
	Circle(C, R * 1.12f, bHighlight ? HudColors::Local : FLinearColor(0.95f, 0.9f, 0.85f, 0.9f));
	Circle(C, R, FLinearColor(0.35f, 0.3f, 0.45f));
	// cabeça de rato: orelhas, rosto, focinho, olhos
	Circle(C + FVector2D(-R * 0.55f, -R * 0.35f), R * 0.38f, Fur);
	Circle(C + FVector2D(R * 0.55f, -R * 0.35f), R * 0.38f, Fur);
	Circle(C + FVector2D(-R * 0.55f, -R * 0.35f), R * 0.22f, FLinearColor(0.95f, 0.6f, 0.62f));
	Circle(C + FVector2D(R * 0.55f, -R * 0.35f), R * 0.22f, FLinearColor(0.95f, 0.6f, 0.62f));
	Circle(C + FVector2D(0.f, R * 0.12f), R * 0.52f, Fur);
	Circle(C + FVector2D(0.f, R * 0.38f), R * 0.25f, FMath::Lerp(Fur, FLinearColor(0.96f, 0.86f, 0.74f), 0.6f));
	Circle(C + FVector2D(0.f, R * 0.5f), R * 0.09f, FLinearColor(0.95f, 0.5f, 0.55f), 10);
	Circle(C + FVector2D(-R * 0.2f, R * 0.05f), R * 0.08f, FLinearColor(0.05f, 0.05f, 0.05f), 10);
	Circle(C + FVector2D(R * 0.2f, R * 0.05f), R * 0.08f, FLinearColor(0.05f, 0.05f, 0.05f), 10);
}

void ARatHUD::CheeseIcon(const FVector2D& C, float Sz)
{
	const FVector2D A = C + FVector2D(-Sz, Sz * 0.6f), B = C + FVector2D(Sz, Sz * 0.6f), T = C + FVector2D(Sz * 0.6f, -Sz * 0.7f);
	Triangle(A + FVector2D(2, 2), B + FVector2D(2, 2), T + FVector2D(2, 2), FLinearColor(0, 0, 0, 0.4f));
	Triangle(A, B, T, HudColors::Cheese);
	Panel(A.X, A.Y - Sz * 0.35f, B.X - A.X, Sz * 0.35f, HudColors::CheeseDark);
	Circle(C + FVector2D(Sz * 0.2f, Sz * 0.05f), Sz * 0.14f, HudColors::CheeseDark, 10);
	Circle(C + FVector2D(-Sz * 0.35f, Sz * 0.25f), Sz * 0.1f, HudColors::CheeseDark, 10);
}

void ARatHUD::ClockIcon(const FVector2D& C, float R)
{
	Circle(C, R, FLinearColor(0.15f, 0.15f, 0.15f));
	Circle(C, R * 0.82f, FLinearColor(0.97f, 0.97f, 0.95f));
	DrawLine(C.X, C.Y, C.X, C.Y - R * 0.6f, FLinearColor(0.1f, 0.1f, 0.1f), 2.f);
	DrawLine(C.X, C.Y, C.X + R * 0.45f, C.Y, FLinearColor(0.1f, 0.1f, 0.1f), 2.f);
	Panel(C.X - R * 0.2f, C.Y - R * 1.3f, R * 0.4f, R * 0.25f, FLinearColor(0.15f, 0.15f, 0.15f));
}

TArray<ARatPlayerState*> ARatHUD::GetRanking(const ARatuchoGameState* GS) const
{
	TArray<ARatPlayerState*> Out;
	for (APlayerState* PS : GS->PlayerArray)
	{
		if (ARatPlayerState* R = Cast<ARatPlayerState>(PS))
		{
			Out.Add(R);
		}
	}
	const ARatPlayerState* Carrier = GS->GetCheeseCarrierState();
	Out.Sort([Carrier](const ARatPlayerState& A, const ARatPlayerState& B)
	{
		if ((&A == Carrier) != (&B == Carrier)) return &A == Carrier; // portador do queijo em 1º
		if (A.Kills != B.Kills) return A.Kills > B.Kills;
		if (A.Deaths != B.Deaths) return A.Deaths < B.Deaths;
		return A.GetPlayerName() < B.GetPlayerName();
	});
	return Out;
}

// ============================================================================
// HUD
// ============================================================================

void ARatHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas)
	{
		return;
	}
	UIScale = FMath::Clamp(Canvas->ClipY / 1080.f * 1.5f, 1.0f, 2.8f);

	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	ARatPlayerController* PC = Cast<ARatPlayerController>(PlayerOwner);
	if (!GS || !PC)
	{
		return;
	}
	ARatCharacter* Me = Cast<ARatCharacter>(PC->GetPawn());

	PlayPhaseSounds(GS);
	if (GS->Phase == ERatMatchPhase::Ended)
	{
		DrawEndScreen(GS);
		return;
	}

	DrawNameplates(GS, Me);
	DrawCheeseMarker(GS, Me);
	DrawLogoAndPlayers(GS, Me);
	DrawTimerAndCheese(GS, Me);
	DrawActionSlots(Me);
	DrawMinimap(GS, Me);
	DrawCrosshair(Me);
	DrawFeed(GS);
	DrawHints(GS, Me);
	DrawDeathOverlay(GS, Me);
	if (PC->IsScoreboardHeld())
	{
		DrawScoreboard(GS, TEXT("RANKING DA PARTIDA"), Canvas->ClipY * 0.16f);
	}
}

void ARatHUD::PlayPhaseSounds(const ARatuchoGameState* GS)
{
	if (!bPhaseInit)
	{
		bPhaseInit = true;
		LastPhase = GS->Phase;
	}
	if (GS->Phase != LastPhase)
	{
		if (GS->Phase == ERatMatchPhase::InProgress) RatSfx::PlayCue(this, ERatSfx::RoundStart);
		if (GS->Phase == ERatMatchPhase::Ended) RatSfx::PlayCue(this, ERatSfx::RoundEnd);
		LastPhase = GS->Phase;
	}
	const int32 Cd = FMath::CeilToInt(GS->GetPhaseTimeRemaining());
	const bool bBeep = (GS->Phase == ERatMatchPhase::Warmup) || (GS->Phase == ERatMatchPhase::InProgress && Cd <= 10);
	if (bBeep && Cd != LastCountdown && Cd > 0)
	{
		RatSfx::PlayCue(this, ERatSfx::Countdown);
	}
	LastCountdown = Cd;
}

void ARatHUD::DrawLogoAndPlayers(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	// Logo
	const float X = 22.f * S();
	Text(TEXT("RATUCHO"), X, 10.f * S(), HudColors::Cheese, 1.9f);
	CheeseIcon(FVector2D(X + Measure(TEXT("RATUCHO"), 1.9f).X + 22.f * S(), 34.f * S()), 14.f * S());

	// Lista de ratos (até 8): avatar, nome, posição; o local tem barra de vida
	const TArray<ARatPlayerState*> Ranking = GetRanking(GS);
	const APlayerState* LocalPS = PlayerOwner ? PlayerOwner->PlayerState : nullptr;
	const ARatPlayerState* Carrier = GS->GetCheeseCarrierState();
	float Y = 72.f * S();
	const float RowH = 46.f * S();
	const float W = 250.f * S();
	for (int32 i = 0; i < Ranking.Num() && i < 8; ++i)
	{
		const ARatPlayerState* PS = Ranking[i];
		const bool bLocal = PS == LocalPS;
		const bool bCarrier = PS == Carrier;
		RoundPanel(X + 18.f * S(), Y + 5.f * S(), W, RowH - 10.f * S(), 8.f * S(), bCarrier ? FLinearColor(0.55f, 0.38f, 0.02f, 0.75f) : HudColors::Panel);
		RatAvatar(FVector2D(X + 20.f * S(), Y + RowH * 0.5f), 17.f * S(), PS->RatColor, bLocal);
		const FString Name = bLocal ? TEXT("Você") : PS->GetPlayerName();
		Text(Name, X + 46.f * S(), Y + (bLocal ? 7.f : 12.f) * S(), bLocal ? HudColors::White : FLinearColor(0.95f, 0.93f, 0.9f), 0.8f);
		Text(FString::Printf(TEXT("%dº"), i + 1), X + W - 6.f * S(), Y + 11.f * S(), bCarrier ? HudColors::White : HudColors::Cheese, 0.95f, false);
		if (bCarrier)
		{
			CheeseIcon(FVector2D(X + W - 36.f * S(), Y + RowH * 0.5f), 9.f * S());
		}
		if (bLocal && Me)
		{
			const float Frac = FMath::Clamp(Me->GetHealth() / Me->GetMaxHealth(), 0.f, 1.f);
			Panel(X + 46.f * S(), Y + 30.f * S(), 120.f * S(), 6.f * S(), FLinearColor(0, 0, 0, 0.6f));
			Panel(X + 46.f * S(), Y + 30.f * S(), 120.f * S() * Frac, 6.f * S(), Frac > 0.35f ? HudColors::Health : HudColors::HealthLow);
		}
		Y += RowH;
	}
}

void ARatHUD::DrawTimerAndCheese(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	const float CX = Canvas->ClipX * 0.5f;
	const float Remaining = GS->GetPhaseTimeRemaining();
	const bool bWarm = GS->Phase == ERatMatchPhase::Warmup;
	const FString TimeStr = FormatTime(bWarm ? GS->RoundDuration : Remaining);

	// Pílula do cronômetro
	const float PW = 190.f * S(), PH = 52.f * S();
	RoundPanel(CX - PW * 0.5f, 14.f * S(), PW, PH, PH * 0.5f, HudColors::Panel);
	ClockIcon(FVector2D(CX - PW * 0.5f + 30.f * S(), 14.f * S() + PH * 0.5f + 2.f * S()), 15.f * S());
	Text(TimeStr, CX + 18.f * S(), 14.f * S() + PH * 0.5f, (!bWarm && Remaining <= 10.f) ? HudColors::HealthLow : HudColors::White, 1.45f, true, true);

	// Pílula do queijo
	FString CheeseText;
	FLinearColor CheeseColor = HudColors::White;
	const ACheese* Cheese = GS->Cheese;
	if (!Cheese)
	{
		CheeseText = bWarm ? TEXT("Preparar...") : TEXT("...");
		CheeseColor = HudColors::Dim;
	}
	else if (Cheese->IsFree())
	{
		CheeseText = TEXT("LIVRE");
		if (Me && !Me->IsDead())
		{
			CheeseText += FString::Printf(TEXT("  %.0f m"), FVector::Dist(Me->GetActorLocation(), Cheese->GetActorLocation()) / 100.f);
		}
	}
	else if (Me && Cheese->GetCarrier() == Me)
	{
		CheeseText = TEXT("COM VOCÊ!");
		CheeseColor = HudColors::Local;
	}
	else
	{
		CheeseText = Cheese->GetCarrier()->GetDisplayName();
		CheeseColor = FLinearColor(1.f, 0.6f, 0.35f);
	}
	const FVector2D TS = Measure(CheeseText, 0.95f);
	const float CW = FMath::Max(150.f * S(), TS.X + 70.f * S());
	const float CY = 14.f * S() + PH + 8.f * S();
	RoundPanel(CX - CW * 0.5f, CY, CW, 40.f * S(), 20.f * S(), HudColors::Panel);
	CheeseIcon(FVector2D(CX - CW * 0.5f + 26.f * S(), CY + 20.f * S()), 11.f * S());
	Text(CheeseText, CX + 14.f * S(), CY + 20.f * S(), CheeseColor, 0.95f, true, true);

	if (bWarm)
	{
		Text(FString::Printf(TEXT("PREPARE-SE...  %d"), FMath::CeilToInt(Remaining)), CX, Canvas->ClipY * 0.3f, HudColors::Cheese, 2.4f, true, true);
	}
	else if (Me && Cheese && Cheese->GetCarrier() == Me)
	{
		Text(TEXT("Segure o queijo até o fim!   [G] lançar"), CX, CY + 58.f * S(), HudColors::Local, 0.8f, true, true);
	}

	// Canto superior direito: modo da partida (como "Modo Amigo" da referência)
	const int32 Humans = GS->PlayerArray.FilterByPredicate([](const APlayerState* P) { return P && !P->IsABot(); }).Num();
	const FString Mode = FString::Printf(TEXT("Partida LAN  •  %d jogador%s"), Humans, Humans == 1 ? TEXT("") : TEXT("es"));
	const FVector2D MS = Measure(Mode, 0.75f);
	const float MX = Canvas->ClipX - MS.X - 60.f * S();
	RoundPanel(MX - 14.f * S(), 14.f * S(), MS.X + 54.f * S(), 36.f * S(), 18.f * S(), HudColors::Panel);
	Text(Mode, MX, 32.f * S(), HudColors::White, 0.75f, false, true);
	Circle(FVector2D(MX + MS.X + 20.f * S(), 32.f * S()), 6.f * S(), HudColors::Health, 12);
}

void ARatHUD::DrawActionSlots(ARatCharacter* Me)
{
	if (!Me)
	{
		return;
	}
	const URatWeaponComponent* Weapon = Me->GetWeapon();
	const float Sz = 66.f * S();
	const float Gap = 12.f * S();
	const float X0 = 26.f * S();
	const float Y0 = Canvas->ClipY - Sz - 46.f * S();
	struct FSlot { FString Key; FString Label; FString Count; FLinearColor Color; bool bActive; };
	const FRatWeaponStats& St = Weapon->GetStats();
	const bool bCaps = Weapon->GetWeaponType() == ERatWeaponType::CapBlaster;
	TArray<FSlot> Slots;
	Slots.Add({ TEXT("LMB"), bCaps ? TEXT("TAMP.") : TEXT("ROLHA"), Weapon->IsReloading() ? TEXT("...") : FString::FromInt(Weapon->GetAmmo()), bCaps ? FLinearColor(0.38f, 0.98f, 0.18f) : FLinearColor(0.72f, 0.52f, 0.3f), true });
	Slots.Add({ TEXT("E"), TEXT("PEGAR"), TEXT(""), HudColors::Cheese, false });
	Slots.Add({ TEXT("G"), TEXT("LANÇAR"), TEXT(""), FLinearColor(1.f, 0.55f, 0.2f), Me->IsCarryingCheese() });
	Slots.Add({ TEXT("R"), TEXT("RECARR."), TEXT(""), FLinearColor(0.6f, 0.8f, 1.f), Weapon->IsReloading() });
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		const FSlot& Sl = Slots[i];
		const float X = X0 + i * (Sz + Gap);
		RoundPanel(X - 3.f * S(), Y0 - 3.f * S(), Sz + 6.f * S(), Sz + 6.f * S(), 12.f * S(), Sl.bActive ? Sl.Color : FLinearColor(0.85f, 0.85f, 0.85f, 0.5f));
		RoundPanel(X, Y0, Sz, Sz, 10.f * S(), FLinearColor(0.12f, 0.2f, 0.24f, 0.88f));
		// ícone simples por slot
		const FVector2D C(X + Sz * 0.5f, Y0 + Sz * 0.42f);
		if (i == 0)
		{
			Panel(C.X - 18.f * S(), C.Y - 6.f * S(), 36.f * S(), 12.f * S(), Sl.Color);
			Panel(C.X - 12.f * S(), C.Y + 4.f * S(), 9.f * S(), 12.f * S(), FLinearColor(0.15f, 0.2f, 0.15f));
			Circle(FVector2D(C.X + 18.f * S(), C.Y), 7.f * S(), FLinearColor(1.f, 0.5f, 0.1f), 12);
		}
		else if (i == 1 || i == 2)
		{
			CheeseIcon(C, 15.f * S());
		}
		else
		{
			Ring(C, 14.f * S(), 4.f * S(), Sl.Color);
		}
		Text(Sl.Label, X + Sz * 0.5f, Y0 + Sz - 14.f * S(), HudColors::White, 0.5f, true, true);
		if (!Sl.Count.IsEmpty())
		{
			Circle(FVector2D(X + Sz - 6.f * S(), Y0 + 8.f * S()), 13.f * S(), FLinearColor(0.1f, 0.1f, 0.1f, 0.9f), 16);
			Text(Sl.Count, X + Sz - 6.f * S(), Y0 + 8.f * S(), HudColors::White, 0.6f, true, true);
		}
		// tecla
		RoundPanel(X + Sz * 0.5f - 18.f * S(), Y0 + Sz + 8.f * S(), 36.f * S(), 24.f * S(), 5.f * S(), FLinearColor(0.95f, 0.95f, 0.95f, 0.95f));
		Text(Sl.Key, X + Sz * 0.5f, Y0 + Sz + 20.f * S(), FLinearColor(0.08f, 0.08f, 0.08f), 0.55f, true, true);
	}
	// recarga: barra sobre o slot da arma
	if (Weapon->IsReloading())
	{
		Panel(X0, Y0 - 12.f * S(), Sz * Weapon->GetReloadProgress(), 5.f * S(), HudColors::Cheese);
	}
	if (Me->IsInvulnerable())
	{
		Text(TEXT("PROTEGIDO"), X0, Y0 - 34.f * S(), HudColors::Local, 0.7f);
	}
	(void)St;
}

void ARatHUD::DrawMinimap(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (!Me || !PlayerOwner)
	{
		return;
	}
	const float R = 105.f * S();
	const FVector2D C(Canvas->ClipX - R - 26.f * S(), Canvas->ClipY - R - 26.f * S());
	const float Range = 1900.f; // cm visíveis no raio
	const float Yaw = PlayerOwner->GetControlRotation().Yaw;
	const FVector Me3 = Me->GetActorLocation();
	auto ToMap = [&](const FVector& P)
	{
		const FVector Rel = (P - Me3).RotateAngleAxis(-Yaw - 90.f, FVector::UpVector);
		FVector2D M(Rel.X, Rel.Y);
		M *= R / Range;
		if (M.Size() > R * 0.92f) { M = M.GetSafeNormal() * R * 0.92f; }
		return C + M;
	};

	Circle(C, R + 5.f * S(), FLinearColor(0.95f, 0.95f, 0.95f, 0.9f), 40);
	Circle(C, R, FLinearColor(0.12f, 0.12f, 0.14f, 0.85f), 40);

	// Planta simplificada da Cozinha (retângulos dos móveis principais)
	struct FBoxXY { float X0, Y0, X1, Y1; FLinearColor Col; };
	static const FBoxXY Boxes[] = {
		{ -1500, -1200, 1500, 1200, FLinearColor(0.38f, 0.32f, 0.28f, 0.55f) },  // piso
		{ 1020, -1180, 1500, 500, FLinearColor(0.42f, 0.7f, 0.68f, 0.8f) },      // bancada
		{ 940, 760, 1460, 1200, FLinearColor(0.9f, 0.9f, 0.92f, 0.8f) },         // geladeira
		{ -900, -400, 300, 400, FLinearColor(0.6f, 0.38f, 0.2f, 0.8f) },         // mesa
		{ -490, 490, -110, 870, FLinearColor(0.75f, 0.42f, 0.24f, 0.8f) },       // cadeira N
		{ -490, -870, -110, -490, FLinearColor(0.75f, 0.42f, 0.24f, 0.8f) },     // cadeira S
		{ -1480, -600, -1280, -100, FLinearColor(0.78f, 0.58f, 0.36f, 0.8f) },   // prateleira
	};
	for (const FBoxXY& Bx : Boxes)
	{
		const FVector2D A = ToMap(FVector(Bx.X0, Bx.Y0, 0)), B = ToMap(FVector(Bx.X1, Bx.Y0, 0));
		const FVector2D Cc = ToMap(FVector(Bx.X1, Bx.Y1, 0)), D = ToMap(FVector(Bx.X0, Bx.Y1, 0));
		Triangle(A, B, Cc, Bx.Col);
		Triangle(A, Cc, D, Bx.Col);
	}

	// Ratos visíveis (mesma regra dos nomes: linha de visão) + portador sempre
	const FVector CamLoc = PlayerOwner->PlayerCameraManager ? PlayerOwner->PlayerCameraManager->GetCameraLocation() : Me3;
	for (ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (!Rat || Rat == Me || Rat->IsDead())
		{
			continue;
		}
		bool bShow = Rat->IsCarryingCheese();
		if (!bShow && FVector::Dist(Rat->GetActorLocation(), Me3) < Range)
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RatMinimap), false, Rat);
			Q.AddIgnoredActor(Me);
			bShow = !GetWorld()->LineTraceTestByChannel(CamLoc, Rat->GetActorLocation() + FVector(0, 0, 40), ECC_Visibility, Q);
		}
		if (bShow)
		{
			const ARatPlayerState* PS = Rat->GetPlayerState<ARatPlayerState>();
			Circle(ToMap(Rat->GetActorLocation()), 6.f * S(), PS ? PS->RatColor * 1.4f : HudColors::Enemy, 12);
		}
	}
	if (GS->Cheese)
	{
		CheeseIcon(ToMap(GS->Cheese->GetActorLocation()), 9.f * S());
	}
	// você (seta para cima)
	Triangle(C + FVector2D(0, -11.f * S()), C + FVector2D(-8.f * S(), 8.f * S()), C + FVector2D(8.f * S(), 8.f * S()), FLinearColor::White);
}

void ARatHUD::DrawCrosshair(ARatCharacter* Me)
{
	if (!Me || Me->IsDead())
	{
		return;
	}
	const float CX = Canvas->ClipX * 0.5f;
	const float CY = Canvas->ClipY * 0.5f;
	Ring(FVector2D(CX, CY), 9.f * S(), 2.f * S(), FLinearColor(1.f, 1.f, 1.f, 0.85f), 20);
	Circle(FVector2D(CX, CY), 2.f * S(), FLinearColor(1.f, 1.f, 1.f, 0.95f), 8);

	const ARatPlayerController* PC = Cast<ARatPlayerController>(PlayerOwner);
	const double Since = GetWorld()->GetTimeSeconds() - PC->GetLastHitConfirmTime();
	if (Since < 0.25)
	{
		const FLinearColor HC = PC->WasLastHitAKill() ? FLinearColor(1.f, 0.25f, 0.2f) : FLinearColor(1.f, 1.f, 1.f);
		const float O = 11.f * S(), Sz = 8.f * S();
		DrawLine(CX - O, CY - O, CX - O - Sz, CY - O - Sz, HC, 3.f);
		DrawLine(CX + O, CY - O, CX + O + Sz, CY - O - Sz, HC, 3.f);
		DrawLine(CX - O, CY + O, CX - O - Sz, CY + O + Sz, HC, 3.f);
		DrawLine(CX + O, CY + O, CX + O + Sz, CY + O + Sz, HC, 3.f);
	}
}

void ARatHUD::DrawNameplates(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (!PlayerOwner || !PlayerOwner->PlayerCameraManager)
	{
		return;
	}
	const FVector CamLoc = PlayerOwner->PlayerCameraManager->GetCameraLocation();
	const FVector CamDir = PlayerOwner->PlayerCameraManager->GetCameraRotation().Vector();
	for (ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (!Rat || Rat == Me || Rat->IsDead())
		{
			continue;
		}
		const FVector Head = Rat->GetActorLocation() + FVector(0.f, 0.f, 62.f);
		const FVector To = Head - CamLoc;
		const float Dist = To.Size();
		if (Dist > 4500.f || FVector::DotProduct(To.GetSafeNormal(), CamDir) < 0.2f)
		{
			continue;
		}
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RatNameplate), false, Rat);
		if (Me)
		{
			Q.AddIgnoredActor(Me);
		}
		if (GetWorld()->LineTraceTestByChannel(CamLoc, Head, ECC_Visibility, Q))
		{
			continue;
		}
		const FVector Screen = Project(Head, false);
		const float Sc = FMath::Clamp(1.2f - Dist / 5000.f, 0.6f, 1.f);
		const ARatPlayerState* PS = Rat->GetPlayerState<ARatPlayerState>();
		// cor do nome derivada da cor do pelo (legível), como "Bruno ▼" da referência
		FLinearColor Col = PS ? FMath::Lerp(PS->RatColor, FLinearColor(0.7f, 0.6f, 1.f), 0.55f) : HudColors::Enemy;
		if (Rat->IsCarryingCheese())
		{
			Col = HudColors::Cheese;
		}
		Text(Rat->GetDisplayName(), Screen.X, Screen.Y - 30.f * S() * Sc, Col, 0.85f * Sc, true, true);
		const float T = 9.f * S() * Sc;
		const FVector2D TopL(Screen.X - T, Screen.Y - 14.f * S() * Sc), TopR(Screen.X + T, Screen.Y - 14.f * S() * Sc), Tip(Screen.X, Screen.Y - 2.f * S() * Sc);
		Triangle(TopL + FVector2D(1.5f, 1.5f), TopR + FVector2D(1.5f, 1.5f), Tip + FVector2D(1.5f, 1.5f), FLinearColor(0, 0, 0, 0.5f));
		Triangle(TopL, TopR, Tip, Col);
		if (Rat->IsCarryingCheese())
		{
			CheeseIcon(FVector2D(Screen.X, Screen.Y - 56.f * S() * Sc), 10.f * S() * Sc);
		}
		// vida discreta
		const float BW = 54.f * S() * Sc;
		const float Frac = FMath::Clamp(Rat->GetHealth() / Rat->GetMaxHealth(), 0.f, 1.f);
		if (Frac < 0.999f)
		{
			Panel(Screen.X - BW * 0.5f, Screen.Y - 46.f * S() * Sc, BW, 4.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.5f));
			Panel(Screen.X - BW * 0.5f, Screen.Y - 46.f * S() * Sc, BW * Frac, 4.f * S(), Frac > 0.35f ? HudColors::Health : HudColors::HealthLow);
		}
	}
}

void ARatHUD::DrawCheeseMarker(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	const ACheese* Cheese = GS->Cheese;
	if (!Cheese || !Cheese->IsFree() || !PlayerOwner || !PlayerOwner->PlayerCameraManager)
	{
		return;
	}
	const FVector Loc = Cheese->GetActorLocation() + FVector(0.f, 0.f, 60.f);
	const FVector CamLoc = PlayerOwner->PlayerCameraManager->GetCameraLocation();
	const FRotator CamRot = PlayerOwner->PlayerCameraManager->GetCameraRotation();
	const FVector Local = CamRot.UnrotateVector(Loc - CamLoc);
	const float Dist = FVector::Dist(Loc, Me ? Me->GetActorLocation() : CamLoc) / 100.f;
	const float CX = Canvas->ClipX * 0.5f;
	const float CY = Canvas->ClipY * 0.5f;
	const FVector Screen = Project(Loc, false);
	const float Margin = 70.f * S();
	const bool bOnScreen = Local.X > 0.f && Screen.X > Margin && Screen.X < Canvas->ClipX - Margin && Screen.Y > Margin && Screen.Y < Canvas->ClipY - Margin;
	const float Pulse = 1.f + 0.12f * FMath::Sin(GetWorld()->GetTimeSeconds() * 5.f);
	if (bOnScreen)
	{
		CheeseIcon(FVector2D(Screen.X, Screen.Y - 18.f * S()), 13.f * S() * Pulse);
		Text(FString::Printf(TEXT("%.0f m"), Dist), Screen.X, Screen.Y + 4.f * S(), HudColors::Cheese, 0.7f, true, true);
	}
	else
	{
		FVector2D Dir(Local.Y, -Local.Z);
		if (Dir.IsNearlyZero())
		{
			Dir = FVector2D(0.f, 1.f);
		}
		Dir.Normalize();
		const float Rr = FMath::Min(Canvas->ClipX, Canvas->ClipY) * 0.4f;
		const FVector2D P(CX + Dir.X * Rr, CY + Dir.Y * Rr);
		const FVector2D Perp(-Dir.Y, Dir.X);
		Triangle(P + Dir * 22.f * S(), P + Perp * 12.f * S(), P - Perp * 12.f * S(), HudColors::Cheese);
		CheeseIcon(P - Dir * 18.f * S(), 10.f * S());
	}
}

void ARatHUD::DrawFeed(const ARatuchoGameState* GS)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const TArray<FRatFeedEntry>& Feed = GS->GetFeed();
	float Y = 64.f * S();
	const float X = Canvas->ClipX - 26.f * S();
	int32 Shown = 0;
	for (int32 i = Feed.Num() - 1; i >= 0 && Shown < 5; --i)
	{
		const double Age = Now - Feed[i].Time;
		if (Age > 6.0)
		{
			continue;
		}
		const float Alpha = Age > 5.0 ? static_cast<float>(6.0 - Age) : 1.f;
		FLinearColor C = Feed[i].Color;
		C.A = Alpha;
		const FVector2D TS = Measure(Feed[i].Text, 0.72f);
		RoundPanel(X - TS.X - 22.f * S(), Y - 4.f * S(), TS.X + 26.f * S(), TS.Y + 8.f * S(), 8.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.5f * Alpha));
		Text(Feed[i].Text, X - TS.X - 9.f * S(), Y, C, 0.72f);
		Y += TS.Y + 12.f * S();
		++Shown;
	}
}

void ARatHUD::DrawHints(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (!Me || Me->IsDead())
	{
		return;
	}
	const float CX = Canvas->ClipX * 0.5f;
	float Y = Canvas->ClipY * 0.66f;
	if (const ACheese* Cheese = GS->Cheese)
	{
		if (Cheese->IsFree() && FVector::Dist(Me->GetActorLocation(), Cheese->GetActorLocation()) <= Cheese->PickupRange)
		{
			Text(TEXT("[E]  Pegar o queijo"), CX, Y, HudColors::Cheese, 1.2f, true, true);
			Y += 40.f * S();
		}
	}
	// Dica de escalada (substitui as faixas verdes do greybox)
	const URatMovementComponent* Move = Me->GetRatMovement();
	if (Move && Move->IsClimbing())
	{
		Text(TEXT("W/S subir e descer  •  Espaço pular da parede"), CX, Y, FLinearColor(0.7f, 1.f, 0.7f), 0.75f, true, true);
	}
	else
	{
		const UCapsuleComponent* Cap = Me->GetCapsuleComponent();
		for (const AClimbVolume* V : TActorRange<AClimbVolume>(GetWorld()))
		{
			if (V && V->ContainsCapsule(Me->GetActorLocation(), Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight()))
			{
				Text(TEXT("Empurre contra a superfície para ESCALAR"), CX, Y, FLinearColor(0.7f, 1.f, 0.7f), 0.75f, true, true);
				break;
			}
		}
	}
	Text(TEXT("TAB ranking  •  ESC menu"), CX, Canvas->ClipY - 20.f * S(), HudColors::Dim, 0.55f, true, true);
}

void ARatHUD::DrawDeathOverlay(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (Me && !Me->IsDead())
	{
		return;
	}
	Panel(0.f, 0.f, Canvas->ClipX, Canvas->ClipY, FLinearColor(0.3f, 0.f, 0.f, 0.25f));
	const FString Who = GS->LocalKilledBy.IsEmpty() ? TEXT("Você foi eliminado!") : FString::Printf(TEXT("%s eliminou você!"), *GS->LocalKilledBy);
	Text(Who, Canvas->ClipX * 0.5f, Canvas->ClipY * 0.38f, FLinearColor(1.f, 0.5f, 0.45f), 2.0f, true, true);
	const float Left = FMath::Max(0.f, GS->RespawnDelay - static_cast<float>(GetWorld()->GetTimeSeconds() - GS->LocalDeathTime));
	Text(FString::Printf(TEXT("Reaparecendo em %.1f s"), Left), Canvas->ClipX * 0.5f, Canvas->ClipY * 0.46f, HudColors::White, 1.0f, true, true);
}

void ARatHUD::DrawScoreboard(const ARatuchoGameState* GS, const FString& Title, float TopY)
{
	const TArray<ARatPlayerState*> Ranking = GetRanking(GS);
	const ARatPlayerState* Carrier = GS->GetCheeseCarrierState();
	const APlayerState* LocalPS = PlayerOwner ? PlayerOwner->PlayerState : nullptr;
	const float W = 820.f * S();
	const float RowH = 48.f * S();
	const float X = Canvas->ClipX * 0.5f - W * 0.5f;
	const float H = (Ranking.Num() + 2) * RowH + 24.f * S();
	RoundPanel(X, TopY, W, H, 18.f * S(), FLinearColor(0.05f, 0.04f, 0.04f, 0.86f));
	Text(Title, Canvas->ClipX * 0.5f, TopY + 26.f * S(), HudColors::Cheese, 1.15f, true, true);
	float Y = TopY + RowH + 10.f * S();
	Text(TEXT("#"), X + 24.f * S(), Y, HudColors::Dim, 0.7f);
	Text(TEXT("RATO"), X + 110.f * S(), Y, HudColors::Dim, 0.7f);
	Text(TEXT("ELIMINAÇÕES"), X + 420.f * S(), Y, HudColors::Dim, 0.7f);
	Text(TEXT("MORTES"), X + 560.f * S(), Y, HudColors::Dim, 0.7f);
	Text(TEXT("QUEIJO"), X + 680.f * S(), Y, HudColors::Dim, 0.7f);
	Y += RowH * 0.7f;
	for (int32 i = 0; i < Ranking.Num(); ++i)
	{
		const ARatPlayerState* PS = Ranking[i];
		const bool bLocal = PS == LocalPS;
		const bool bCarrier = PS == Carrier;
		if (bCarrier || bLocal)
		{
			RoundPanel(X + 10.f * S(), Y - 4.f * S(), W - 20.f * S(), RowH - 6.f * S(), 10.f * S(), bCarrier ? FLinearColor(1.f, 0.78f, 0.1f, 0.28f) : FLinearColor(0.3f, 0.95f, 0.45f, 0.18f));
		}
		const FLinearColor C = bCarrier ? HudColors::Cheese : (bLocal ? HudColors::Local : HudColors::White);
		FString Name = bLocal ? FString::Printf(TEXT("%s (você)"), *PS->GetPlayerName()) : PS->GetPlayerName();
		if (PS->IsABot() && !PS->Trait.IsEmpty())
		{
			Name += FString::Printf(TEXT("  · %s"), *PS->Trait);
		}
		Text(FString::Printf(TEXT("%dº"), i + 1), X + 24.f * S(), Y + 6.f * S(), C, 0.85f);
		RatAvatar(FVector2D(X + 85.f * S(), Y + RowH * 0.4f), 15.f * S(), PS->RatColor, bLocal);
		Text(Name, X + 110.f * S(), Y + 6.f * S(), C, 0.8f);
		Text(FString::FromInt(PS->Kills), X + 470.f * S(), Y + 6.f * S(), C, 0.85f);
		Text(FString::FromInt(PS->Deaths), X + 590.f * S(), Y + 6.f * S(), C, 0.85f);
		if (bCarrier)
		{
			CheeseIcon(FVector2D(X + 695.f * S(), Y + RowH * 0.4f), 11.f * S());
			Text(TEXT("COM O QUEIJO"), X + 712.f * S(), Y + 8.f * S(), HudColors::Cheese, 0.6f);
		}
		else
		{
			Text(TEXT("sem queijo"), X + 680.f * S(), Y + 8.f * S(), HudColors::Dim, 0.6f);
		}
		Y += RowH;
	}
	Text(TEXT("Eliminações não decidem a vitória: vence quem estiver com o queijo quando o tempo acabar."), Canvas->ClipX * 0.5f, TopY + H + 18.f * S(), HudColors::Dim, 0.65f, true, true);
}

void ARatHUD::DrawEndScreen(const ARatuchoGameState* GS)
{
	Panel(0.f, 0.f, Canvas->ClipX, Canvas->ClipY, FLinearColor(0.f, 0.f, 0.f, 0.45f));
	const float CX = Canvas->ClipX * 0.5f;
	const APlayerState* LocalPS = PlayerOwner ? PlayerOwner->PlayerState : nullptr;
	if (GS->Winner)
	{
		const bool bMe = GS->Winner == LocalPS;
		CheeseIcon(FVector2D(CX, Canvas->ClipY * 0.05f), 26.f * S());
		Text(bMe ? TEXT("VOCÊ VENCEU!") : FString::Printf(TEXT("%s VENCEU!"), *GS->Winner->GetPlayerName().ToUpper()), CX, Canvas->ClipY * 0.11f, HudColors::Cheese, 2.6f, true, true);
		Text(TEXT("Terminou a rodada com o queijo."), CX, Canvas->ClipY * 0.11f + 46.f * S(), HudColors::White, 1.0f, true, true);
	}
	else
	{
		Text(TEXT("NINGUÉM VENCEU"), CX, Canvas->ClipY * 0.1f, FLinearColor(1.f, 0.5f, 0.4f), 2.6f, true, true);
		Text(TEXT("O queijo ficou livre quando o tempo acabou — todos perderam."), CX, Canvas->ClipY * 0.1f + 46.f * S(), HudColors::White, 1.0f, true, true);
	}
	DrawScoreboard(GS, TEXT("RANKING FINAL"), Canvas->ClipY * 0.2f);
}
