#include "UI/RatHUD.h"

#include "AI/RatCat.h"
#include "Camera/PlayerCameraManager.h"
#include "CanvasItem.h"
#include "Characters/RatCharacter.h"
#include "Characters/RatMovementComponent.h"
#include "Combat/RatWeaponComponent.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/SceneCapture2D.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "RenderingThread.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Game/RatuchoGameState.h"
#include "Gameplay/Cheese.h"
#include "Gameplay/RatVehicle.h"
#include "Player/RatPlayerController.h"
#include "Player/RatPlayerState.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"
#include "UI/RatSfx.h"
#include "UObject/ConstructorHelpers.h"
#include "World/RatTunnel.h"

namespace HudColors
{
	const FLinearColor Cheese(1.f, 0.8f, 0.12f);
	const FLinearColor CheeseDark(0.85f, 0.5f, 0.04f);
	const FLinearColor Card(0.05f, 0.045f, 0.06f, 0.66f);
	const FLinearColor White(1.f, 1.f, 1.f);
	const FLinearColor Dim(0.78f, 0.76f, 0.74f);
	const FLinearColor Health(0.36f, 0.93f, 0.38f);
	const FLinearColor HealthMid(1.f, 0.78f, 0.2f);
	const FLinearColor HealthLow(0.96f, 0.3f, 0.25f);
	const FLinearColor Local(0.36f, 0.95f, 0.45f);
	const FLinearColor Enemy(0.75f, 0.45f, 1.f);
	const FLinearColor Carrier(1.f, 0.62f, 0.2f);
}

static FString FormatTime(float Seconds)
{
	const int32 T = FMath::CeilToInt(FMath::Max(0.f, Seconds));
	return FString::Printf(TEXT("%02d:%02d"), T / 60, T % 60);
}

static FLinearColor HealthColor(float Frac)
{
	return Frac > 0.6f ? HudColors::Health : (Frac > 0.3f ? HudColors::HealthMid : HudColors::HealthLow);
}

ARatHUD::ARatHUD()
{
	static ConstructorHelpers::FObjectFinder<UTexture2D> Logo(TEXT("/Game/Ratucho/UI/Textures/T_Logo_Ratazana.T_Logo_Ratazana"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> PPip(TEXT("/Game/Ratucho/UI/Textures/T_Portrait_Pip.T_Portrait_Pip"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> PNeve(TEXT("/Game/Ratucho/UI/Textures/T_Portrait_Neve.T_Portrait_Neve"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> PVovo(TEXT("/Game/Ratucho/UI/Textures/T_Portrait_Vovo.T_Portrait_Vovo"));
	static ConstructorHelpers::FObjectFinder<UFont> Roboto(TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	UIFont = Roboto.Object;
	LogoTex = Logo.Object;
	static ConstructorHelpers::FObjectFinder<UTexture2D> I0(RatuchoDefaults::WeaponArt(ERatWeaponType::CheesePistol).IconPath);
	static ConstructorHelpers::FObjectFinder<UTexture2D> I1(RatuchoDefaults::WeaponArt(ERatWeaponType::Rifle).IconPath);
	static ConstructorHelpers::FObjectFinder<UTexture2D> I2(RatuchoDefaults::WeaponArt(ERatWeaponType::KetchupCannon).IconPath);
	static ConstructorHelpers::FObjectFinder<UTexture2D> I3(RatuchoDefaults::WeaponArt(ERatWeaponType::GooGun).IconPath);
	WeaponIcons = { I0.Object, I1.Object, I2.Object, I3.Object };
	static ConstructorHelpers::FObjectFinder<UTexture2D> UTimer(TEXT("/Game/Ratucho/UI/Textures/T_UI_TimerWood.T_UI_TimerWood"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> UPlate(TEXT("/Game/Ratucho/UI/Textures/T_UI_CheesePlateWood.T_UI_CheesePlateWood"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> UPlayers(TEXT("/Game/Ratucho/UI/Textures/T_UI_PlayersWood.T_UI_PlayersWood"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> UPin(TEXT("/Game/Ratucho/UI/Textures/T_UI_Pin.T_UI_Pin"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> UCheese(TEXT("/Game/Ratucho/UI/Textures/T_UI_Cheese.T_UI_Cheese"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> UArrow(TEXT("/Game/Ratucho/UI/Textures/T_UI_Arrow.T_UI_Arrow"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> UFrame(TEXT("/Game/Ratucho/UI/Textures/T_UI_MapFrame.T_UI_MapFrame"));
	TimerTex = UTimer.Object; CheesePlateTex = UPlate.Object; PlayersTex = UPlayers.Object; PinTex = UPin.Object;
	CheeseTex = UCheese.Object; ArrowTex = UArrow.Object; MapFrameTex = UFrame.Object;
	PortraitTex = { PPip.Object, PNeve.Object, PVovo.Object };
	static ConstructorHelpers::FObjectFinder<UTexture2D> PHealth(TEXT("/Game/Ratucho/UI/Textures/T_P_HealthCard.T_P_HealthCard"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> PPlayers(TEXT("/Game/Ratucho/UI/Textures/T_P_Players.T_P_Players"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> PObjective(TEXT("/Game/Ratucho/UI/Textures/T_P_Objective.T_P_Objective"));
	static ConstructorHelpers::FObjectFinder<UTexture2D> PTip(TEXT("/Game/Ratucho/UI/Textures/T_P_Tip.T_P_Tip"));
	HealthCardTex = PHealth.Object; PlayersCardTex = PPlayers.Object; ObjectiveTex = PObjective.Object; TipTex = PTip.Object;
}

// ============================================================================
// Primitivas
// ============================================================================

FSlateFontInfo ARatHUD::Font(float Scale, bool bBold) const
{
	const int32 Size = FMath::Max(6, FMath::RoundToInt(15.f * Scale * UIScale));
	// O Canvas precisa de um UFont "runtime" como FontObject (só a fonte composta do Slate não desenha nada).
	FSlateFontInfo F = UIFont ? FSlateFontInfo(UIFont.Get(), Size, bBold ? FName("Bold") : FName("Regular"))
	                          : FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", Size);
	F.OutlineSettings.OutlineSize = FMath::Max(1, FMath::RoundToInt(1.6f * UIScale * FMath::Min(1.2f, Scale)));
	F.OutlineSettings.OutlineColor = FLinearColor(0.02f, 0.015f, 0.01f, 0.9f);
	return F;
}

void ARatHUD::Text(const FString& Str, float X, float Y, const FLinearColor& Color, float Scale, bool bCenterX, bool bCenterY, bool bBold)
{
	if (!Canvas || Str.IsEmpty())
	{
		return;
	}
	const FSlateFontInfo F = Font(Scale, bBold);
	FVector2D Pos(X, Y);
	const FVector2D Sz = Measure(Str, Scale, bBold);
	if (bCenterX) Pos.X -= Sz.X * 0.5f;
	if (bCenterY) Pos.Y -= Sz.Y * 0.5f;
	FCanvasTextItem Item(Pos, FText::FromString(Str), F, Color);
	Item.BlendMode = SE_BLEND_Translucent;
	Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.4f), FVector2D(1.f, 2.f) * UIScale);
	Canvas->DrawItem(Item);
}

FVector2D ARatHUD::Measure(const FString& Str, float Scale, bool bBold) const
{
	if (!FSlateApplication::IsInitialized())
	{
		return FVector2D(Str.Len() * 9.f * Scale * UIScale, 18.f * Scale * UIScale);
	}
	const TSharedRef<FSlateFontMeasure> M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	return M->Measure(Str, Font(Scale, bBold));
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

void ARatHUD::Poly(const TArray<FVector2D>& Pts, const FLinearColor& Color)
{
	if (Pts.Num() < 3)
	{
		return;
	}
	TArray<FCanvasUVTri> List;
	for (int32 i = 1; i + 1 < Pts.Num(); ++i)
	{
		FCanvasUVTri T;
		T.V0_Pos = Pts[0]; T.V1_Pos = Pts[i]; T.V2_Pos = Pts[i + 1];
		T.V0_Color = T.V1_Color = T.V2_Color = Color;
		List.Add(T);
	}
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
	// um único polígono (sem sobreposição: a transparência fica uniforme)
	TArray<FVector2D> Pts;
	const FVector2D Cs[4] = { {X + W - R, Y + R}, {X + W - R, Y + H - R}, {X + R, Y + H - R}, {X + R, Y + R} };
	const float Start[4] = { -0.5f * PI, 0.f, 0.5f * PI, PI };
	for (int32 k = 0; k < 4; ++k)
	{
		for (int32 i = 0; i <= 6; ++i)
		{
			const float A = Start[k] + 0.5f * PI * i / 6.f;
			Pts.Add(Cs[k] + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R);
		}
	}
	Poly(Pts, Color);
}

void ARatHUD::Pill(float X, float Y, float W, float H, const FLinearColor& Fill, const FLinearColor& Border)
{
	const float R = FMath::Min(H * 0.5f, 18.f * S());
	RoundPanel(X + 2.f * S(), Y + 3.f * S(), W, H, R, FLinearColor(0.f, 0.f, 0.f, 0.22f)); // sombra
	RoundPanel(X - 1.5f * S(), Y - 1.5f * S(), W + 3.f * S(), H + 3.f * S(), R + 1.5f * S(), Border);
	RoundPanel(X, Y, W, H, R, Fill);
}

void ARatHUD::Bar(float X, float Y, float W, float H, float Frac, const FLinearColor& Fill)
{
	RoundPanel(X, Y, W, H, H * 0.5f, FLinearColor(0.f, 0.f, 0.f, 0.55f));
	Frac = FMath::Clamp(Frac, 0.f, 1.f);
	if (Frac > 0.01f)
	{
		const float FW = FMath::Max(H, W * Frac);
		RoundPanel(X, Y, FW, H, H * 0.5f, Fill);
		RoundPanel(X + H * 0.3f, Y + H * 0.15f, FMath::Max(0.f, FW - H * 0.6f), H * 0.3f, H * 0.15f, FLinearColor(1.f, 1.f, 1.f, 0.28f)); // brilho
	}
}

void ARatHUD::Tex(UTexture2D* T, float X, float Y, float W, float H, const FLinearColor& Tint)
{
	if (!T || !T->GetResource())
	{
		return;
	}
	FCanvasTileItem Item(FVector2D(X, Y), T->GetResource(), FVector2D(W, H), Tint);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void ARatHUD::TexRot(UTexture2D* T, const FVector2D& C, float W, float H, float AngleDeg, const FLinearColor& Tint)
{
	if (!T || !T->GetResource())
	{
		return;
	}
	FCanvasTileItem Item(C - FVector2D(W, H) * 0.5f, T->GetResource(), FVector2D(W, H), Tint);
	Item.BlendMode = SE_BLEND_Translucent;
	Item.Rotation = FRotator(0.f, AngleDeg, 0.f);
	Item.PivotPoint = FVector2D(0.5f, 0.5f);
	Canvas->DrawItem(Item);
}

UTexture2D* ARatHUD::PortraitTexture(ERatCharacterType Type) const
{
	const int32 I = static_cast<int32>(Type);
	return PortraitTex.IsValidIndex(I) ? PortraitTex[I].Get() : nullptr;
}

void ARatHUD::Portrait(const FVector2D& C, float R, const ARatPlayerState* PS, const FLinearColor& RingColor, bool bDim)
{
	const float Th = FMath::Max(2.f, R * 0.14f);
	Circle(C + FVector2D(1.f, 2.f) * S(), R + Th, FLinearColor(0.f, 0.f, 0.f, 0.3f), 32);
	Circle(C, R + Th, bDim ? FLinearColor(0.5f, 0.5f, 0.5f) : RingColor, 32);
	// fundo em dois tons (luz vindo de cima), puxado para a cor do anel
	const FLinearColor Base = FMath::Lerp(bDim ? FLinearColor(0.3f, 0.3f, 0.3f) : RingColor, FLinearColor(0.12f, 0.1f, 0.18f), 0.62f);
	Circle(C, R, Base, 32);
	Circle(C + FVector2D(0.f, -R * 0.25f), R * 0.72f, FMath::Lerp(Base, FLinearColor::White, 0.12f), 28);
	UTexture2D* T = PS ? PortraitTexture(PS->Character) : nullptr;
	if (T)
	{
		Tex(T, C.X - R, C.Y - R, R * 2.f, R * 2.f, bDim ? FLinearColor(0.45f, 0.45f, 0.45f, 0.9f) : FLinearColor::White);
	}
	else
	{
		Circle(C, R * 0.6f, PS ? PS->RatColor : FLinearColor(0.6f, 0.5f, 0.4f), 20);
	}
}

void ARatHUD::CheeseIcon(const FVector2D& C, float Sz)
{
	if (CheeseTex && CheeseTex->GetResource())
	{
		// queijo 3D do kit RATAZANA (256 x 201)
		const float W = Sz * 2.4f, H = W * 201.f / 256.f;
		Tex(CheeseTex, C.X - W * 0.5f, C.Y - H * 0.5f, W, H);
		return;
	}
	// cunha de queijo: face superior clara, frente amarela, lateral escura, furinhos
	const FVector2D L = C + FVector2D(-Sz, Sz * 0.55f), Rr = C + FVector2D(Sz, Sz * 0.55f), Tp = C + FVector2D(Sz * 0.55f, -Sz * 0.75f);
	Triangle(L + FVector2D(2, 2) * S(), Rr + FVector2D(2, 2) * S(), Tp + FVector2D(2, 2) * S(), FLinearColor(0, 0, 0, 0.35f));
	Triangle(L, Rr, Tp, HudColors::CheeseDark);
	Triangle(L + FVector2D(Sz * 0.1f, -Sz * 0.08f), Rr + FVector2D(-Sz * 0.1f, -Sz * 0.08f), Tp + FVector2D(0, Sz * 0.12f), HudColors::Cheese);
	Circle(C + FVector2D(Sz * 0.25f, Sz * 0.05f), Sz * 0.15f, HudColors::CheeseDark, 10);
	Circle(C + FVector2D(-Sz * 0.32f, Sz * 0.28f), Sz * 0.11f, HudColors::CheeseDark, 10);
	Circle(C + FVector2D(Sz * 0.5f, Sz * 0.35f), Sz * 0.08f, HudColors::CheeseDark, 8);
}

void ARatHUD::ClockIcon(const FVector2D& C, float R)
{
	Circle(C, R * 1.08f, FLinearColor(0.08f, 0.08f, 0.08f));
	Circle(C, R * 0.86f, FLinearColor(0.97f, 0.97f, 0.95f));
	Panel(C.X - R * 0.22f, C.Y - R * 1.42f, R * 0.44f, R * 0.3f, FLinearColor(0.08f, 0.08f, 0.08f));
	Panel(C.X - R * 0.08f, C.Y - R * 1.15f, R * 0.16f, R * 0.2f, FLinearColor(0.08f, 0.08f, 0.08f));
	DrawLine(C.X, C.Y, C.X, C.Y - R * 0.6f, FLinearColor(0.1f, 0.1f, 0.1f), 2.2f * S());
	DrawLine(C.X, C.Y, C.X + R * 0.42f, C.Y + R * 0.1f, FLinearColor(0.85f, 0.15f, 0.1f), 2.f * S());
	Circle(C, R * 0.12f, FLinearColor(0.1f, 0.1f, 0.1f), 8);
}

void ARatHUD::HeartIcon(const FVector2D& C, float R, const FLinearColor& Color)
{
	Circle(C + FVector2D(-R * 0.45f, -R * 0.2f), R * 0.52f, Color, 14);
	Circle(C + FVector2D(R * 0.45f, -R * 0.2f), R * 0.52f, Color, 14);
	Triangle(C + FVector2D(-R * 0.95f, -R * 0.02f), C + FVector2D(R * 0.95f, -R * 0.02f), C + FVector2D(0.f, R * 0.95f), Color);
	Circle(C + FVector2D(-R * 0.5f, -R * 0.35f), R * 0.16f, FLinearColor(1.f, 1.f, 1.f, 0.5f), 8);
}

void ARatHUD::Crown(const FVector2D& C, float W)
{
	const FLinearColor Gold(1.f, 0.8f, 0.15f), Dark(0.75f, 0.45f, 0.05f);
	const float H = W * 0.55f;
	Panel(C.X - W * 0.5f, C.Y + H * 0.2f, W, H * 0.3f, Dark);
	Triangle(C + FVector2D(-W * 0.5f, H * 0.25f), C + FVector2D(-W * 0.15f, H * 0.25f), C + FVector2D(-W * 0.45f, -H * 0.5f), Gold);
	Triangle(C + FVector2D(-W * 0.2f, H * 0.25f), C + FVector2D(W * 0.2f, H * 0.25f), C + FVector2D(0.f, -H * 0.65f), Gold);
	Triangle(C + FVector2D(W * 0.15f, H * 0.25f), C + FVector2D(W * 0.5f, H * 0.25f), C + FVector2D(W * 0.45f, -H * 0.5f), Gold);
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

FLinearColor ARatHUD::AccentFor(const ARatPlayerState* PS) const
{
	if (!PS)
	{
		return HudColors::Enemy;
	}
	if (PlayerOwner && PS == PlayerOwner->PlayerState)
	{
		return HudColors::Local;
	}
	static const FLinearColor Palette[] = {
		FLinearColor(0.3f, 0.62f, 1.f), FLinearColor(0.76f, 0.46f, 1.f), FLinearColor(1.f, 0.6f, 0.2f), FLinearColor(1.f, 0.45f, 0.7f),
		FLinearColor(0.3f, 0.9f, 0.95f), FLinearColor(1.f, 0.38f, 0.32f), FLinearColor(0.85f, 0.95f, 0.3f) };
	// índice de entrada na partida (estável e igual em todas as máquinas o suficiente para cores)
	int32 Idx = 0;
	if (const AGameStateBase* GSB = GetWorld()->GetGameState())
	{
		int32 k = 0;
		for (const APlayerState* P : GSB->PlayerArray)
		{
			if (P == PS) { Idx = k; break; }
			if (P && !(PlayerOwner && P == PlayerOwner->PlayerState)) { ++k; }
		}
	}
	return Palette[Idx % UE_ARRAY_COUNT(Palette)];
}

ARatCharacter* ARatHUD::PawnOf(const ARatPlayerState* PS) const
{
	return PS ? Cast<ARatCharacter>(PS->GetPawn()) : nullptr;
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
	UIScale = FMath::Clamp(Canvas->ClipY / 1080.f * 1.5f, 0.9f, 2.8f);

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

	// a mira (e a luneta do rifle, que escurece a tela) vem primeiro: a interface fica por cima dela
	const bool bScoped = Me && !Me->IsDead() && Me->IsAiming() && Me->GetWeapon() && Me->GetWeapon()->GetWeaponType() == ERatWeaponType::Rifle;
	DrawCrosshair(Me);
	if (!bScoped)
	{
		DrawNameplates(GS, Me);
		if (!(Me && Me->IsDead()))   // morto: a tela é do killcam e do "Fulano eliminou você"
		{
			DrawCheeseMarker(GS, Me);
		}
	}
	// Tab: o ranking abre à esquerda (lista completa com eliminações), sem cobrir o centro da tela
	DrawLogoAndPlayers(GS, Me, PC->IsScoreboardHeld());   // ranking lateral só com Tab segurado
	DrawTimerAndCheese(GS, Me);
	DrawStatusCard(Me);
	DrawWeapons(Me);
	DrawMinimap(GS, Me);
	DrawObjectiveAndTip(GS, Me);
	DrawFeed(GS);
	DrawHints(GS, Me);
	DrawKillBanner(GS);
	DrawDeathOverlay(GS, Me);
}

void ARatHUD::DrawKillBanner(const ARatuchoGameState* GS)
{
	const float Age = static_cast<float>(GetWorld()->GetTimeSeconds() - GS->BannerTime);
	const float Dur = GS->BannerMedal.IsEmpty() ? 1.8f : 2.6f;
	if (Age < 0.f || Age > Dur)
	{
		return;
	}
	// entra "estourando" (escala 1.5 -> 1 com um quique) e some no fim
	const float In = FMath::Clamp(Age / 0.18f, 0.f, 1.f);
	const float Pop = 1.f + 0.5f * (1.f - In) * (1.f - In) + 0.06f * FMath::Sin(In * PI);
	const float Alpha = FMath::Clamp((Dur - Age) / 0.4f, 0.f, 1.f) * FMath::Clamp(Age / 0.06f, 0.f, 1.f);
	const float CX = Canvas->ClipX * 0.5f;
	// morto (o ketchup ainda voando elimina alguém): desce a faixa para não cobrir o "Fulano eliminou você"
	const ARatCharacter* MeRat = PlayerOwner ? Cast<ARatCharacter>(PlayerOwner->GetPawn()) : nullptr;
	float Y = Canvas->ClipY * ((MeRat && MeRat->IsDead()) ? 0.5f : 0.29f);
	if (!GS->BannerMedal.IsEmpty())
	{
		const float MS = 1.45f * Pop;
		const FVector2D TS = Measure(GS->BannerMedal, MS);
		Pill(CX - TS.X * 0.5f - 30.f * S(), Y - TS.Y * 0.5f - 8.f * S(), TS.X + 60.f * S(), TS.Y + 16.f * S(),
			FLinearColor(0.35f, 0.12f, 0.02f, 0.78f * Alpha), FLinearColor(1.f, 0.8f, 0.2f, 0.8f * Alpha));
		// brilho que passa pela faixa
		const float Sweep = FMath::Fmod(Age * 1.6f, 1.6f) - 0.3f;
		if (Sweep > 0.f && Sweep < 1.f)
		{
			Panel(CX - TS.X * 0.5f - 30.f * S() + (TS.X + 60.f * S()) * Sweep, Y - TS.Y * 0.5f - 8.f * S(), 14.f * S(), TS.Y + 16.f * S(), FLinearColor(1.f, 0.95f, 0.7f, 0.25f * Alpha));
		}
		Text(GS->BannerMedal, CX + 2.f * S(), Y + 2.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.6f * Alpha), MS, true, true);
		Text(GS->BannerMedal, CX, Y, FLinearColor(1.f, 0.82f, 0.18f, Alpha), MS, true, true);
		Y += TS.Y * 0.5f + 34.f * S();
	}
	const FString Line = GS->BannerCount > 1 ? FString::Printf(TEXT("ELIMINOU  %s   x%d"), *GS->BannerVictim.ToUpper(), GS->BannerCount)
		: FString::Printf(TEXT("ELIMINOU  %s"), *GS->BannerVictim.ToUpper());
	const float LS = 0.95f * (GS->BannerMedal.IsEmpty() ? Pop : 1.f);
	const FVector2D LT = Measure(Line, LS);
	Pill(CX - LT.X * 0.5f - 22.f * S(), Y - LT.Y * 0.5f - 6.f * S(), LT.X + 44.f * S(), LT.Y + 12.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.55f * Alpha),
		FLinearColor(1.f, 0.35f, 0.3f, 0.6f * Alpha));
	Text(Line, CX, Y, FLinearColor(1.f, 0.42f, 0.36f, Alpha), LS, true, true);
	if (GS->bBannerHead && !GS->BannerMedal.StartsWith(TEXT("NA CABE")))
	{
		Text(TEXT("NA CABEÇA!"), CX, Y + LT.Y * 0.5f + 18.f * S(), FLinearColor(1.f, 0.9f, 0.3f, Alpha), 0.7f, true, true);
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
	// música de ação durante a rodada (some devagar no fim)
	const bool bWantMusic = GS->Phase == ERatMatchPhase::InProgress;
	if (bWantMusic && !MusicComp)
	{
		if (USoundBase* M = RatSfx::MatchMusic())
		{
			MusicComp = UGameplayStatics::SpawnSound2D(this, M, 0.32f, 1.f, 0.f, nullptr, false, false);
			if (MusicComp) { MusicComp->FadeIn(1.5f, 0.32f); }
		}
	}
	else if (!bWantMusic && MusicComp)
	{
		MusicComp->FadeOut(2.f, 0.f);
		MusicComp = nullptr;
	}
	const int32 Cd = FMath::CeilToInt(GS->GetPhaseTimeRemaining());
	const bool bBeep = (GS->Phase == ERatMatchPhase::Warmup) || (GS->Phase == ERatMatchPhase::InProgress && Cd <= 10);
	if (bBeep && Cd != LastCountdown && Cd > 0)
	{
		RatSfx::PlayCue(this, ERatSfx::Countdown);
	}
	LastCountdown = Cd;
}

void ARatHUD::DrawLogoAndPlayers(const ARatuchoGameState* GS, ARatCharacter* Me, bool bExpanded)
{
	const float X = 18.f * S();
	// Logo (textura 3D renderizada no Blender); sem ela, texto
	if (LogoTex)
	{
		const float LW = 250.f * S();
		Tex(LogoTex, X - 6.f * S(), 2.f * S(), LW, LW * 340.f / 1024.f);
	}
	else
	{
		Text(TEXT("RATAZANA"), X, 10.f * S(), HudColors::Cheese, 2.0f);
	}

	// Ranking no estilo da referência: retrato com anel, nome grande, posição em destaque à direita;
	// só "Você" tem a barra de vida. Normal: 4 primeiros (+ você). Tab: todos, com eliminações/quedas.
	const TArray<ARatPlayerState*> Ranking = GetRanking(GS);
	const APlayerState* LocalPS = PlayerOwner ? PlayerOwner->PlayerState : nullptr;
	const ARatPlayerState* Carrier = GS->GetCheeseCarrierState();
	TArray<int32> Rows;
	if (!bExpanded)
	{
		return; // sem Tab: só o logo; o ranking aparece ao segurar Tab
	}
	for (int32 i = 0; i < Ranking.Num(); ++i)
	{
		Rows.Add(i);
	}
	bExpanded = false; // formato compacto (nome, posição; a sua vida) — o formato largo antigo deixa de existir
	const float RowH = 50.f * S();
	const float W = (bExpanded ? 300.f : 236.f) * S();
	float Y = 90.f * S();
	// fundo: faixa escura suave atrás da lista (sem "caixinhas" por linha)
	RoundPanel(X - 8.f * S(), Y - 6.f * S(), W + 16.f * S(), Rows.Num() * RowH + 12.f * S() + (bExpanded ? 24.f * S() : 0.f), 16.f * S(),
		FLinearColor(0.03f, 0.02f, 0.02f, bExpanded ? 0.55f : 0.32f));
	if (bExpanded)
	{
		Text(TEXT("RANKING"), X + 4.f * S(), Y + 4.f * S(), HudColors::Cheese, 0.7f);
		Text(TEXT("elim.  quedas"), X + W - 8.f * S() - Measure(TEXT("elim.  quedas"), 0.55f, false).X, Y + 6.f * S(), HudColors::Dim, 0.55f, false, false, false);
		Y += 24.f * S();
	}
	for (int32 i : Rows)
	{
		const ARatPlayerState* PS = Ranking[i];
		const bool bLocal = PS == LocalPS;
		const bool bCarrier = PS == Carrier;
		const ARatCharacter* Pawn = bLocal ? Me : PawnOf(PS);
		const bool bDead = !Pawn || Pawn->IsDead();
		const float CY = Y + RowH * 0.5f;
		const float PR = 21.f * S();
		const FVector2D PC(X + PR + 2.f * S(), CY);
		Portrait(PC, PR, PS, AccentFor(PS), bDead);
		if (i == 0)
		{
			Crown(FVector2D(PC.X + PR * 0.75f, CY - PR - 1.f * S()), 16.f * S());
		}
		const float NX = PC.X + PR + 12.f * S();
		const FString Name = bLocal ? TEXT("Você") : PS->GetPlayerName();
		const bool bBar = bLocal && !bDead;
		Text(Name, NX, bBar ? CY - 9.f * S() : CY, bDead ? HudColors::Dim : HudColors::White, 0.98f, false, true);
		if (bBar)
		{
			const float Frac = Me->GetHealth() / FMath::Max(1.f, Me->GetMaxHealth());
			Bar(NX, CY + 6.f * S(), 96.f * S(), 9.f * S(), Frac, HealthColor(Frac));
		}
		else if (bDead)
		{
			Text(TEXT("eliminado"), NX + Measure(Name, 0.98f).X + 8.f * S(), CY + 1.f * S(), HudColors::HealthLow, 0.55f, false, true, false);
		}
		if (bCarrier)
		{
			CheeseIcon(FVector2D(NX + Measure(Name, 0.98f).X + 18.f * S(), bBar ? CY - 9.f * S() : CY), 9.f * S());
		}
		const FString Rank = FString::Printf(TEXT("%dº"), i + 1);
		const float RankScale = 1.38f;
		const FVector2D RS = Measure(Rank, RankScale);
		const float RankRight = X + (bExpanded ? 196.f : W / S() - 6.f) * S();
		Text(Rank, RankRight - RS.X, CY, i == 0 ? FLinearColor(1.f, 0.84f, 0.2f) : FLinearColor(1.f, 0.97f, 0.9f), RankScale, false, true);
		if (bExpanded)
		{
			Text(FString::FromInt(PS->Kills), X + 236.f * S(), CY, HudColors::White, 0.8f, true, true);
			Text(FString::FromInt(PS->Deaths), X + 278.f * S(), CY, HudColors::Dim, 0.8f, true, true);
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
	const bool bHurry = !bWarm && Remaining <= 10.f;

	// Cronômetro (fim da rodada): placa de madeira com relógio do kit; o tempo vai na janela escura
	const float TW = 300.f * S(), TH = TW * 394.f / 1024.f, TY = 4.f * S();
	const float PW = TW, PH = TH, PY = TY;
	const float Pulse = bHurry ? 1.f + 0.06f * FMath::Sin(GetWorld()->GetTimeSeconds() * 12.f) : 1.f;
	if (TimerTex)
	{
		Tex(TimerTex, CX - TW * 0.5f, TY, TW, TH);
		Text(TimeStr, CX - TW * 0.5f + TW * 0.64f, TY + TH * 0.5f, bHurry ? HudColors::HealthLow : FLinearColor(1.f, 0.95f, 0.82f), 1.55f * Pulse, true, true);
	}
	else
	{
		Pill(CX - PW * 0.5f, PY, PW, PH, HudColors::Card);
		Text(TimeStr, CX, PY + PH * 0.5f, HudColors::White, 1.5f, true, true);
	}
	// Sem placa central do queijo: a seta/pino na tela e a placa de dica já dizem onde ele está.
	const ACheese* Cheese = GS->Cheese;
	const ARatCharacter* CheeseCarrier = Cheese ? Cheese->GetCarrier() : nullptr;
	const float CY = PY + PH, CPH = 0.f;
	if (bWarm)
	{
		Text(TEXT("PREPARE-SE"), CX, Canvas->ClipY * 0.28f, HudColors::Cheese, 2.6f, true, true);
		Text(FString::FromInt(FMath::CeilToInt(Remaining)), CX, Canvas->ClipY * 0.28f + 62.f * S(), HudColors::White, 3.2f, true, true);
	}
	else if (Me && CheeseCarrier == Me)
	{
		Text(TEXT("Segure o queijo até o fim!"), CX, CY + CPH + 12.f * S(), HudColors::Local, 0.82f, true, true);
	}

	// Canto superior direito: placa de jogadores do kit (cabecinhas de rato + luz verde)
	const int32 Humans = GS->PlayerArray.FilterByPredicate([](const APlayerState* P) { return P && !P->IsABot(); }).Num();
	const int32 Total = GS->PlayerArray.Num();
	const float MW = 250.f * S(), MH = MW * 271.f / 768.f;
	const float MX = Canvas->ClipX - MW - 12.f * S();
	if (PlayersCardTex)
	{
		// placar novo: ícone de jogadores, contagem no meio, sinal de internet à direita
		Tex(PlayersCardTex, MX, 6.f * S(), MW, MH);
		Text(FString::Printf(TEXT("%d/%d"), Humans, Total), MX + MW * 0.5f, 6.f * S() + MH * 0.44f, FLinearColor(1.f, 0.95f, 0.82f), 1.0f, true, true);
		Text(TEXT("JOGADORES"), MX + MW * 0.5f, 6.f * S() + MH * 0.7f, FLinearColor(1.f, 0.88f, 0.6f, 0.8f), 0.42f, true, true);
	}
	else if (PlayersTex)
	{
		Tex(PlayersTex, MX, 6.f * S(), MW, MH);
		Text(FString::Printf(TEXT("%d/%d"), Humans, Total), MX + MW * 0.6f, 6.f * S() + MH * 0.5f, FLinearColor(1.f, 0.95f, 0.82f), 0.95f, true, true);
		Text(TEXT("LAN"), MX + MW * 0.6f, 6.f * S() + MH * 0.5f + 18.f * S(), FLinearColor(1.f, 0.9f, 0.7f, 0.7f), 0.5f, true, true, false);
	}
}
void ARatHUD::DrawStatusCard(ARatCharacter* Me)
{
	if (!Me)
	{
		return;
	}
	const ARatPlayerState* MyPS = Me->GetPlayerState<ARatPlayerState>();
	if (HealthCardTex)
	{
		// Cartão do placar: retrato do nosso rato no círculo, coração e a vida na barra (posições em px da textura 1024x365)
		const float W = 330.f * S(), H = W * 365.f / 1024.f;
		const float X = 14.f * S(), Y = Canvas->ClipY - H - 14.f * S();
		const float K = W / 1024.f;
		Tex(HealthCardTex, X, Y, W, H);
		UTexture2D* PT = MyPS ? PortraitTexture(MyPS->Character) : nullptr;
		const float PR = 150.f * K;
		Tex(PT, X + 240.f * K - PR, Y + 184.f * K - PR, PR * 2.f, PR * 2.f, Me->IsDead() ? FLinearColor(0.45f, 0.45f, 0.45f, 0.9f) : FLinearColor::White);
		const float Frac = FMath::Clamp(Me->GetHealth() / FMath::Max(1.f, Me->GetMaxHealth()), 0.f, 1.f);
		const float BX = X + 562.f * K, BY = Y + 167.f * K, BW = 346.f * K, BH = 53.f * K;
		if (Frac > 0.01f)
		{
			const float FW = FMath::Max(BH, BW * Frac);
			const FLinearColor HC = HealthColor(Frac);
			RoundPanel(BX, BY, FW, BH, BH * 0.5f, HC * 0.75f);
			RoundPanel(BX, BY, FW, BH * 0.8f, BH * 0.4f, HC);
			RoundPanel(BX + BH * 0.35f, BY + BH * 0.14f, FMath::Max(0.f, FW - BH * 0.7f), BH * 0.24f, BH * 0.12f, FLinearColor(1.f, 1.f, 1.f, 0.4f)); // brilho
		}
		Text(FString::Printf(TEXT("%.0f"), Me->GetHealth()), BX + BW * 0.5f, BY + BH * 0.5f, HudColors::White, 0.72f, true, true);
		const FString CharName = MyPS ? RatuchoDefaults::CharacterDisplayName(MyPS->Character).ToString() : FString(TEXT("Rato"));
		Text(CharName, X + 440.f * K, Y + 84.f * K, HudColors::White, 0.82f, false, true);
		if (Me->IsInvulnerable())
		{
			const FVector2D NS = Measure(CharName, 0.82f);
			RoundPanel(X + 440.f * K + NS.X + 8.f * S(), Y + 84.f * K - 10.f * S(), 82.f * S(), 20.f * S(), 10.f * S(), FLinearColor(0.2f, 0.6f, 0.3f, 0.9f));
			Text(TEXT("PROTEGIDO"), X + 440.f * K + NS.X + 49.f * S(), Y + 84.f * K, HudColors::White, 0.5f, true, true);
		}
		return;
	}
	const float CardW = 320.f * S(), CardH = 92.f * S();
	const float CardX = 22.f * S(), CardY = Canvas->ClipY - CardH - 22.f * S();
	Pill(CardX + 30.f * S(), CardY + 10.f * S(), CardW - 30.f * S(), CardH - 20.f * S(), HudColors::Card);
	const float R = 40.f * S();
	Portrait(FVector2D(CardX + R + 4.f * S(), CardY + CardH * 0.5f), R, MyPS, HudColors::Local, Me->IsDead());
	const float TX = CardX + 2.f * R + 22.f * S();
	const FString CharName = MyPS ? RatuchoDefaults::CharacterDisplayName(MyPS->Character).ToString() : FString(TEXT("Rato"));
	Text(CharName, TX, CardY + 18.f * S(), HudColors::White, 1.0f);
	if (Me->IsInvulnerable())
	{
		const FVector2D NS = Measure(CharName, 1.0f);
		RoundPanel(TX + NS.X + 10.f * S(), CardY + 20.f * S(), 82.f * S(), 20.f * S(), 10.f * S(), FLinearColor(0.2f, 0.6f, 0.3f, 0.85f));
		Text(TEXT("PROTEGIDO"), TX + NS.X + 51.f * S(), CardY + 30.f * S(), HudColors::White, 0.5f, true, true);
	}
	const float Frac = FMath::Clamp(Me->GetHealth() / FMath::Max(1.f, Me->GetMaxHealth()), 0.f, 1.f);
	const float BarY = CardY + 54.f * S(), BarH = 15.f * S();
	HeartIcon(FVector2D(TX + 9.f * S(), BarY + BarH * 0.5f), 9.f * S(), FLinearColor(0.95f, 0.25f, 0.3f));
	const float BarX = TX + 24.f * S(), BarW = CardX + CardW - BarX - 18.f * S();
	Bar(BarX, BarY, BarW, BarH, Frac, HealthColor(Frac));
	Text(FString::Printf(TEXT("%.0f"), Me->GetHealth()), BarX + BarW * 0.5f, BarY + BarH * 0.5f, HudColors::White, 0.6f, true, true);
}

void ARatHUD::DrawWeapons(ARatCharacter* Me)
{
	if (!Me)
	{
		return;
	}
	const URatWeaponComponent* Weapon = Me->GetWeapon();
	const FLinearColor Cream(0.98f, 0.93f, 0.82f);
	// 4 armas (centro inferior): ícone renderizado do modelo, tecla 1–4; a ativa sobe com borda amarela e munição
	const int32 N = RatuchoDefaults::NumWeapons;
	const float CW = 128.f * S(), CH = 82.f * S(), Gap = 10.f * S();
	const float X0 = Canvas->ClipX * 0.5f - (N * CW + (N - 1) * Gap) * 0.5f;
	const float Y0 = Canvas->ClipY - CH - 26.f * S();
	const bool bHandsBusy = Me->IsCarryingCheese();
	for (int32 i = 0; i < N; ++i)
	{
		const ERatWeaponType Type = static_cast<ERatWeaponType>(i);
		const FRatWeaponArt& Art = RatuchoDefaults::WeaponArt(Type);
		const bool bActive = Weapon->GetWeaponType() == Type;
		const float X = X0 + i * (CW + Gap);
		const float Y = Y0 - (bActive ? 10.f * S() : 0.f);
		Pill(X, Y, CW, CH, bActive ? FLinearColor(0.12f, 0.09f, 0.06f, 0.85f) : FLinearColor(0.04f, 0.04f, 0.05f, 0.55f),
			bActive ? (bHandsBusy ? FLinearColor(0.6f, 0.6f, 0.6f, 0.9f) : HudColors::Cheese) : FLinearColor(1.f, 1.f, 1.f, 0.12f));
		if (WeaponIcons.IsValidIndex(i) && WeaponIcons[i])
		{
			const float IW = CW - 18.f * S(), IH = IW * 0.62f;
			Tex(WeaponIcons[i], X + 9.f * S(), Y + 2.f * S() - IH * 0.12f, IW, IW, bActive ? FLinearColor::White : FLinearColor(0.55f, 0.55f, 0.55f, 0.8f));
		}
		if (bActive)
		{
			const FString Ammo = Weapon->IsReloading() ? FString(TEXT("recarregando")) :
				FString::Printf(TEXT("%d / %d"), Weapon->GetAmmo(), Weapon->GetStats().MagazineSize);
			Text(Ammo, X + CW * 0.5f, Y + CH - 14.f * S(), Weapon->GetAmmo() == 0 ? HudColors::HealthLow : HudColors::White,
				Weapon->IsReloading() ? 0.55f : 0.85f, true, true);
			if (Weapon->IsReloading())
			{
				Bar(X + 12.f * S(), Y + CH - 6.f * S(), CW - 24.f * S(), 4.f * S(), Weapon->GetReloadProgress(), HudColors::Cheese);
			}
			Text(Art.ShortName, X + CW * 0.5f, Y - 12.f * S(), Cream, 0.62f, true, true);
		}
		// tecla
		const FVector2D KC(X + CW * 0.5f, Y + CH + 4.f * S());
		RoundPanel(KC.X - 11.f * S(), KC.Y - 10.f * S(), 22.f * S(), 20.f * S(), 5.f * S(), bActive ? HudColors::Cheese : FLinearColor(0.9f, 0.9f, 0.9f, 0.85f));
		Text(FString::FromInt(i + 1), KC.X, KC.Y, FLinearColor(0.08f, 0.06f, 0.04f), 0.62f, true, true);
	}
	if (bHandsBusy)
	{
		const float CX = Canvas->ClipX * 0.5f;
		Pill(CX - 190.f * S(), Y0 - 64.f * S(), 380.f * S(), 32.f * S(), FLinearColor(0.5f, 0.33f, 0.02f, 0.85f));
		Text(TEXT("Mãos ocupadas com o queijo  •  [G] lançar"), CX, Y0 - 48.f * S(), HudColors::White, 0.68f, true, true);
	}
}
void ARatHUD::EnsureMinimapCapture()
{
	// Fotografa a cozinha de cima (cor base, sem luz: fica limpo e legível), sem teto e sem o que está alto.
	const double Now = GetWorld()->GetTimeSeconds();
	if (MinimapCaptureAt < 0.0)
	{
		MinimapCaptureAt = Now + 0.8; // espera texturas carregarem
		return;
	}
	if (MinimapCaptures >= 2 || Now < MinimapCaptureAt)
	{
		return;
	}
	if (!MinimapRT)
	{
		MinimapRT = NewObject<UTextureRenderTarget2D>(this);
		MinimapRT->RenderTargetFormat = RTF_RGBA8;
		MinimapRT->ClearColor = FLinearColor::Black;
		MinimapRT->InitAutoFormat(1024, 1024);
		MinimapRT->UpdateResourceImmediate(true);
	}
	if (!MinimapCapture)
	{
		FActorSpawnParameters P;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		MinimapCenterW = MinimapRoom.GetCenter();
		MinimapOrthoW = FMath::Max(MinimapRoom.GetSize().X, MinimapRoom.GetSize().Y) + 300.f;
		MinimapCapture = GetWorld()->SpawnActor<ASceneCapture2D>(FVector(MinimapCenterW, 6000.f), FRotator(-90.f, 0.f, 0.f), P);
		if (!MinimapCapture)
		{
			MinimapCaptures = 99;
			return;
		}
		USceneCaptureComponent2D* SC = MinimapCapture->GetCaptureComponent2D();
		SC->ProjectionType = ECameraProjectionMode::Orthographic;
		SC->OrthoWidth = MinimapOrthoW;
		SC->TextureTarget = MinimapRT;
		SC->CaptureSource = ESceneCaptureSource::SCS_BaseColor;
		SC->bCaptureEveryFrame = false;
		SC->bCaptureOnMovement = false;
		SC->ShowFlags.SetFog(false);
		SC->ShowFlags.SetAtmosphere(false);
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			AActor* A = *It;
			if (Cast<APawn>(A) || Cast<ACheese>(A))
			{
				SC->HiddenActors.Add(A);
				continue;
			}
			if (Cast<AStaticMeshActor>(A))
			{
				const FBox B = A->GetComponentsBoundingBox();
				if (B.IsValid && B.Min.Z > 1000.f)
				{
					SC->HiddenActors.Add(A); // teto, armários de parede, luminária
				}
			}
		}
	}
	MinimapCapture->GetCaptureComponent2D()->CaptureScene();
	++MinimapCaptures;
	if (MinimapCaptures == 2 && FParse::Param(FCommandLine::Get(), TEXT("RatMinimapDump")))
	{
		FlushRenderingCommands();
		TArray<FColor> Px;
		if (FTextureRenderTargetResource* Res = MinimapRT->GameThread_GetRenderTargetResource(); Res && Res->ReadPixels(Px))
		{
			int64 Sum = 0;
			for (const FColor& Cl : Px) { Sum += Cl.R + Cl.G + Cl.B; }
			UE_LOG(LogTemp, Display, TEXT("[Minimap] captura %dx%d media=%.1f px0=%s pxMeio=%s ocultos=%d"), MinimapRT->SizeX, MinimapRT->SizeY,
				Px.Num() ? Sum / (3.0 * Px.Num()) : 0.0, Px.Num() ? *Px[0].ToString() : TEXT("-"), Px.Num() ? *Px[Px.Num() / 2 + 512].ToString() : TEXT("-"),
				MinimapCapture->GetCaptureComponent2D()->HiddenActors.Num());
		}
	}
	MinimapCaptureAt = Now + 3.0; // uma segunda foto, já com tudo carregado
}

/** Recorta um polígono convexo pelo círculo (aproximado por um polígono regular). */
static TArray<FVector2D> ClipToCircle(const TArray<FVector2D>& In, const FVector2D& C, float R, int32 Seg = 40)
{
	TArray<FVector2D> Out = In;
	for (int32 e = 0; e < Seg && Out.Num() > 0; ++e)
	{
		const float A0 = 2.f * PI * e / Seg, A1 = 2.f * PI * (e + 1) / Seg;
		const FVector2D P0 = C + FVector2D(FMath::Cos(A0), FMath::Sin(A0)) * R;
		const FVector2D P1 = C + FVector2D(FMath::Cos(A1), FMath::Sin(A1)) * R;
		const FVector2D Edge = P1 - P0;
		auto Inside = [&](const FVector2D& P) { return FVector2D::CrossProduct(Edge, P - P0) >= 0.f; };
		TArray<FVector2D> Src = MoveTemp(Out);
		Out.Reset();
		for (int32 i = 0; i < Src.Num(); ++i)
		{
			const FVector2D& A = Src[i];
			const FVector2D& B = Src[(i + 1) % Src.Num()];
			const bool bA = Inside(A), bB = Inside(B);
			if (bA) Out.Add(A);
			if (bA != bB)
			{
				const float Da = FVector2D::CrossProduct(Edge, A - P0), Db = FVector2D::CrossProduct(Edge, B - P0);
				Out.Add(A + (B - A) * (Da / (Da - Db)));
			}
		}
	}
	return Out;
}

static bool ClipSegmentToCircle(FVector2D& A, FVector2D& B, const FVector2D& C, float R)
{
	const FVector2D D = B - A, F = A - C;
	const float a = D.Dot(D), b = 2.f * F.Dot(D), c = F.Dot(F) - R * R;
	const float Disc = b * b - 4.f * a * c;
	if (a < KINDA_SMALL_NUMBER || Disc <= 0.f)
	{
		return false;
	}
	const float Sq = FMath::Sqrt(Disc);
	const float T0 = FMath::Max(0.f, (-b - Sq) / (2.f * a)), T1 = FMath::Min(1.f, (-b + Sq) / (2.f * a));
	if (T0 >= T1)
	{
		return false;
	}
	const FVector2D A0 = A;
	A = A0 + D * T0;
	B = A0 + D * T1;
	return true;
}

void ARatHUD::DrawMinimap(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (!Me || !PlayerOwner)
	{
		return;
	}
	const float R = 104.f * S();
	const FVector2D C(Canvas->ClipX - R * 1.25f - 14.f * S(), Canvas->ClipY - R * 1.25f - 14.f * S());
	const float Range = 1500.f; // cm visíveis no raio
	const float Yaw = PlayerOwner->GetControlRotation().Yaw;
	const FVector Me3 = Me->GetActorLocation();
	auto ToMapRaw = [&](const FVector& P)
	{
		const FVector Rel = (P - Me3).RotateAngleAxis(-Yaw - 90.f, FVector::UpVector);
		return C + FVector2D(Rel.X, Rel.Y) * (R / Range);
	};
	auto ToMap = [&](const FVector& P, float Inset)
	{
		FVector2D M = ToMapRaw(P) - C;
		const float Max = R - Inset;
		if (M.Size() > Max) { M = M.GetSafeNormal() * Max; }
		return C + M;
	};
	auto ScreenToWorld = [&](const FVector2D& P)
	{
		const FVector2D M = (P - C) * (Range / R);
		return Me3 + FVector(M.X, M.Y, 0.f).RotateAngleAxis(Yaw + 90.f, FVector::UpVector);
	};

	// Planta (móveis/buracos) lida do próprio mapa, cacheada na primeira vez.
	if (!bMinimapCached)
	{
		bMinimapCached = true;
		MinimapBoxes.Reset();
		MinimapHoles.Reset();
		float BestArea = 0.f;
		for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
		{
			const UStaticMeshComponent* SMC = It->GetStaticMeshComponent();
			if (!SMC || !SMC->GetStaticMesh() || It->IsHidden())
			{
				continue;
			}
			const FBox B = It->GetComponentsBoundingBox();
			const FString MeshName = SMC->GetStaticMesh()->GetName();
			if (MeshName == TEXT("Cube"))
			{
				const FVector Sz = B.GetSize();
				const float Area = Sz.X * Sz.Y;
				if (Sz.Z < 120.f && B.Max.Z < 60.f && Area > BestArea)
				{
					BestArea = Area;
					MinimapRoom = FBox2D(FVector2D(B.Min) + FVector2D(40.f), FVector2D(B.Max) - FVector2D(40.f));
				}
				continue;
			}
			const bool bShell = MeshName.Contains(TEXT("Wall")) || MeshName.Contains(TEXT("Floor")) || MeshName.Contains(TEXT("Window")) || MeshName.Contains(TEXT("Door"));
			if (bShell || (!MeshName.StartsWith(TEXT("SM_RZ_")) && !MeshName.StartsWith(TEXT("SM_K_")) && !MeshName.StartsWith(TEXT("SM_KK_")) && !MeshName.StartsWith(TEXT("SM_Bookcase")) && !MeshName.StartsWith(TEXT("SM_TrashCan"))))
			{
				continue;
			}
			if (B.Min.Z > 200.f)
			{
				continue;
			}
			MinimapBoxes.Add(FBox2D(FVector2D(B.Min), FVector2D(B.Max)));
		}
		for (const ARatTunnel* T : TActorRange<ARatTunnel>(GetWorld()))
		{
			MinimapHoles.Add(FVector2D(T->GetActorLocation()));
		}
	}
	EnsureMinimapCapture();

	// moldura fina clara + fundo escuro translúcido (como na referência)
	Circle(C + FVector2D(2.f, 5.f) * S(), R + 18.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.35f), 56);
	Circle(C, R + 2.f * S(), FLinearColor(0.24f, 0.15f, 0.08f, 1.f), 56);   // fundo "madeira" fora da cozinha

	// foto de cima, recortada no círculo e girando com a câmera
	if (MinimapRT && MinimapRT->GetResource() && MinimapCaptures > 0)
	{
		auto UVOf = [&](const FVector& W)
		{
			// câmera olhando para baixo com yaw 0: topo da imagem = +X, direita = +Y
			return FVector2D(0.5f + (W.Y - MinimapCenterW.Y) / MinimapOrthoW, 0.5f - (W.X - MinimapCenterW.X) / MinimapOrthoW);
		};
		const int32 Seg = 56;
		const FLinearColor Tint(0.95f, 0.92f, 0.88f, 1.f);
		TArray<FCanvasUVTri> List;
		const FVector2D UV0 = UVOf(Me3);
		for (int32 i = 0; i < Seg; ++i)
		{
			const float A0 = 2.f * PI * i / Seg, A1 = 2.f * PI * (i + 1) / Seg;
			const FVector2D P1 = C + FVector2D(FMath::Cos(A0), FMath::Sin(A0)) * R;
			const FVector2D P2 = C + FVector2D(FMath::Cos(A1), FMath::Sin(A1)) * R;
			FCanvasUVTri T;
			T.V0_Pos = C;  T.V0_UV = UV0;                   T.V0_Color = Tint;
			T.V1_Pos = P1; T.V1_UV = UVOf(ScreenToWorld(P1)); T.V1_Color = Tint;
			T.V2_Pos = P2; T.V2_UV = UVOf(ScreenToWorld(P2)); T.V2_Color = Tint;
			List.Add(T);
		}
		FCanvasTriangleItem Item(List, MinimapRT->GetResource());
		Item.BlendMode = SE_BLEND_Opaque; // a captura vem com alfa 0
		Canvas->DrawItem(Item);
	}
	else
	{
		Circle(C, R, FLinearColor(0.16f, 0.17f, 0.2f, 0.9f), 56);
	}
	// escurece a borda (vinheta)
	Ring(C, R, 14.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.28f), 56);
	Ring(C, R, 6.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.3f), 56);

	// halo suave em volta de você
	const float Glow = 0.85f + 0.15f * FMath::Sin(GetWorld()->GetTimeSeconds() * 2.f);
	Circle(C, 26.f * S() * Glow, FLinearColor(1.f, 0.9f, 0.4f, 0.12f), 32);

	// linhas brancas: paredes da sala e contorno dos móveis (estilo planta)
	const float Clip = R - 1.f * S();
	const FVector2D RC[4] = { MinimapRoom.Min, FVector2D(MinimapRoom.Max.X, MinimapRoom.Min.Y), MinimapRoom.Max, FVector2D(MinimapRoom.Min.X, MinimapRoom.Max.Y) };
	for (int32 i = 0; i < 4; ++i)
	{
		FVector2D A = ToMapRaw(FVector(RC[i], 0)), B = ToMapRaw(FVector(RC[(i + 1) % 4], 0));
		if (ClipSegmentToCircle(A, B, C, Clip)) DrawLine(A.X, A.Y, B.X, B.Y, FLinearColor(1.f, 0.95f, 0.85f, 0.9f), 2.6f * S());
	}
	for (const FBox2D& Bx : MinimapBoxes)
	{
		const FVector2D Cn[4] = { Bx.Min, FVector2D(Bx.Max.X, Bx.Min.Y), Bx.Max, FVector2D(Bx.Min.X, Bx.Max.Y) };
		for (int32 k = 0; k < 4; ++k)
		{
			FVector2D A = ToMapRaw(FVector(Cn[k], 0)), B = ToMapRaw(FVector(Cn[(k + 1) % 4], 0));
			if (ClipSegmentToCircle(A, B, C, Clip)) DrawLine(A.X, A.Y, B.X, B.Y, FLinearColor(1.f, 0.95f, 0.85f, 0.3f), 1.f * S());
		}
	}
	for (const FVector2D& H : MinimapHoles)
	{
		const FVector2D P = ToMapRaw(FVector(H, 0));
		if (FVector2D::Distance(P, C) < R - 6.f * S())
		{
			Ring(P, 4.5f * S(), 1.5f * S(), FLinearColor(1.f, 1.f, 1.f, 0.7f), 14);
			Circle(P, 3.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.85f), 12);
		}
	}

	// inimigos em vermelho (visíveis por linha de visão; o portador do queijo sempre)
	const FVector CamLoc = PlayerOwner->PlayerCameraManager ? PlayerOwner->PlayerCameraManager->GetCameraLocation() : Me3;
	for (ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (!Rat || Rat == Me || Rat->IsDead())
		{
			continue;
		}
		bool bShow = Rat->IsCarryingCheese();
		if (!bShow && FVector::Dist(Rat->GetActorLocation(), Me3) < Range * 1.1f)
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RatMinimap), false, Rat);
			Q.AddIgnoredActor(Me);
			bShow = !GetWorld()->LineTraceTestByChannel(CamLoc, Rat->GetActorLocation() + FVector(0, 0, 40), ECC_Visibility, Q);
		}
		if (bShow)
		{
			const FVector2D P = ToMap(Rat->GetActorLocation(), 9.f * S());
			Circle(P + FVector2D(0.5f, 1.5f) * S(), 8.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.4f), 18);
			Circle(P, 8.f * S(), FLinearColor(1.f, 0.24f, 0.2f), 18);
			Circle(P + FVector2D(-2.f, -2.5f) * S(), 3.f * S(), FLinearColor(1.f, 0.6f, 0.55f, 0.7f), 10);
		}
	}
	// veículos livres: quadradinho azul com rodas
	for (const ARatVehicle* V : TActorRange<ARatVehicle>(GetWorld()))
	{
		if (V->IsBroken() || V->GetDriver())
		{
			continue;
		}
		const FVector2D P = ToMap(V->GetActorLocation(), 10.f * S());
		const float W = 15.f * S(), H = 9.f * S();
		RoundPanel(P.X - W * 0.5f + 1.f * S(), P.Y - H * 0.5f + 1.5f * S(), W, H, 3.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.4f));
		RoundPanel(P.X - W * 0.5f, P.Y - H * 0.5f, W, H, 3.f * S(), FLinearColor(0.25f, 0.6f, 1.f));
		Circle(P + FVector2D(-W * 0.3f, H * 0.55f), 2.4f * S(), FLinearColor(0.1f, 0.1f, 0.12f), 8);
		Circle(P + FVector2D(W * 0.3f, H * 0.55f), 2.4f * S(), FLinearColor(0.1f, 0.1f, 0.12f), 8);
	}
	// gato: cabeça laranja com orelhas (sempre visível; pisca quando está caçando)
	for (const ARatCat* Cat : TActorRange<ARatCat>(GetWorld()))
	{
		const FVector2D P = ToMap(Cat->GetActorLocation(), 14.f * S());
		const float CR = 11.f * S();
		const bool bHunt = Cat->IsHunting();
		const float Blink = bHunt ? 0.6f + 0.4f * FMath::Abs(FMath::Sin(GetWorld()->GetTimeSeconds() * 8.f)) : 1.f;
		const FLinearColor Fur = FLinearColor(1.f, 0.5f, 0.1f) * Blink;
		Circle(P + FVector2D(0.5f, 1.5f) * S(), CR + 2.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.45f), 20);
		Triangle(P + FVector2D(-CR * 0.95f, -CR * 0.2f), P + FVector2D(-CR * 0.75f, -CR * 1.45f), P + FVector2D(-CR * 0.1f, -CR * 0.8f), Fur);
		Triangle(P + FVector2D(CR * 0.95f, -CR * 0.2f), P + FVector2D(CR * 0.75f, -CR * 1.45f), P + FVector2D(CR * 0.1f, -CR * 0.8f), Fur);
		Circle(P, CR, bHunt ? FLinearColor(0.85f, 0.15f, 0.1f) : FLinearColor(0.25f, 0.12f, 0.05f), 20);
		Circle(P, CR - 2.f * S(), Fur, 20);
		Circle(P + FVector2D(-3.5f, -1.f) * S(), 1.8f * S(), FLinearColor(0.1f, 0.15f, 0.05f), 8);
		Circle(P + FVector2D(3.5f, -1.f) * S(), 1.8f * S(), FLinearColor(0.1f, 0.15f, 0.05f), 8);
	}
	// queijo amarelinho (bloco com furos)
	if (GS->Cheese)
	{
		const FVector2D P = ToMap(GS->Cheese->GetActorLocation(), 13.f * S());
		const float W = 22.f * S(), H = 17.f * S();
		RoundPanel(P.X - W * 0.5f + 1.f * S(), P.Y - H * 0.5f + 2.f * S(), W, H, 4.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.4f));
		RoundPanel(P.X - W * 0.5f, P.Y - H * 0.5f, W, H, 4.f * S(), FLinearColor(1.f, 0.66f, 0.05f));
		RoundPanel(P.X - W * 0.5f, P.Y - H * 0.5f, W, H * 0.62f, 4.f * S(), FLinearColor(1.f, 0.86f, 0.2f));
		Circle(P + FVector2D(-4.f, -1.f) * S(), 2.6f * S(), FLinearColor(0.85f, 0.5f, 0.02f), 10);
		Circle(P + FVector2D(4.5f, 2.5f) * S(), 2.f * S(), FLinearColor(0.85f, 0.5f, 0.02f), 10);
		Circle(P + FVector2D(2.f, -4.f) * S(), 1.6f * S(), FLinearColor(0.85f, 0.5f, 0.02f), 8);
	}
	// moldura de madeira do kit por cima do mapa
	if (MapFrameTex)
	{
		const float FS = 2.f * R / 0.8f;   // o miolo transparente da moldura tem 80% do raio
		Tex(MapFrameTex, C.X - FS * 0.5f, C.Y - FS * 0.5f * 781.f / 768.f, FS, FS * 781.f / 768.f);
	}
	// você: seta do kit (apontando para onde a câmera olha)
	if (ArrowTex)
	{
		TexRot(ArrowTex, C, 26.f * S(), 26.f * S() * 196.f / 256.f, 0.f);
	}
	else
	{
		const float A = 11.f * S();
		Triangle(C + FVector2D(0, -A * 1.25f), C + FVector2D(-A * 1.0f, A * 1.05f), C + FVector2D(A * 1.0f, A * 1.05f), FLinearColor(0.f, 0.f, 0.f, 0.55f));
		Triangle(C + FVector2D(0, -A), C + FVector2D(-A * 0.78f, A * 0.8f), C + FVector2D(0, A * 0.32f), FLinearColor::White);
		Triangle(C + FVector2D(0, -A), C + FVector2D(0, A * 0.32f), C + FVector2D(A * 0.78f, A * 0.8f), FLinearColor(0.82f, 0.84f, 0.9f));
	}
}
void ARatHUD::DrawCrosshair(ARatCharacter* Me)
{
	if (!Me || Me->IsDead())
	{
		return;
	}
	const float CX = Canvas->ClipX * 0.5f;
	const float CY = Canvas->ClipY * 0.5f;
	const bool bScope = Me->IsAiming() && Me->GetWeapon() && Me->GetWeapon()->GetWeaponType() == ERatWeaponType::Rifle;
	if (bScope)
	{
		// luneta do rifle: tudo escuro fora do círculo, retícula fina e marcas de distância
		const float R = Canvas->ClipY * 0.42f;
		const int32 Seg = 64;
		for (int32 i = 0; i < Seg; ++i)
		{
			// anel grosso escuro em volta do círculo + cantos da tela
			const float A0 = 2.f * PI * i / Seg, A1 = 2.f * PI * (i + 1) / Seg;
			const float Far = Canvas->ClipX;
			const FVector2D P0(CX + FMath::Cos(A0) * R, CY + FMath::Sin(A0) * R), P1(CX + FMath::Cos(A1) * R, CY + FMath::Sin(A1) * R);
			const FVector2D Q0(CX + FMath::Cos(A0) * Far, CY + FMath::Sin(A0) * Far), Q1(CX + FMath::Cos(A1) * Far, CY + FMath::Sin(A1) * Far);
			Triangle(P0, Q0, Q1, FLinearColor(0.01f, 0.01f, 0.01f, 1.f));
			Triangle(P0, Q1, P1, FLinearColor(0.01f, 0.01f, 0.01f, 1.f));
		}
		Ring(FVector2D(CX, CY), R, 6.f * S(), FLinearColor(0.08f, 0.06f, 0.04f, 1.f), 96);
		const FLinearColor Ret(0.05f, 0.05f, 0.05f, 0.9f);
		DrawLine(CX - R, CY, CX - 10.f * S(), CY, Ret, 2.f);
		DrawLine(CX + 10.f * S(), CY, CX + R, CY, Ret, 2.f);
		DrawLine(CX, CY - R, CX, CY - 10.f * S(), Ret, 2.f);
		DrawLine(CX, CY + 10.f * S(), CX, CY + R, Ret, 2.f);
		for (int32 k = 1; k <= 4; ++k)
		{
			DrawLine(CX - 6.f * S(), CY + k * 26.f * S(), CX + 6.f * S(), CY + k * 26.f * S(), Ret, 1.5f);
		}
		Circle(FVector2D(CX, CY), 2.5f * S(), FLinearColor(1.f, 0.2f, 0.15f, 1.f), 10);
	}
	else
	{
		// mira em cruz (4 traços) que abre a cada tiro e fecha em seguida; mirando fica mais fechada
		const float Bloom = FMath::Max(0.f, 1.f - Me->GetSecondsSinceFired() / 0.28f);
		const float Gap = (Me->IsAiming() ? 5.f : 8.f) * S() * (1.f + 1.3f * Bloom);
		const float Len = 7.f * S();
		const FLinearColor Sh(0.f, 0.f, 0.f, 0.55f), Cc(1.f, 1.f, 1.f, 0.95f);
		for (int32 Pass = 0; Pass < 2; ++Pass)
		{
			const FLinearColor C = Pass == 0 ? Sh : Cc;
			const float W = Pass == 0 ? 4.f : 2.f;
			DrawLine(CX - Gap - Len, CY, CX - Gap, CY, C, W);
			DrawLine(CX + Gap, CY, CX + Gap + Len, CY, C, W);
			DrawLine(CX, CY - Gap - Len, CX, CY - Gap, C, W);
			DrawLine(CX, CY + Gap, CX, CY + Gap + Len, C, W);
		}
		Circle(FVector2D(CX, CY), 1.6f * S(), FLinearColor(1.f, 1.f, 1.f, 0.95f), 8);
	}

	const ARatPlayerController* PC = Cast<ARatPlayerController>(PlayerOwner);
	const double Now = GetWorld()->GetTimeSeconds();
	const double Since = Now - PC->GetLastHitConfirmTime();
	if (Since < 0.3)
	{
		// marcador de acerto: branco; cabeça = amarelo e maior; eliminação = vermelho
		const bool bHead = PC->WasLastHitHeadshot();
		const FLinearColor HC = PC->WasLastHitAKill() ? FLinearColor(1.f, 0.2f, 0.15f) : (bHead ? FLinearColor(1.f, 0.85f, 0.1f) : FLinearColor(1.f, 1.f, 1.f));
		const float Pop = 1.f + 0.35f * FMath::Max(0.f, 1.f - static_cast<float>(Since) / 0.08f);
		const float O = (bHead ? 12.f : 10.f) * S() * Pop, Sz = (bHead ? 11.f : 8.f) * S() * Pop;
		const float W = bHead ? 4.f : 3.f;
		DrawLine(CX - O, CY - O, CX - O - Sz, CY - O - Sz, HC, W);
		DrawLine(CX + O, CY - O, CX + O + Sz, CY - O - Sz, HC, W);
		DrawLine(CX - O, CY + O, CX - O - Sz, CY + O + Sz, HC, W);
		DrawLine(CX + O, CY + O, CX + O + Sz, CY + O + Sz, HC, W);
	}
	// números de dano subindo do alvo
	for (const ARatPlayerController::FDamageNumber& D : PC->GetDamageNumbers())
	{
		const float Age = static_cast<float>(Now - D.Time);
		if (Age > 0.9f)
		{
			continue;
		}
		const FVector P = Project(D.Loc + FVector(0.f, 0.f, 25.f + Age * 70.f));
		if (P.Z <= 0.f)
		{
			continue;
		}
		const float A = FMath::Clamp(1.f - (Age - 0.5f) / 0.4f, 0.f, 1.f);
		const FLinearColor C = D.bKill ? FLinearColor(1.f, 0.25f, 0.2f, A) : (D.bHead ? FLinearColor(1.f, 0.85f, 0.1f, A) : FLinearColor(1.f, 1.f, 1.f, A));
		const float Sc = (D.bHead ? 1.35f : 1.f) * (1.f + 0.4f * FMath::Max(0.f, 1.f - Age / 0.12f));
		Text(FString::Printf(TEXT("%d%s"), FMath::RoundToInt(D.Damage), D.bHead ? TEXT("!") : TEXT("")), P.X, P.Y, C, Sc, true, true, true);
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
		const float Sc = FMath::Clamp(1.2f - Dist / 5000.f, 0.65f, 1.f);
		const ARatPlayerState* PS = Rat->GetPlayerState<ARatPlayerState>();
		const FLinearColor Col = Rat->IsCarryingCheese() ? HudColors::Cheese : AccentFor(PS);
		// "Bruno ▼" + barrinha de vida (como na referência)
		Text(Rat->GetDisplayName(), Screen.X, Screen.Y - 40.f * S() * Sc, Col, 0.82f * Sc, true, true);
		const float BW = 50.f * S() * Sc, BH = 5.f * S() * Sc;
		const float Frac = FMath::Clamp(Rat->GetHealth() / FMath::Max(1.f, Rat->GetMaxHealth()), 0.f, 1.f);
		Bar(Screen.X - BW * 0.5f, Screen.Y - 26.f * S() * Sc, BW, BH, Frac, HealthColor(Frac));
		const float T = 8.f * S() * Sc;
		const FVector2D TopL(Screen.X - T, Screen.Y - 16.f * S() * Sc), TopR(Screen.X + T, Screen.Y - 16.f * S() * Sc), Tip(Screen.X, Screen.Y - 4.f * S() * Sc);
		Triangle(TopL + FVector2D(1.5f, 1.5f), TopR + FVector2D(1.5f, 1.5f), Tip + FVector2D(1.5f, 1.5f), FLinearColor(0, 0, 0, 0.5f));
		Triangle(TopL, TopR, Tip, Col);
		if (Rat->IsCarryingCheese())
		{
			CheeseIcon(FVector2D(Screen.X, Screen.Y - 64.f * S() * Sc), 11.f * S() * Sc);
		}
	}
}

void ARatHUD::DrawCheeseMarker(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	const ACheese* Cheese = GS->Cheese;
	if (!Cheese || !PlayerOwner || !PlayerOwner->PlayerCameraManager || GS->Phase != ERatMatchPhase::InProgress)
	{
		return;
	}
	const ARatCharacter* Holder = Cheese->GetCarrier();
	if (Holder && Holder == Me)
	{
		return; // você está com ele
	}
	const FVector Loc = Holder ? Holder->GetActorLocation() + FVector(0.f, 0.f, 95.f) : Cheese->GetActorLocation() + FVector(0.f, 0.f, 70.f);
	const FLinearColor Col = Holder ? HudColors::Carrier : HudColors::Cheese;
	const FVector CamLoc = PlayerOwner->PlayerCameraManager->GetCameraLocation();
	const FRotator CamRot = PlayerOwner->PlayerCameraManager->GetCameraRotation();
	const FVector Local = CamRot.UnrotateVector(Loc - CamLoc);
	const float Dist = FVector::Dist(Loc, Me ? Me->GetActorLocation() : CamLoc) / 100.f;
	const FString DistStr = FString::Printf(TEXT("%.0f m"), Dist);
	const float CX = Canvas->ClipX * 0.5f;
	const float CY = Canvas->ClipY * 0.5f;
	const FVector Screen = Project(Loc, false);
	const float Margin = 80.f * S();
	const bool bOnScreen = Local.X > 0.f && Screen.X > Margin && Screen.X < Canvas->ClipX - Margin && Screen.Y > Margin && Screen.Y < Canvas->ClipY - Margin;
	const float T = GetWorld()->GetTimeSeconds();
	const float Pulse = 0.5f + 0.5f * FMath::Sin(T * 5.f);
	if (bOnScreen)
	{
		const FVector2D P(Screen.X, Screen.Y - (Holder ? 70.f : 20.f) * S());
		if (PinTex)
		{
			// pino do kit (com o queijo dentro), a ponta toca o alvo; balança de leve
			const float PH = (64.f + 6.f * Pulse) * S(), PWd = PH * 384.f / 563.f;
			Tex(PinTex, P.X - PWd * 0.5f, P.Y - PH + 10.f * S(), PWd, PH, Holder ? FLinearColor(1.f, 0.7f, 0.55f) : FLinearColor::White);
		}
		else
		{
			Circle(P, (20.f + 6.f * Pulse) * S(), FLinearColor(Col.R, Col.G, Col.B, 0.12f + 0.1f * Pulse), 28);
			CheeseIcon(P, 12.f * S());
		}
		const FVector2D TS = Measure(DistStr, 0.65f);
		Pill(P.X - TS.X * 0.5f - 9.f * S(), P.Y + 26.f * S(), TS.X + 18.f * S(), 22.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.6f), FLinearColor(Col.R, Col.G, Col.B, 0.5f));
		Text(DistStr, P.X, P.Y + 37.f * S(), Col, 0.65f, true, true);
	}
	else
	{
		FVector2D Dir(Local.Y, -Local.Z);
		if (Local.X < 0.f)
		{
			Dir.X = Local.Y >= 0.f ? 1.f : -1.f; // atrás de você: aponta para o lado mais perto
			Dir.Y = 0.2f;
		}
		if (Dir.IsNearlyZero())
		{
			Dir = FVector2D(0.f, 1.f);
		}
		Dir.Normalize();
		// borda de uma elipse dentro da tela
		const float RX = Canvas->ClipX * 0.5f - Margin, RY = Canvas->ClipY * 0.5f - Margin;
		const float K = 1.f / FMath::Sqrt(FMath::Square(Dir.X / RX) + FMath::Square(Dir.Y / RY));
		FVector2D P(CX + Dir.X * K, CY + Dir.Y * K);
		// não cobre o minimapa (canto inferior direito) nem o cartão de vida (inferior esquerdo)
		const float Block = 2.f * 112.f * S() + 70.f * S();
		if (P.Y > Canvas->ClipY - Block && (P.X > Canvas->ClipX - Block || P.X < 360.f * S()))
		{
			P.Y = Canvas->ClipY - Block;
		}
		const FVector2D Perp(-Dir.Y, Dir.X);
		Circle(P, 24.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.45f), 24);
		CheeseIcon(P, 12.f * S());
		if (ArrowTex)
		{
			// seta do kit apontando para o queijo (a textura aponta para cima)
			const float Ang = FMath::RadiansToDegrees(FMath::Atan2(Dir.X, -Dir.Y));
			const FVector2D AC = P + Dir * (34.f + 4.f * Pulse) * S();
			TexRot(ArrowTex, AC, 34.f * S(), 34.f * S() * 196.f / 256.f, Ang, Holder ? FLinearColor(1.f, 0.6f, 0.45f) : FLinearColor::White);
		}
		else
		{
			const FVector2D Tip = P + Dir * (32.f + 4.f * Pulse) * S();
			Triangle(Tip, P + Dir * 20.f * S() + Perp * 10.f * S(), P + Dir * 20.f * S() - Perp * 10.f * S(), Col);
		}
		Text(DistStr, P.X, P.Y + 34.f * S(), Col, 0.62f, true, true);
	}
}

void ARatHUD::DrawFeed(const ARatuchoGameState* GS)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const TArray<FRatFeedEntry>& Feed = GS->GetFeed();
	float Y = (ObjectiveTex ? 290.f : 100.f) * S(); // abaixo das placas de objetivo e dica
	const float X = Canvas->ClipX - 22.f * S();
	int32 Shown = 0;
	for (int32 i = Feed.Num() - 1; i >= 0 && Shown < 4; --i)
	{
		const double Age = Now - Feed[i].Time;
		if (Age > 6.0)
		{
			continue;
		}
		const float Alpha = Age > 5.0 ? static_cast<float>(6.0 - Age) : 1.f;
		FLinearColor Cl = Feed[i].Color;
		Cl.A = Alpha;
		const FVector2D TS = Measure(Feed[i].Text, 0.66f);
		RoundPanel(X - TS.X - 22.f * S(), Y - 3.f * S(), TS.X + 22.f * S(), TS.Y + 6.f * S(), 9.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.5f * Alpha));
		Text(Feed[i].Text, X - TS.X - 11.f * S(), Y, Cl, 0.66f);
		Y += TS.Y + 10.f * S();
		++Shown;
	}
}

FString ARatHUD::NearestLandmark(const FVector& P)
{
	if (!bLandmarksInit)
	{
		bLandmarksInit = true;
		// móveis do chão da cozinha (SM_RZ_*) com o nome já contraído com a preposição: "perto da geladeira"
		static const TMap<FString, FString> Names = {
			{TEXT("Fridge"), TEXT("da geladeira")}, {TEXT("Stove"), TEXT("do fogão")}, {TEXT("SinkCounter"), TEXT("da pia")},
			{TEXT("Island"), TEXT("da ilha")}, {TEXT("DiningSet"), TEXT("da mesa de jantar")}, {TEXT("Cart"), TEXT("do carrinho")},
			{TEXT("Stool"), TEXT("das banquetas")}, {TEXT("StoolSmall"), TEXT("do banquinho")}, {TEXT("TrashCan"), TEXT("da lixeira")},
			{TEXT("Crate"), TEXT("dos caixotes")}, {TEXT("BarrelCrate"), TEXT("do barril")}, {TEXT("Toaster"), TEXT("da torradeira")},
			{TEXT("Blender"), TEXT("do liquidificador")}, {TEXT("Microwave"), TEXT("do micro-ondas")}, {TEXT("PlantPot"), TEXT("do vaso de planta")},
			{TEXT("LowShelf"), TEXT("da estante")}, {TEXT("PaperBag"), TEXT("do saco de papel")}, {TEXT("PetBowl"), TEXT("da tigela do gato")},
		};
		for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
		{
			const UStaticMeshComponent* SMC = It->GetStaticMeshComponent();
			const UStaticMesh* M = SMC ? SMC->GetStaticMesh() : nullptr;
			if (!M)
			{
				continue;
			}
			FString N = M->GetName();
			if (It->IsHidden())
			{
				continue;   // móvel antigo guardado
			}
			if (N.RemoveFromStart(TEXT("SM_RZ_")) || N.RemoveFromStart(TEXT("SM_K_")))
			{
				if (const FString* Ph = Names.Find(N))
				{
					Landmarks.Emplace(It->GetComponentsBoundingBox().GetCenter(), *Ph);
				}
			}
		}
	}
	const FString* Best = nullptr;
	float BestD = TNumericLimits<float>::Max();
	for (const TPair<FVector, FString>& L : Landmarks)
	{
		const float D = FVector::DistSquaredXY(L.Key, P);
		if (D < BestD)
		{
			BestD = D;
			Best = &L.Value;
		}
	}
	return Best ? *Best : FString();
}

void ARatHUD::DrawObjectiveAndTip(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (!ObjectiveTex || !TipTex)
	{
		return;
	}
	const float W = 300.f * S();
	const float X = Canvas->ClipX - W - 12.f * S();
	const FLinearColor TextCl(1.f, 0.95f, 0.84f);

	// texto em até duas linhas, quebrando no espaço mais perto do meio
	auto Lines = [this](const FString& Str, float Scale, float MaxW, FString& A, FString& B)
	{
		A = Str; B.Reset();
		if (Measure(Str, Scale).X <= MaxW)
		{
			return;
		}
		int32 Cut = INDEX_NONE;
		for (int32 i = 0; i < Str.Len(); ++i)
		{
			if (Str[i] == TEXT(' ') && (Cut == INDEX_NONE || FMath::Abs(i - Str.Len() / 2) < FMath::Abs(Cut - Str.Len() / 2)))
			{
				Cut = i;
			}
		}
		if (Cut != INDEX_NONE)
		{
			A = Str.Left(Cut); B = Str.Mid(Cut + 1);
		}
	};
	auto Plate = [&](UTexture2D* T, float Y, float Aspect, float TextX0, const FString& Header, const FString& Body, const FLinearColor& BodyCl)
	{
		const float H = W * Aspect;
		Tex(T, X, Y, W, H);
		const float TX0 = X + W * TextX0, TX1 = X + W * 0.93f;
		const float CXt = (TX0 + TX1) * 0.5f;
		const float BodyScale = 0.6f;
		FString L1, L2;
		Lines(Body, BodyScale, TX1 - TX0, L1, L2);
		const float MidY = Y + H * 0.5f;
		if (Header.IsEmpty())
		{
			// sem título: as linhas ficam centradas na janela escura
			Text(L1, CXt, L2.IsEmpty() ? MidY : MidY - 7.5f * S(), BodyCl, BodyScale, true, true);
			if (!L2.IsEmpty()) { Text(L2, CXt, MidY + 7.5f * S(), BodyCl, BodyScale, true, true); }
			return H;
		}
		Text(Header, CXt, MidY - (L2.IsEmpty() ? 9.f : 16.f) * S(), HudColors::Cheese, 0.48f, true, true);
		if (L2.IsEmpty())
		{
			Text(L1, CXt, MidY + 7.f * S(), BodyCl, BodyScale, true, true);
		}
		else
		{
			Text(L1, CXt, MidY + 1.f * S(), BodyCl, BodyScale, true, true);
			Text(L2, CXt, MidY + 15.f * S(), BodyCl, BodyScale, true, true);
		}
		return H;
	};

	float Y = 104.f * S();
	Y += Plate(ObjectiveTex, Y, 262.f / 1024.f, 0.25f, TEXT("OBJETIVO"), TEXT("Termine a partida com o queijo para vencer"), TextCl) + 4.f * S();

	// Dica: onde o queijo está (ou quem está com ele)
	FString Tip;
	FLinearColor TipCl = TextCl;
	const ACheese* Cheese = GS->Cheese;
	const ARatCharacter* Carrier = Cheese ? Cheese->GetCarrier() : nullptr;
	const ARatCat* HuntingMe = nullptr;
	for (const ARatCat* Cat : TActorRange<ARatCat>(GetWorld()))
	{
		if (Me && Cat->IsHunting() && Cat->GetPrey() == Me)
		{
			HuntingMe = Cat;
		}
	}
	if (HuntingMe)
	{
		Tip = TEXT("O gato está atrás de você! Suba nos móveis!");
		TipCl = FLinearColor(1.f, 0.45f, 0.35f);
	}
	else if (GS->Phase == ERatMatchPhase::Warmup)
	{
		Tip = TEXT("O queijo vai aparecer na cozinha. Fique pronto!");
	}
	else if (!Cheese)
	{
		Tip = TEXT("Procure o brilho dourado do queijo pela cozinha.");
	}
	else if (Carrier && Carrier == Me)
	{
		Tip = TEXT("Fuja e se esconda: todos querem o seu queijo!");
		TipCl = HudColors::Local;
	}
	else
	{
		const FString Near = NearestLandmark(Carrier ? Carrier->GetActorLocation() : Cheese->GetActorLocation());
		const FString Where = Near.IsEmpty() ? FString(TEXT("na cozinha")) : FString::Printf(TEXT("perto %s"), *Near);
		Tip = Carrier ? FString::Printf(TEXT("%s está com o queijo %s!"), *Carrier->GetDisplayName(), *Where)
		              : FString::Printf(TEXT("O queijo está livre %s. Corra!"), *Where);
		if (Carrier)
		{
			TipCl = FLinearColor(1.f, 0.62f, 0.55f);
		}
	}
	Plate(TipTex, Y, 227.f / 1024.f, 0.2f, FString(), Tip, TipCl);
}

void ARatHUD::DrawHints(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (!Me || Me->IsDead())
	{
		return;
	}
	const float CX = Canvas->ClipX * 0.5f;
	const float Y = Canvas->ClipY - 200.f * S();
	FString Hint;
	FLinearColor HintColor = HudColors::Cheese;
	if (Me->GetDrivenVehicle())
	{
		return; // dirigindo: sem painel nem velocímetro
	}
	const ACheese* NearCheese = GS->Cheese;
	const bool bCheeseInReach = NearCheese && NearCheese->IsFree() && FVector::Dist(Me->GetActorLocation(), NearCheese->GetActorLocation()) <= NearCheese->PickupRange;
	if (const ARatVehicle* Free = bCheeseInReach ? nullptr : Me->FindEnterableVehicle())
	{
		Hint = FString::Printf(TEXT("[E]  Dirigir %s"), *Free->GetDisplayName().ToString());
		HintColor = FLinearColor(0.6f, 0.9f, 1.f);
	}
	else if (const ACheese* Cheese = GS->Cheese; Cheese && Cheese->IsFree() &&
		FVector::Dist(Me->GetActorLocation(), Cheese->GetActorLocation()) <= Cheese->PickupRange)
	{
		Hint = TEXT("[E]  Pegar o queijo");
	}
	else if (const ARatTunnel* Tunnel = Me->GetOverlappingTunnel())
	{
		const ARatTunnel* Dest = Tunnel->GetDestination();
		Hint = Dest ? FString::Printf(TEXT("[E]  Atravessar por dentro  →  %s"), *Dest->DisplayName.ToString()) : FString(TEXT("Buraco de rato"));
		HintColor = FLinearColor(0.85f, 0.95f, 1.f);
	}
	else if (const URatMovementComponent* Move = Me->GetRatMovement(); Move && Move->IsClimbing())
	{
		Hint = TEXT("W/S subir e descer   •   Espaço pular da parede");
		HintColor = FLinearColor(0.75f, 1.f, 0.75f);
	}
	if (!Hint.IsEmpty())
	{
		const FVector2D TS = Measure(Hint, 0.82f);
		Pill(CX - TS.X * 0.5f - 22.f * S(), Y - TS.Y * 0.5f - 8.f * S(), TS.X + 44.f * S(), TS.Y + 16.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.6f));
		Text(Hint, CX, Y, HintColor, 0.82f, true, true);
	}
}

void ARatHUD::DrawDeathOverlay(const ARatuchoGameState* GS, ARatCharacter* Me)
{
	if (Me && !Me->IsDead())
	{
		return;
	}
	const float Since = static_cast<float>(GetWorld()->GetTimeSeconds() - GS->LocalDeathTime);
	// tela avermelha de leve e escurece nas bordas; o nome do assassino entra com um "soco"
	Panel(0.f, 0.f, Canvas->ClipX, Canvas->ClipY, FLinearColor(0.3f, 0.f, 0.f, 0.22f * FMath::Clamp(Since / 0.3f, 0.f, 1.f)));
	const float Pop = 1.f + 0.4f * FMath::Square(1.f - FMath::Clamp(Since / 0.2f, 0.f, 1.f));
	const FString Who = GS->LocalKilledBy.IsEmpty() ? TEXT("Você foi eliminado!") : FString::Printf(TEXT("%s eliminou você!"), *GS->LocalKilledBy);
	Text(Who, Canvas->ClipX * 0.5f + 2.f * S(), Canvas->ClipY * 0.2f + 2.f * S(), FLinearColor(0.f, 0.f, 0.f, 0.6f), 1.7f * Pop, true, true);
	Text(Who, Canvas->ClipX * 0.5f, Canvas->ClipY * 0.2f, FLinearColor(1.f, 0.5f, 0.45f), 1.7f * Pop, true, true);
	float Y = Canvas->ClipY * 0.2f + 46.f * S();
	if (!GS->LocalKilledWith.IsEmpty())
	{
		Text(GS->LocalKilledWith, Canvas->ClipX * 0.5f, Y, FLinearColor(1.f, 0.85f, 0.6f), 0.85f, true, true);
		Y += 30.f * S();
	}
	// vida que sobrou para quem te pegou (a câmera está virada para ele)
	if (const APlayerState* KPS = GS->LocalKillerPS.Get())
	{
		if (const ARatCharacter* KR = Cast<ARatCharacter>(KPS->GetPawn()); KR && !KR->IsDead())
		{
			Text(FString::Printf(TEXT("Ficou com %d de vida"), FMath::CeilToInt(KR->GetHealth())), Canvas->ClipX * 0.5f, Y, HudColors::White, 0.7f, true, true);
		}
	}
	const float Left = FMath::Max(0.f, GS->RespawnDelay - Since);
	Text(FString::Printf(TEXT("Reaparecendo em %.1f s"), Left), Canvas->ClipX * 0.5f, Canvas->ClipY * 0.72f, HudColors::White, 1.0f, true, true);
	Bar(Canvas->ClipX * 0.5f - 160.f * S(), Canvas->ClipY * 0.72f + 22.f * S(), 320.f * S(), 6.f * S(), 1.f - Left / FMath::Max(0.1f, GS->RespawnDelay), HudColors::Cheese);
}

void ARatHUD::DrawScoreboard(const ARatuchoGameState* GS, const FString& Title, float TopY)
{
	const TArray<ARatPlayerState*> Ranking = GetRanking(GS);
	const ARatPlayerState* Carrier = GS->GetCheeseCarrierState();
	const APlayerState* LocalPS = PlayerOwner ? PlayerOwner->PlayerState : nullptr;
	const float W = FMath::Min(900.f * S(), Canvas->ClipX - 40.f * S());
	const float RowH = 56.f * S();
	const float HeadH = 92.f * S();
	const float X = Canvas->ClipX * 0.5f - W * 0.5f;
	const float H = HeadH + 34.f * S() + Ranking.Num() * RowH + 20.f * S();

	// fundo: escurece a tela e mostra um cartão grande com cabeçalho dourado
	Panel(0.f, 0.f, Canvas->ClipX, Canvas->ClipY, FLinearColor(0.f, 0.f, 0.f, 0.35f));
	Pill(X, TopY, W, H, FLinearColor(0.06f, 0.05f, 0.07f, 0.92f), FLinearColor(1.f, 0.8f, 0.2f, 0.45f));
	RoundPanel(X, TopY, W, HeadH, 18.f * S(), FLinearColor(0.32f, 0.2f, 0.05f, 0.85f));
	if (LogoTex)
	{
		const float LW = 210.f * S();
		Tex(LogoTex, X + 10.f * S(), TopY + (HeadH - LW * 340.f / 1024.f) * 0.5f, LW, LW * 340.f / 1024.f);
	}
	Text(Title, X + W * 0.5f + 40.f * S(), TopY + HeadH * 0.5f - 10.f * S(), HudColors::Cheese, 1.35f, true, true);
	const bool bLive = GS->Phase == ERatMatchPhase::InProgress;
	if (bLive)
	{
		Text(FString::Printf(TEXT("Tempo restante  %s"), *FormatTime(GS->GetPhaseTimeRemaining())), X + W * 0.5f + 40.f * S(), TopY + HeadH * 0.5f + 20.f * S(), HudColors::White, 0.7f, true, true, false);
	}

	// colunas
	const float CRank = X + 34.f * S(), CPort = X + 92.f * S(), CName = X + 128.f * S();
	const float CLife = X + W * 0.46f, CKills = X + W * 0.66f, CDeaths = X + W * 0.77f, CCheese = X + W * 0.89f;
	float Y = TopY + HeadH + 10.f * S();
	const FLinearColor HeadC(0.85f, 0.8f, 0.7f);
	Text(TEXT("#"), CRank, Y + 10.f * S(), HeadC, 0.62f, true, true);
	Text(TEXT("RATO"), CName, Y + 10.f * S(), HeadC, 0.62f, false, true);
	Text(TEXT("VIDA"), CLife, Y + 10.f * S(), HeadC, 0.62f, false, true);
	Text(TEXT("ELIMINOU"), CKills, Y + 10.f * S(), HeadC, 0.62f, true, true);
	Text(TEXT("CAIU"), CDeaths, Y + 10.f * S(), HeadC, 0.62f, true, true);
	Text(TEXT("QUEIJO"), CCheese, Y + 10.f * S(), HeadC, 0.62f, true, true);
	Y += 26.f * S();
	Panel(X + 16.f * S(), Y - 2.f * S(), W - 32.f * S(), 1.5f * S(), FLinearColor(1.f, 1.f, 1.f, 0.12f));

	const FLinearColor Medal[3] = { FLinearColor(1.f, 0.78f, 0.15f), FLinearColor(0.8f, 0.83f, 0.88f), FLinearColor(0.85f, 0.52f, 0.28f) };
	for (int32 i = 0; i < Ranking.Num(); ++i)
	{
		const ARatPlayerState* PS = Ranking[i];
		const bool bLocal = PS == LocalPS;
		const bool bCarrier = PS == Carrier;
		const ARatCharacter* Pawn = PawnOf(PS);
		const bool bDead = !Pawn || Pawn->IsDead();
		const float RY = Y + 4.f * S();
		const float MidY = RY + (RowH - 8.f * S()) * 0.5f;
		RoundPanel(X + 14.f * S(), RY, W - 28.f * S(), RowH - 8.f * S(), 14.f * S(),
			bCarrier ? FLinearColor(1.f, 0.75f, 0.1f, 0.22f) : (bLocal ? FLinearColor(0.3f, 0.95f, 0.45f, 0.16f) : FLinearColor(1.f, 1.f, 1.f, (i % 2) ? 0.03f : 0.06f)));
		// posição: medalha
		const FLinearColor MC = i < 3 ? Medal[i] : FLinearColor(0.35f, 0.35f, 0.4f);
		Circle(FVector2D(CRank, MidY), 15.f * S(), MC, 24);
		Ring(FVector2D(CRank, MidY), 15.f * S(), 2.f * S(), FLinearColor(1.f, 1.f, 1.f, 0.35f), 24);
		Text(FString::FromInt(i + 1), CRank, MidY, i < 3 ? FLinearColor(0.15f, 0.08f, 0.02f) : HudColors::White, 0.8f, true, true);
		Portrait(FVector2D(CPort, MidY), 19.f * S(), PS, AccentFor(PS), bDead);
		FString Name = bLocal ? FString::Printf(TEXT("%s (você)"), *PS->GetPlayerName()) : PS->GetPlayerName();
		Text(Name, CName, MidY - (PS->IsABot() && !PS->Trait.IsEmpty() ? 8.f * S() : 0.f), bLocal ? HudColors::Local : HudColors::White, 0.85f, false, true);
		if (PS->IsABot() && !PS->Trait.IsEmpty())
		{
			Text(PS->Trait, CName, MidY + 12.f * S(), HudColors::Dim, 0.55f, false, true, false);
		}
		if (bDead)
		{
			Text(TEXT("eliminado"), CLife, MidY, HudColors::HealthLow, 0.62f, false, true, false);
		}
		else
		{
			const float Frac = Pawn->GetHealth() / FMath::Max(1.f, Pawn->GetMaxHealth());
			Bar(CLife, MidY - 5.f * S(), W * 0.14f, 10.f * S(), Frac, HealthColor(Frac));
		}
		Text(FString::FromInt(PS->Kills), CKills, MidY, HudColors::White, 1.0f, true, true);
		Text(FString::FromInt(PS->Deaths), CDeaths, MidY, HudColors::Dim, 1.0f, true, true);
		if (bCarrier)
		{
			CheeseIcon(FVector2D(CCheese, MidY), 13.f * S());
		}
		else
		{
			Text(TEXT("—"), CCheese, MidY, FLinearColor(1.f, 1.f, 1.f, 0.3f), 0.8f, true, true);
		}
		Y += RowH;
	}
	Text(TEXT("Vence quem estiver com o queijo quando o tempo acabar."), Canvas->ClipX * 0.5f, TopY + H + 20.f * S(), HudColors::Dim, 0.66f, true, true, false);
}

void ARatHUD::DrawEndScreen(const ARatuchoGameState* GS)
{
	// primeiros 5 s com vencedor: só o título, a tela fica livre para a comemoração; depois o ranking final
	const float SinceEnd = static_cast<float>(GS->GetServerWorldTimeSeconds() - GS->PhaseEndServerTime);
	const bool bCelebrate = GS->Winner && SinceEnd < 5.f;
	if (!bCelebrate)
	{
		Panel(0.f, 0.f, Canvas->ClipX, Canvas->ClipY, FLinearColor(0.f, 0.f, 0.f, 0.35f));
	}
	const float CX = Canvas->ClipX * 0.5f;
	const APlayerState* LocalPS = PlayerOwner ? PlayerOwner->PlayerState : nullptr;
	if (GS->Winner)
	{
		const bool bMe = GS->Winner == LocalPS;
		CheeseIcon(FVector2D(CX, Canvas->ClipY * 0.045f), 24.f * S());
		Text(bMe ? TEXT("VOCÊ VENCEU!") : FString::Printf(TEXT("%s VENCEU!"), *GS->Winner->GetPlayerName().ToUpper()), CX, Canvas->ClipY * 0.1f, HudColors::Cheese, 2.6f, true, true);
		Text(TEXT("Terminou a rodada com o queijo."), CX, Canvas->ClipY * 0.1f + 44.f * S(), HudColors::White, 0.95f, true, true, false);
	}
	else
	{
		Text(TEXT("NINGUÉM VENCEU"), CX, Canvas->ClipY * 0.09f, FLinearColor(1.f, 0.5f, 0.4f), 2.6f, true, true);
		Text(TEXT("O queijo ficou livre quando o tempo acabou — todos perderam."), CX, Canvas->ClipY * 0.09f + 44.f * S(), HudColors::White, 0.95f, true, true, false);
	}
	if (!bCelebrate)
	{
		DrawScoreboard(GS, TEXT("RANKING FINAL"), Canvas->ClipY * 0.2f);
	}
}
