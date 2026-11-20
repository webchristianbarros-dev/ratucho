#include "UI/RatMenus.h"
#include "UI/RatMenuStage.h"
#include "Materials/MaterialInstanceDynamic.h"

#include "Game/RatuchoMenuGameMode.h"
#include "Game/RatuchoTypes.h"
#include "Game/RatSettings.h"
#include "Framework/Application/SlateApplication.h"
#include "Player/RatPlayerController.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/Texture2D.h"
#include "Misc/CommandLine.h"
#include "Styling/CoreStyle.h"
#include "UI/RatSfx.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "RatuchoMenu"

namespace RatUI
{
	const FLinearColor Cream(0.98f, 0.93f, 0.82f);
	const FLinearColor Cheese(1.f, 0.78f, 0.12f);
	const FLinearColor Brown(0.32f, 0.2f, 0.12f);
	const FLinearColor Selected(1.f, 0.72f, 0.1f);
	const FLinearColor Button(0.22f, 0.15f, 0.1f);

	FSlateFontInfo Font(int32 Size, bool bBold = true)
	{
		return FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", Size);
	}

	const FSlateBrush* White()
	{
		return FCoreStyle::Get().GetBrush("GenericWhiteBox");
	}

	/** Botão padrão do Ratucho. Todo botão visível executa uma ação. */
	TSharedRef<SWidget> MakeButton(const FText& Label, FOnClicked OnClicked, TAttribute<FSlateColor> Color = FSlateColor(Button), float Width = 420.f, int32 FontSize = 22)
	{
		return SNew(SBox)
			.WidthOverride(Width)
			.Padding(FMargin(0.f, 6.f))
			[
				SNew(SButton)
				.ButtonColorAndOpacity_Lambda([Color]() { return Color.Get().GetSpecifiedColor(); })
				.HAlign(HAlign_Center)
				.VAlign(VAlign_Center)
				.ContentPadding(FMargin(18.f, 12.f))
				.OnClicked_Lambda([OnClicked]()
				{
					RatSfx::PlayCue(nullptr, ERatSfx::UiClick);
					return OnClicked.Execute();
				})
				[
					SNew(STextBlock)
					.Text(Label)
					.Font(Font(FontSize))
					.ColorAndOpacity(FSlateColor(FLinearColor::White))
				]
			];
	}

	TSharedRef<SWidget> MakeLabel(const TAttribute<FText>& Txt, int32 Size, const FLinearColor& Color, bool bBold = true)
	{
		return SNew(STextBlock).Text(Txt).Font(Font(Size, bBold)).ColorAndOpacity(FSlateColor(Color)).Justification(ETextJustify::Center);
	}
}

// ============================================================================
// SRatInGameMenu
// ============================================================================

// (SRatInGameMenu::Construct fica no fim do arquivo, com as peças do kit)

// ============================================================================
// SRatMainMenu — RATAZANA
// ============================================================================

namespace RatMenu
{
	const FLinearColor Cream(1.f, 0.95f, 0.84f);
	const FLinearColor Yellow(1.f, 0.82f, 0.18f);
	const FLinearColor DarkBrown(0.16f, 0.08f, 0.03f);
	const FLinearColor Outline(0.12f, 0.06f, 0.02f, 1.f);

	FSlateFontInfo Font(int32 Size, float OutlineSize = 2.f, const char* Face = "Black")
	{
		FSlateFontInfo F = FCoreStyle::GetDefaultFontStyle(Face, Size);
		F.OutlineSettings.OutlineSize = FMath::RoundToInt(OutlineSize);
		F.OutlineSettings.OutlineColor = Outline;
		return F;
	}

	TSharedRef<STextBlock> Label(const TAttribute<FText>& Txt, int32 Size, const FLinearColor& Color = Cream, float OutlineSize = 2.f)
	{
		return SNew(STextBlock).Text(Txt).Font(Font(Size, OutlineSize)).ColorAndOpacity(FSlateColor(Color))
			.Justification(ETextJustify::Center)
			.ShadowOffset(FVector2D(0.f, 3.f)).ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.45f));
	}

	const FButtonStyle& NoStyle()
	{
		static FButtonStyle S = FButtonStyle()
			.SetNormal(FSlateNoResource()).SetHovered(FSlateNoResource()).SetPressed(FSlateNoResource()).SetDisabled(FSlateNoResource())
			.SetNormalPadding(FMargin(0.f)).SetPressedPadding(FMargin(0.f));
		return S;
	}

	/** Dicas da tela de carregamento. */
	const TArray<FText>& Tips()
	{
		static const TArray<FText> T = {
			LOCTEXT("Tip1", "Termine a partida com o queijo para vencer!"),
			LOCTEXT("Tip2", "O queijo deixa um rastro dourado: siga o brilho no mapa."),
			LOCTEXT("Tip3", "Teclas 1 a 4 ou a rodinha do mouse trocam de arma."),
			LOCTEXT("Tip4", "A gosma verde e o ketchup acertam em área: mire perto dos ratos."),
			LOCTEXT("Tip5", "Quem carrega o queijo fica mais lento. Proteja-se atrás dos móveis!"),
			LOCTEXT("Tip6", "Segure Shift para correr e Espaço para pular nos balcões."),
		};
		return T;
	}
}

const FSlateBrush* SRatMainMenu::Brush(const FString& Name)
{
	if (const TSharedPtr<FSlateBrush>* Found = Brushes.Find(Name))
	{
		return Found->Get();
	}
	TSharedPtr<FSlateBrush> B = MakeShared<FSlateBrush>();
	const FString Path = FString::Printf(TEXT("/Game/Ratucho/UI/Textures/%s.%s"), *Name, *Name);
	if (UTexture2D* T = LoadObject<UTexture2D>(nullptr, *Path))
	{
		Textures.Add(TStrongObjectPtr<UTexture2D>(T));
		B->SetResourceObject(T);
		B->ImageSize = FVector2D(T->GetSizeX(), T->GetSizeY());
		B->DrawAs = ESlateBrushDrawType::Image;
	}
	else
	{
		B->DrawAs = ESlateBrushDrawType::NoDrawType;
	}
	Brushes.Add(Name, B);
	return B.Get();
}

const FSlateBrush* SRatMainMenu::StageBrush(int32 Index)
{
	if (!StageBrushes[Index].IsValid())
	{
		ARatMenuStage* S = Owner.IsValid() ? Owner->GetStage(Index) : nullptr;
		UMaterialInstanceDynamic* M = S ? S->GetUIMaterial() : nullptr;
		if (!M)
		{
			static int32 Warned = 0;
			if (Warned++ < 5)
			{
				UE_LOG(LogTemp, Warning, TEXT("[Stage] sem pincel %d: dono=%d estudio=%s"), Index, Owner.IsValid() ? 1 : 0, *GetNameSafe(S));
			}
			return &NoBrush;
		}
		StageBrushes[Index] = MakeShared<FSlateBrush>();
		StageBrushes[Index]->SetResourceObject(M);   // material: cor da captura, opacidade = 1 - alfa (r.PostProcessing.PropagateAlpha)
		StageBrushes[Index]->ImageSize = FVector2D(900.f, 1200.f);
		StageBrushes[Index]->DrawAs = ESlateBrushDrawType::Image;
		UE_LOG(LogTemp, Verbose, TEXT("[Stage] pincel %d criado com %s (pai %s)"), Index, *GetNameSafe(M), *GetNameSafe(M->Parent));
	}
	return StageBrushes[Index].Get();
}

FString SRatMainMenu::RatAsset() const
{
	return RatuchoDefaults::CharacterAssetName(static_cast<ERatCharacterType>(CharacterIdx));
}

void SRatMainMenu::GoTo(int32 NewPage)
{
	Page = NewPage;
	PageTime = 0.0;
}

void SRatMainMenu::Construct(const FArguments& InArgs)
{
	Owner = InArgs._Owner;
	MaxBots = FMath::Max(0, InArgs._MaxBots);
	NumBots = FMath::Clamp(InArgs._DefaultBots, 0, MaxBots);
	Page = FMath::Clamp(InArgs._StartPage, 0, 4);
	CharacterIdx = FMath::Clamp(InArgs._StartChar, 0, 2);
	for (int32 S = 0; S < 3; ++S)
	{
		Acc[S] = FMath::Clamp(InArgs._StartAcc[S], -1, RatuchoDefaults::Accessories(S).Num() - 1);
	}
	int32 StartCloth = -1;   // testes: -RatMenuTop=N -RatMenuBottom=N
	if (FParse::Value(FCommandLine::Get(), TEXT("RatMenuTop="), StartCloth)) { Acc[3] = FMath::Clamp(StartCloth, -1, RatuchoDefaults::Accessories(3).Num() - 1); }
	if (FParse::Value(FCommandLine::Get(), TEXT("RatMenuBottom="), StartCloth)) { Acc[4] = FMath::Clamp(StartCloth, -1, RatuchoDefaults::Accessories(4).Num() - 1); }
	if (FParse::Value(FCommandLine::Get(), TEXT("RatMenuSlot="), StartCloth)) { WardrobeSlot = FMath::Clamp(StartCloth, 0, 4); }
	TipIndex = FMath::RandRange(0, RatMenu::Tips().Num() - 1);
	NoBrush.DrawAs = ESlateBrushDrawType::NoDrawType;
	TileBrush = MakeShared<FSlateRoundedBoxBrush>(FLinearColor(0.1f, 0.05f, 0.02f, 0.72f), 16.f, FLinearColor(0.42f, 0.24f, 0.1f, 1.f), 3.f);
	TileSelBrush = MakeShared<FSlateRoundedBoxBrush>(FLinearColor(0.35f, 0.2f, 0.05f, 0.9f), 16.f, RatMenu::Yellow, 5.f);

	ChildSlot
	[
		SNew(SOverlay)
		// fundo: a cozinha do jogo, desfocada e escurecida
		+ SOverlay::Slot()
		[
			SNew(SScaleBox).Stretch(EStretch::ScaleToFill)
			[
				SNew(SImage).Image(Brush(TEXT("T_M_Background")))
			]
		]
		+ SOverlay::Slot()
		[
			SNew(SBackgroundBlur).BlurStrength_Lambda([this]() { return Page == Intro ? 2.f : ((Page == Setup || Page == Settings) ? 9.f : 5.f); })
		]
		+ SOverlay::Slot()
		[
			SNew(SImage).Image(FCoreStyle::Get().GetBrush("GenericWhiteBox"))
			.ColorAndOpacity_Lambda([this]()
			{
				const float A = Page == Intro ? 0.55f : (Page == Setup ? 0.42f : (Page == Settings ? 0.55f : 0.3f));
				return FSlateColor(FLinearColor(0.08f, 0.04f, 0.02f, A));
			})
		]
		+ SOverlay::Slot()
		[
			SNew(SWidgetSwitcher)
			.WidgetIndex_Lambda([this]() { return Page; })
			+ SWidgetSwitcher::Slot()[BuildIntro()]
			+ SWidgetSwitcher::Slot()[BuildHome()]
			+ SWidgetSwitcher::Slot()[BuildSetup()]
			+ SWidgetSwitcher::Slot()[BuildLoading()]
			+ SWidgetSwitcher::Slot()[BuildSettings()]
		]
	];

	// voltou para o menu porque não achou a partida do amigo: avisa (antes só voltava, sem explicar)
	if (Owner.IsValid() && Owner->GetWorld() && Owner->GetWorld()->URL.HasOption(TEXT("closed")) && !ARatMenuPlayerController::LastJoinAddress.IsEmpty())
	{
		StatusMsg = FText::Format(LOCTEXT("JoinFailed", "Nenhuma partida aberta em {0}. Para jogar com bots, use JOGAR."),
			FText::FromString(ARatMenuPlayerController::LastJoinAddress));
		ARatMenuPlayerController::LastJoinAddress.Reset();
		Page = Home;
	}
}

void SRatMainMenu::CaptureBind(const FKey& Key)
{
	if (WaitingBind < 0)
	{
		return;
	}
	if (Key != EKeys::Escape)
	{
		RatSettings::FData& D = RatSettings::Get();
		// a mesma tecla em outra ação: troca as duas de lugar (nunca fica ação sem tecla)
		for (int32 i = 0; i < static_cast<int32>(ERatBind::Count); ++i)
		{
			if (i != WaitingBind && D.Keys[i] == Key) { D.Keys[i] = D.Keys[WaitingBind]; }
		}
		D.Keys[WaitingBind] = Key;
		RatSettings::Save();
	}
	WaitingBind = -1;
}

void SRatMainMenu::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	Time += InDeltaTime;
	PageTime += InDeltaTime;
	// estúdios 3D: só filma o que está na tela; o da seleção acompanha rato/roupas/arma escolhidos
	if (Owner.IsValid())
	{
		for (int32 i = 0; i < 3; ++i)
		{
			if (ARatMenuStage* S = Owner->GetStage(i))
			{
				S->SetLive(i < 2 ? (Page == Home) : (Page == Setup));
			}
		}
		if (ARatMenuStage* S = Owner->GetStage(2))
		{
			S->SetLook(CharacterIdx, Acc, Weapon);
		}
	}
	if (Page == Intro && PageTime > 4.5)
	{
		GoTo(Home);
	}
	// Carregando: espera alguns quadros com a tela desenhada antes de abrir o mapa (o OpenLevel trava a janela).
	if (Page == Loading && !bLaunched && PageTime > 0.6)
	{
		bLaunched = true;
		Launch();
	}
}

FReply SRatMainMenu::OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	if (WaitingBind >= 0)
	{
		CaptureBind(MouseEvent.GetEffectingButton());   // botões do mouse também viram tecla
		return FReply::Handled();
	}
	if (Page == Intro && PageTime > 0.4)
	{
		RatSfx::PlayCue(nullptr, ERatSfx::UiClick);
		GoTo(Home);
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

FReply SRatMainMenu::OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent)
{
	if (WaitingBind >= 0)
	{
		CaptureBind(InKeyEvent.GetKey());
		return FReply::Handled();
	}
	if (Page == Intro && PageTime > 0.4)
	{
		GoTo(Home);
		return FReply::Handled();
	}
	if ((Page == Setup || Page == Settings) && InKeyEvent.GetKey() == EKeys::Escape)
	{
		GoTo(Home);
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

void SRatMainMenu::Launch()
{
	if (!Owner.IsValid())
	{
		return;
	}
	if (bJoinMode)
	{
		Owner->JoinMatch(AddressBox.IsValid() ? AddressBox->GetText().ToString() : FString(), Weapon, CharacterIdx, Acc[0], Acc[1], Acc[2], Acc[3], Acc[4]);
	}
	else
	{
		Owner->StartMatch(NumBots, Weapon, CharacterIdx, Acc[0], Acc[1], Acc[2], Acc[3], Acc[4]);
	}
}

TSharedRef<SWidget> SRatMainMenu::ImageButton(const FString& Tex, const FVector2D& Size, const TSharedRef<SWidget>& Content, TFunction<void()> OnClick, TAttribute<bool> Selected)
{
	TSharedRef<TWeakPtr<SButton>> Weak = MakeShared<TWeakPtr<SButton>>();
	TSharedPtr<SButton> Btn;
	TSharedRef<SWidget> Root = SNew(SBox).WidthOverride(Size.X).HeightOverride(Size.Y)
	[
		SAssignNew(Btn, SButton)
		.ButtonStyle(&RatMenu::NoStyle())
		.ContentPadding(FMargin(0.f))
		.HAlign(HAlign_Fill).VAlign(VAlign_Fill)
		.OnClicked_Lambda([this, OnClick]()
		{
			// logo após trocar de tela, ignora o clique: o clique de "CLIQUE PARA COMEÇAR" caía no botão
			// "PARTIDA DE AMIGO" (mesmo lugar da tela) e abria o "ENTRAR NA PARTIDA" por engano
			if (PageTime < 0.35)
			{
				return FReply::Handled();
			}
			RatSfx::PlayCue(nullptr, ERatSfx::UiClick);
			if (OnClick) { OnClick(); }
			return FReply::Handled();
		})
		[
			SNew(SOverlay)
			+ SOverlay::Slot()
			[
				SNew(SImage).Image(Brush(Tex))
				.ColorAndOpacity_Lambda([Weak, Selected]()
				{
					const TSharedPtr<SButton> B = Weak->Pin();
					const bool bHot = (B.IsValid() && B->IsHovered()) || Selected.Get();
					return FSlateColor(bHot ? FLinearColor(1.12f, 1.08f, 1.f) : FLinearColor(0.93f, 0.9f, 0.88f));
				})
			]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				Content
			]
		]
	];
	*Weak = Btn;
	Btn->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	Btn->SetRenderTransform(TAttribute<TOptional<FSlateRenderTransform>>::CreateLambda([Weak, Selected]()
	{
		float S = Selected.Get() ? 1.05f : 1.f;
		if (const TSharedPtr<SButton> B = Weak->Pin())
		{
			if (B->IsPressed()) { S = 0.95f; }
			else if (B->IsHovered()) { S = FMath::Max(S, 1.06f); }
		}
		return TOptional<FSlateRenderTransform>(FSlateRenderTransform(S));
	}));
	return Root;
}

// ---------------------------------------------------------------------------- abertura

TSharedRef<SWidget> SRatMainMenu::BuildIntro()
{
	return SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			SNew(SBox).WidthOverride(1200.f).HeightOverride(396.f)
			.RenderTransformPivot(FVector2D(0.5f, 0.5f))
			.RenderTransform_Lambda([this]()
			{
				// entra crescendo com um "quique" e depois respira devagar
				const float T = FMath::Clamp(static_cast<float>(PageTime) / 0.9f, 0.f, 1.f);
				const float Pop = 1.f + 0.12f * FMath::Sin(T * PI) * (1.f - T);
				const float Breath = 1.f + 0.015f * FMath::Sin(static_cast<float>(Time) * 2.f);
				return TOptional<FSlateRenderTransform>(FSlateRenderTransform((0.7f + 0.3f * FMath::InterpEaseOut(0.f, 1.f, T, 3.f)) * Pop * Breath));
			})
			[
				SNew(SImage).Image(Brush(TEXT("T_Logo_Ratazana")))
				.ColorAndOpacity_Lambda([this]() { return FSlateColor(FLinearColor(1.f, 1.f, 1.f, FMath::Clamp(static_cast<float>(PageTime) / 0.6f, 0.f, 1.f))); })
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 40.f, 0.f, 0.f)
		[
			RatMenu::Label(LOCTEXT("PressAny", "CLIQUE PARA COMEÇAR"), 30)
		]
	];
}

// ---------------------------------------------------------------------------- início

TSharedRef<SWidget> SRatMainMenu::BuildHome()
{
	TWeakObjectPtr<ARatMenuPlayerController> W = Owner;
	const FVector2D PlankSize(600.f, 96.f);

	// ratos 3D ao vivo (estúdios 0 e 1), animados de verdade
	auto Showcase = [this](int32 StageIdx)
	{
		return SNew(SBox).WidthOverride(480.f).HeightOverride(640.f)
			[
				SNew(SImage).Image_Lambda([this, StageIdx]() { return StageBrush(StageIdx); })
			];
	};

	return SNew(SOverlay)
		// ratos de enfeite nas laterais
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(40.f, 0.f, 0.f, 10.f)
		[
			Showcase(0)
		]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0.f, 0.f, 40.f, 10.f)
		[
			Showcase(1)
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 26.f)
			[
				SNew(SBox).WidthOverride(860.f).HeightOverride(284.f)
				.RenderTransformPivot(FVector2D(0.5f, 0.5f))
				.RenderTransform_Lambda([this]()
				{
					return TOptional<FSlateRenderTransform>(FSlateRenderTransform(FVector2f(0.f, 6.f * FMath::Sin(static_cast<float>(Time) * 1.6f))));
				})
				[
					SNew(SImage).Image(Brush(TEXT("T_Logo_Ratazana")))
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 6.f)
			[
				// aviso (ex.: a partida do amigo não foi encontrada)
				SNew(SBox).WidthOverride(900.f)
				.Visibility_Lambda([this]() { return StatusMsg.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
				[
					SNew(STextBlock).Text_Lambda([this]() { return StatusMsg; }).Font(RatMenu::Font(22, 2.f, "Bold"))
					.ColorAndOpacity(FSlateColor(RatMenu::Yellow)).Justification(ETextJustify::Center).AutoWrapText(true)
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 14.f)
			[
				ImageButton(TEXT("T_M_CheesePlate"), FVector2D(470.f, 210.f),
					RatMenu::Label(LOCTEXT("Play", "JOGAR"), 64, RatMenu::Cream, 4.f),
					[this]() { bJoinMode = false; GoTo(Setup); })
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 6.f)
			[
				// entrar na partida que um amigo abriu na mesma rede (JOGAR já cria a sua, com bots)
				ImageButton(TEXT("T_M_Plank"), PlankSize,
					RatMenu::Label(LOCTEXT("JoinFriend", "PARTIDA DE AMIGO"), 28),
					[this]() { bJoinMode = true; StatusMsg = FText::GetEmpty(); GoTo(Setup); })
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 6.f)
			[
				ImageButton(TEXT("T_M_Plank"), PlankSize,
					RatMenu::Label(LOCTEXT("SettingsBtn", "CONFIGURAÇÕES"), 28),
					[this]() { StatusMsg = FText::GetEmpty(); GoTo(Settings); })
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 6.f)
			[
				ImageButton(TEXT("T_M_Plank"), PlankSize,
					RatMenu::Label(LOCTEXT("QuitBtn", "SAIR"), 28),
					[W]() { if (W.IsValid()) { W->QuitGame(); } })
			]
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0.f, 0.f, 0.f, 18.f)
		[
			SNew(STextBlock).Text(LOCTEXT("Footer", "Pegue o queijo. Segure até o fim. Sobreviva à cozinha."))
			.Font(RatMenu::Font(16, 1.f, "Bold")).ColorAndOpacity(FSlateColor(FLinearColor(1.f, 0.92f, 0.75f, 0.85f)))
		];
}

// ---------------------------------------------------------------------------- configurações

TSharedRef<SWidget> SRatMainMenu::SmallPlank(const TAttribute<FText>& Label, TFunction<void()> OnClick, float Width)
{
	return ImageButton(TEXT("T_M_Plank"), FVector2D(Width, 58.f), RatMenu::Label(Label, 24), OnClick);
}

TSharedRef<SWidget> SRatMainMenu::SettingRow(const FText& Name, const TSharedRef<SWidget>& Control)
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
		[
			SNew(STextBlock).Text(Name).Font(RatMenu::Font(22, 2.f, "Bold")).ColorAndOpacity(FSlateColor(RatMenu::Cream))
		]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			Control
		];
}

TSharedRef<SWidget> SRatMainMenu::BuildSettings()
{
	TWeakObjectPtr<ARatMenuPlayerController> W = Owner;
	auto Value = [this](TAttribute<FText> Txt, float Width)
	{
		return SNew(SBox).WidthOverride(Width).HeightOverride(52.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(SBorder).BorderImage(TileBrush.Get()).HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(FMargin(12.f, 4.f))
				[
					SNew(STextBlock).Text(Txt).Font(RatMenu::Font(22, 2.f, "Bold")).ColorAndOpacity(FSlateColor(RatMenu::Yellow))
				]
			];
	};

	// coluna da esquerda: imagem, som e mouse
	TSharedRef<SVerticalBox> Left = SNew(SVerticalBox);
	auto AddLeft = [&Left](const TSharedRef<SWidget>& Row) { Left->AddSlot().AutoHeight().Padding(0.f, 7.f)[Row]; };
	AddLeft(RatMenu::Label(LOCTEXT("SetGame", "JOGO"), 30, RatMenu::Yellow));
	AddLeft(SettingRow(LOCTEXT("SetGfx", "Qualidade gráfica"),
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[Value(TAttribute<FText>::CreateLambda([W]() { return W.IsValid() ? W->GetGraphicsQualityLabel() : FText::GetEmpty(); }), 210.f)]
		+ SHorizontalBox::Slot().AutoWidth().Padding(8.f, 0.f, 0.f, 0.f)[SmallPlank(LOCTEXT("Cycle", ">"), [W]() { if (W.IsValid()) { W->CycleGraphicsQuality(); } })]));
	AddLeft(SettingRow(LOCTEXT("SetScreen", "Tela"),
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[Value(TAttribute<FText>::CreateLambda([W]()
		{
			return (W.IsValid() && W->IsFullscreen()) ? LOCTEXT("Full", "Tela cheia") : LOCTEXT("Windowed", "Janela");
		}), 210.f)]
		+ SHorizontalBox::Slot().AutoWidth().Padding(8.f, 0.f, 0.f, 0.f)[SmallPlank(LOCTEXT("Cycle2", ">"), [W]() { if (W.IsValid()) { W->ToggleFullscreen(); } })]));
	auto Stepper = [this, &Value](TAttribute<FText> Txt, TFunction<void(float)> Step)
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[SmallPlank(LOCTEXT("Minus", "-"), [Step]() { Step(-1.f); })]
			+ SHorizontalBox::Slot().AutoWidth().Padding(8.f, 0.f)[Value(Txt, 130.f)]
			+ SHorizontalBox::Slot().AutoWidth()[SmallPlank(LOCTEXT("Plus", "+"), [Step]() { Step(1.f); })];
	};
	AddLeft(SettingRow(LOCTEXT("SetVol", "Volume"), Stepper(
		TAttribute<FText>::CreateLambda([]() { return FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(RatSettings::Get().MasterVolume * 100.f))); }),
		[W](float D)
		{
			RatSettings::FData& S = RatSettings::Get();
			S.MasterVolume = FMath::Clamp(FMath::RoundToFloat((S.MasterVolume + D * 0.1f) * 10.f) / 10.f, 0.f, 1.f);
			RatSettings::Save();
			if (W.IsValid()) { RatSettings::ApplyAudio(W->GetWorld()); }
		})));
	AddLeft(SettingRow(LOCTEXT("SetSens", "Sensibilidade do mouse"), Stepper(
		TAttribute<FText>::CreateLambda([]() { return FText::FromString(FString::Printf(TEXT("%.1f"), RatSettings::Get().MouseSensitivity)); }),
		[](float D)
		{
			RatSettings::FData& S = RatSettings::Get();
			S.MouseSensitivity = FMath::Clamp(FMath::RoundToFloat((S.MouseSensitivity + D * 0.1f) * 10.f) / 10.f, 0.2f, 2.5f);
			RatSettings::Save();
		})));
	AddLeft(SettingRow(LOCTEXT("SetInvert", "Inverter mouse (cima/baixo)"),
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[Value(TAttribute<FText>::CreateLambda([]() { return RatSettings::Get().bInvertY ? LOCTEXT("Yes", "Sim") : LOCTEXT("No", "Não"); }), 130.f)]
		+ SHorizontalBox::Slot().AutoWidth().Padding(8.f, 0.f, 0.f, 0.f)[SmallPlank(LOCTEXT("Cycle3", ">"), []() { RatSettings::Get().bInvertY = !RatSettings::Get().bInvertY; RatSettings::Save(); })]));

	// coluna da direita: teclas (clique e aperte a nova tecla ou botão do mouse)
	TSharedRef<SVerticalBox> Right = SNew(SVerticalBox);
	Right->AddSlot().AutoHeight().Padding(0.f, 7.f)[RatMenu::Label(LOCTEXT("SetKeys", "CONTROLES"), 30, RatMenu::Yellow)];
	for (int32 i = 0; i < static_cast<int32>(ERatBind::Count); ++i)
	{
		Right->AddSlot().AutoHeight().Padding(0.f, 2.f)
		[
			SettingRow(RatSettings::BindName(static_cast<ERatBind>(i)),
				ImageButton(TEXT("T_M_Plank"), FVector2D(250.f, 46.f),
					SNew(STextBlock).Font(RatMenu::Font(18, 2.f, "Bold"))
					.ColorAndOpacity_Lambda([this, i]() { return FSlateColor(WaitingBind == i ? RatMenu::Yellow : RatMenu::Cream); })
					.Text_Lambda([this, i]()
					{
						return WaitingBind == i ? LOCTEXT("PressKey", "aperte uma tecla...") : RatSettings::KeyLabel(RatSettings::Get().Keys[i]);
					}),
					[this, i]()
					{
						WaitingBind = i;
						FSlateApplication::Get().SetKeyboardFocus(SharedThis(this), EFocusCause::SetDirectly);
					},
					TAttribute<bool>::CreateLambda([this, i]() { return WaitingBind == i; }))
			)
		];
	}
	Right->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0.f, 8.f, 0.f, 0.f)
	[
		ImageButton(TEXT("T_M_Plank"), FVector2D(300.f, 52.f), RatMenu::Label(LOCTEXT("ResetKeys", "TECLAS PADRÃO"), 20), [this]()
		{
			for (int32 i = 0; i < static_cast<int32>(ERatBind::Count); ++i) { RatSettings::Get().Keys[i] = RatSettings::DefaultKey(static_cast<ERatBind>(i)); }
			RatSettings::Save();
			WaitingBind = -1;
		})
	];

	return SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 10.f)
		[
			SNew(SBox).WidthOverride(640.f).HeightOverride(100.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_Plank")))]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[RatMenu::Label(LOCTEXT("SettingsTitle", "CONFIGURAÇÕES"), 46)]
			]
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SBorder).BorderImage(TileBrush.Get()).Padding(FMargin(34.f, 20.f))
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(660.f)[Left]]
				+ SHorizontalBox::Slot().AutoWidth().Padding(46.f, 0.f, 0.f, 0.f)[SNew(SBox).WidthOverride(620.f)[Right]]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 16.f, 0.f, 0.f)
		[
			ImageButton(TEXT("T_M_Plank"), FVector2D(340.f, 84.f), RatMenu::Label(LOCTEXT("SetBack", "VOLTAR"), 30), [this]() { WaitingBind = -1; GoTo(Home); })
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 8.f, 0.f, 0.f)
		[
			SNew(STextBlock).Text(LOCTEXT("SetHint", "As setas do teclado também andam e dirigem. 1 a 4 ou a rodinha trocam de arma; Esc pausa."))
			.Font(RatMenu::Font(16, 1.f, "Bold")).ColorAndOpacity(FSlateColor(FLinearColor(1.f, 0.92f, 0.75f, 0.85f)))
		]
	];
}

// ---------------------------------------------------------------------------- escolha do rato + guarda-roupa

TSharedRef<SWidget> SRatMainMenu::BuildShowcase()
{
	// o rato escolhido, 3D ao vivo (estúdio 2), já com as roupas e a arma: o que se vê é o que vai para o jogo
	TSharedRef<SOverlay> Rat = SNew(SOverlay)
		+ SOverlay::Slot()
		[
			SNew(SImage).Image_Lambda([this]() { return StageBrush(2); })
		];

	auto Arrow = [this](const FText& Glyph, int32 Dir)
	{
		return ImageButton(TEXT("T_M_PlankSmall"), FVector2D(118.f, 96.f), RatMenu::Label(Glyph, 46, RatMenu::Yellow, 3.f),
			[this, Dir]() { CharacterIdx = (CharacterIdx + Dir + 3) % 3; });
	};

	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			SNew(SOverlay)
			// pedestal embaixo, rato em pé em cima dele
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom)
			[
				SNew(SBox).WidthOverride(580.f).HeightOverride(358.f)
				[
					SNew(SImage).Image(Brush(TEXT("T_M_Pedestal")))
				]
			]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0.f, 0.f, 0.f, 150.f)
			[
				SNew(SBox).WidthOverride(465.f).HeightOverride(620.f)
				.RenderTransformPivot(FVector2D(0.5f, 1.f))
				.RenderTransform_Lambda([this]()
				{
					return TOptional<FSlateRenderTransform>(FSlateRenderTransform(FScale2f(1.f, 1.f + 0.01f * FMath::Sin(static_cast<float>(Time) * 2.6f))));
				})
				[
					Rat
				]
			]
			+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(0.f, 0.f, 0.f, 120.f)
			[
				Arrow(LOCTEXT("Prev", "<"), -1)
			]
			+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(0.f, 0.f, 0.f, 120.f)
			[
				Arrow(LOCTEXT("Next", ">"), 1)
			]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)
			[
				SNew(SBox).WidthOverride(780.f).HeightOverride(760.f) // define a área do palco
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, -40.f, 0.f, 0.f)
		[
			SNew(SBox).WidthOverride(520.f).HeightOverride(116.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_PlateInset")))]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					RatMenu::Label(TAttribute<FText>::CreateLambda([this]() { return RatuchoDefaults::CharacterDisplayName(static_cast<ERatCharacterType>(CharacterIdx)).ToUpper(); }), 44, RatMenu::Yellow, 3.f)
				]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 6.f, 0.f, 0.f)
		[
			SNew(SBox).WidthOverride(600.f)
			[
				SNew(STextBlock).Font(RatMenu::Font(18, 1.f, "Bold")).ColorAndOpacity(FSlateColor(RatMenu::Cream))
				.Justification(ETextJustify::Center).AutoWrapText(true)
				.Text_Lambda([this]() { return RatuchoDefaults::CharacterDescription(static_cast<ERatCharacterType>(CharacterIdx)); })
			]
		];
}

TSharedRef<SWidget> SRatMainMenu::BuildSlotGrid(int32 Slot)
{
	TSharedRef<SWrapBox> Grid = SNew(SWrapBox).PreferredSize(5 * 120.f).UseAllottedSize(false).InnerSlotPadding(FVector2D(10.f, 10.f)).HAlign(HAlign_Center);
	const TArrayView<const FRatAccessory> Cat = RatuchoDefaults::Accessories(Slot);
	for (int32 i = -1; i < Cat.Num(); ++i)
	{
		const FString Icon = i < 0 ? FString(TEXT("T_M_Cross")) : FString::Printf(TEXT("T_M_Item_%s"), Cat[i].Id);
		TSharedRef<TWeakPtr<SButton>> Weak = MakeShared<TWeakPtr<SButton>>();
		TSharedPtr<SButton> Btn;
		Grid->AddSlot()
		[
			SNew(SBox).WidthOverride(108.f).HeightOverride(108.f)
			[
				SAssignNew(Btn, SButton)
				.ButtonStyle(&RatMenu::NoStyle())
				.ContentPadding(FMargin(0.f))
				.OnClicked_Lambda([this, Slot, i]()
				{
					RatSfx::PlayCue(nullptr, ERatSfx::UiClick);
					Acc[Slot] = i;
					return FReply::Handled();
				})
				[
					SNew(SBorder)
					.BorderImage_Lambda([this, Slot, i, Weak]()
					{
						const TSharedPtr<SButton> B = Weak->Pin();
						return (Acc[Slot] == i || (B.IsValid() && B->IsHovered())) ? TileSelBrush.Get() : TileBrush.Get();
					})
					.HAlign(HAlign_Center).VAlign(VAlign_Center)
					.Padding(FMargin(8.f))
					[
						SNew(SBox).WidthOverride(i < 0 ? 66.f : 92.f).HeightOverride(i < 0 ? 66.f : 92.f)
						[
							SNew(SImage).Image(Brush(Icon))
						]
					]
				]
			]
		];
		*Weak = Btn;
		Btn->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
		Btn->SetRenderTransform(TAttribute<TOptional<FSlateRenderTransform>>::CreateLambda([this, Slot, i, Weak]()
		{
			const TSharedPtr<SButton> B = Weak->Pin();
			const float S = (B.IsValid() && B->IsPressed()) ? 0.94f : ((B.IsValid() && B->IsHovered()) ? 1.07f : (Acc[Slot] == i ? 1.03f : 1.f));
			return TOptional<FSlateRenderTransform>(FSlateRenderTransform(S));
		}));
	}
	return Grid;
}

TSharedRef<SWidget> SRatMainMenu::BuildWardrobe()
{
	static const TCHAR* TabIcons[5] = { TEXT("T_M_IconHat"), TEXT("T_M_IconGlasses"), TEXT("T_M_Item_RedScarf"), TEXT("T_M_IconShirt"), TEXT("T_M_Item_Jeans") };
	const FText TabNames[5] = { LOCTEXT("SlotHead", "CABEÇA"), LOCTEXT("SlotEyes", "OLHOS"), LOCTEXT("SlotNeck", "PESCOÇO"), LOCTEXT("SlotTop", "ROUPA"), LOCTEXT("SlotBottom", "CALÇA") };

	TSharedRef<SHorizontalBox> Tabs = SNew(SHorizontalBox);
	for (int32 S = 0; S < 5; ++S)
	{
		Tabs->AddSlot().AutoWidth().Padding(8.f, 0.f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				ImageButton(TabIcons[S], FVector2D(100.f, 100.f), SNullWidget::NullWidget, [this, S]() { WardrobeSlot = S; },
					TAttribute<bool>::CreateLambda([this, S]() { return WardrobeSlot == S; }))
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 2.f, 0.f, 0.f)
			[
				SNew(STextBlock).Text(TabNames[S]).Font(RatMenu::Font(18, 2.f))
				.ColorAndOpacity_Lambda([this, S]() { return FSlateColor(WardrobeSlot == S ? RatMenu::Yellow : RatMenu::Cream); })
			]
		];
	}

	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 8.f)
		[
			Tabs
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			SNew(SBox).WidthOverride(760.f).HeightOverride(429.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_Board")))]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(FMargin(60.f, 46.f, 60.f, 46.f))
				[
					SNew(SWidgetSwitcher)
					.WidgetIndex_Lambda([this]() { return WardrobeSlot; })
					+ SWidgetSwitcher::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[BuildSlotGrid(0)]
					+ SWidgetSwitcher::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[BuildSlotGrid(1)]
					+ SWidgetSwitcher::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[BuildSlotGrid(2)]
					+ SWidgetSwitcher::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[BuildSlotGrid(3)]
					+ SWidgetSwitcher::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[BuildSlotGrid(4)]
				]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 4.f, 0.f, 0.f)
		[
			SNew(STextBlock).Font(RatMenu::Font(20, 2.f)).ColorAndOpacity(FSlateColor(RatMenu::Cream))
			.Text_Lambda([this]()
			{
				const TArrayView<const FRatAccessory> Cat = RatuchoDefaults::Accessories(WardrobeSlot);
				return Cat.IsValidIndex(Acc[WardrobeSlot]) ? FText::FromString(Cat[Acc[WardrobeSlot]].Name) : LOCTEXT("NoItem2", "Sem acessório");
			})
		];
}

TSharedRef<SWidget> SRatMainMenu::BuildSetup()
{
	auto Small = [this](const FText& Glyph, TFunction<void()> Fn)
	{
		return ImageButton(TEXT("T_M_PlankSmall"), FVector2D(92.f, 72.f), RatMenu::Label(Glyph, 36, RatMenu::Yellow, 3.f), Fn);
	};

	// Bots (host) ou endereço do host (entrar na LAN)
	TSharedRef<SWidget> Options = SNew(SWidgetSwitcher)
		.WidgetIndex_Lambda([this]() { return bJoinMode ? 1 : 0; })
		+ SWidgetSwitcher::Slot()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 18.f, 0.f)
			[
				RatMenu::Label(LOCTEXT("BotsLbl", "BOTS"), 30)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				Small(LOCTEXT("Minus", "-"), [this]() { NumBots = FMath::Max(0, NumBots - 1); })
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(90.f)
				[
					RatMenu::Label(TAttribute<FText>::CreateLambda([this]() { return FText::AsNumber(NumBots); }), 44, RatMenu::Yellow, 3.f)
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				Small(LOCTEXT("Plus", "+"), [this]() { NumBots = FMath::Min(MaxBots, NumBots + 1); })
			]
		]
		+ SWidgetSwitcher::Slot()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 18.f, 0.f)
			[
				RatMenu::Label(LOCTEXT("HostLbl", "HOST"), 30)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(340.f)
				[
					SAssignNew(AddressBox, SEditableTextBox)
					.Text(FText::FromString(TEXT("127.0.0.1")))
					.Font(RatMenu::Font(24, 0.f, "Bold"))
					.ToolTipText(LOCTEXT("JoinHint", "Mesma máquina: 127.0.0.1. Outra máquina na LAN: o IP dela (porta UDP 7777 liberada no firewall)."))
				]
			]
		];

	return SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(36.f, 24.f, 0.f, 0.f)
		[
			SNew(SBox).WidthOverride(400.f).HeightOverride(132.f)
			[
				SNew(SImage).Image(Brush(TEXT("T_Logo_Ratazana")))
			]
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0.f, 34.f, 0.f, 0.f)
		[
			SNew(SBox).WidthOverride(700.f).HeightOverride(112.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_Plank")))]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					RatMenu::Label(TAttribute<FText>::CreateLambda([this]()
					{
						return bJoinMode ? LOCTEXT("TitleJoin", "ENTRAR NA PARTIDA") : LOCTEXT("TitleSetup", "ESCOLHA SEU RATO");
					}), 38)
				]
			]
		]
		+ SOverlay::Slot().Padding(FMargin(60.f, 150.f, 60.f, 40.f))
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				BuildShowcase()
			]
			+ SHorizontalBox::Slot().FillWidth(1.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[
					BuildWardrobe()
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 22.f, 0.f, 0.f)
				[
					Options
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 26.f, 0.f, 0.f)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 30.f, 0.f)
					[
						ImageButton(TEXT("T_M_Plank"), FVector2D(300.f, 64.f), RatMenu::Label(LOCTEXT("BackBtn", "VOLTAR"), 24),
							[this]() { GoTo(Home); })
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						ImageButton(TEXT("T_M_CheesePlate"), FVector2D(400.f, 179.f),
							RatMenu::Label(TAttribute<FText>::CreateLambda([this]()
							{
								return bJoinMode ? LOCTEXT("ConnectBtn", "CONECTAR!") : LOCTEXT("StartBtn", "COMEÇAR!");
							}), 40, RatMenu::Cream, 4.f),
							[this]() { bLaunched = false; TipIndex = FMath::RandRange(0, RatMenu::Tips().Num() - 1); GoTo(Loading); })
					]
				]
			]
		];
}

// ---------------------------------------------------------------------------- carregando

TSharedRef<SWidget> SRatMainMenu::BuildLoading()
{
	return SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(0.f, 0.f, 0.f, 160.f)
		[
			SNew(SBox).WidthOverride(1000.f).HeightOverride(330.f)
			[
				SNew(SImage).Image(Brush(TEXT("T_Logo_Ratazana")))
			]
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0.f, 0.f, 0.f, 90.f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 18.f, 0.f)
				[
					SNew(SBox).WidthOverride(72.f).HeightOverride(72.f)
					.RenderTransformPivot(FVector2D(0.5f, 0.5f))
					.RenderTransform_Lambda([this]()
					{
						return TOptional<FSlateRenderTransform>(FSlateRenderTransform(FQuat2f(static_cast<float>(Time) * 4.f)));
					})
					[
						SNew(SImage).Image(Brush(TEXT("T_UI_Cheese")))
					]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					RatMenu::Label(TAttribute<FText>::CreateLambda([this]()
					{
						return bJoinMode ? LOCTEXT("Connecting", "CONECTANDO À COZINHA...") : LOCTEXT("LoadingKitchen", "PREPARANDO A COZINHA...");
					}), 34)
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 26.f, 0.f, 0.f)
			[
				SNew(SBox).WidthOverride(1000.f).HeightOverride(224.f)
				[
					SNew(SOverlay)
					+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_PlateInset")))]
					+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(FMargin(120.f, 0.f))
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
						[
							RatMenu::Label(LOCTEXT("TipHeader", "DICA"), 22, RatMenu::Yellow)
						]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 4.f, 0.f, 0.f)
						[
							SNew(SBox).WidthOverride(620.f)   // miolo escuro da placa: sem largura fixa o texto não quebra e sai pela borda
							[
								SNew(STextBlock).Font(RatMenu::Font(21, 2.f, "Bold")).ColorAndOpacity(FSlateColor(RatMenu::Cream))
								.Justification(ETextJustify::Center).AutoWrapText(true)
								.Text_Lambda([this]() { return RatMenu::Tips()[TipIndex]; })
							]
						]
					]
				]
			]
		];
}

// ============================================================================
// SRatInGameMenu — pausa e fim de rodada com as tábuas do kit
// ============================================================================

const FSlateBrush* SRatInGameMenu::Brush(const FString& Name)
{
	if (const TSharedPtr<FSlateBrush>* Found = Brushes.Find(Name))
	{
		return Found->Get();
	}
	TSharedPtr<FSlateBrush> B = MakeShared<FSlateBrush>();
	if (UTexture2D* T = LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Ratucho/UI/Textures/%s.%s"), *Name, *Name)))
	{
		Textures.Add(TStrongObjectPtr<UTexture2D>(T));
		B->SetResourceObject(T);
		B->ImageSize = FVector2D(T->GetSizeX(), T->GetSizeY());
	}
	else
	{
		B->DrawAs = ESlateBrushDrawType::NoDrawType;
	}
	Brushes.Add(Name, B);
	return B.Get();
}

TSharedRef<SWidget> SRatInGameMenu::Plank(const FString& Tex, const FVector2D& Size, const FText& Label, int32 FontSize, TFunction<void()> OnClick)
{
	TSharedRef<TWeakPtr<SButton>> Weak = MakeShared<TWeakPtr<SButton>>();
	TSharedPtr<SButton> Btn;
	TSharedRef<SWidget> Root = SNew(SBox).WidthOverride(Size.X).HeightOverride(Size.Y)
	[
		SAssignNew(Btn, SButton)
		.ButtonStyle(&RatMenu::NoStyle())
		.ContentPadding(FMargin(0.f))
		.OnClicked_Lambda([OnClick]()
		{
			RatSfx::PlayCue(nullptr, ERatSfx::UiClick);
			if (OnClick) { OnClick(); }
			return FReply::Handled();
		})
		[
			SNew(SOverlay)
			+ SOverlay::Slot()
			[
				SNew(SImage).Image(Brush(Tex))
				.ColorAndOpacity_Lambda([Weak]()
				{
					const TSharedPtr<SButton> B = Weak->Pin();
					return FSlateColor(B.IsValid() && B->IsHovered() ? FLinearColor(1.12f, 1.08f, 1.f) : FLinearColor(0.93f, 0.9f, 0.88f));
				})
			]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				RatMenu::Label(Label, FontSize, RatMenu::Cream, FontSize > 36 ? 4.f : 2.f)
			]
		]
	];
	*Weak = Btn;
	Btn->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	Btn->SetRenderTransform(TAttribute<TOptional<FSlateRenderTransform>>::CreateLambda([Weak]()
	{
		float S = 1.f;
		if (const TSharedPtr<SButton> B = Weak->Pin())
		{
			S = B->IsPressed() ? 0.95f : (B->IsHovered() ? 1.06f : 1.f);
		}
		return TOptional<FSlateRenderTransform>(FSlateRenderTransform(S));
	}));
	return Root;
}

void SRatInGameMenu::Construct(const FArguments& InArgs)
{
	Owner = InArgs._Owner;
	const bool bEnd = InArgs._bEndScreen;
	TWeakObjectPtr<ARatPlayerController> W = Owner;
	const FVector2D PlankSize(460.f, 74.f);

	TSharedRef<SVerticalBox> Buttons = SNew(SVerticalBox);
	if (bEnd)
	{
		// fim de rodada: botões embaixo, a comemoração e o ranking ficam livres no meio da tela
		TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
		if (W.IsValid() && W->CanRestart())
		{
			Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 24.f, 0.f)
			[
				Plank(TEXT("T_M_CheesePlate"), FVector2D(380.f, 170.f), LOCTEXT("PlayAgainK", "JOGAR DE NOVO"), 29, [W]() { if (W.IsValid()) { W->RequestRestart(); } })
			];
		}
		else
		{
			Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 24.f, 0.f)
			[
				SNew(SBox).WidthOverride(520.f).HeightOverride(116.f)
				[
					SNew(SOverlay)
					+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_PlateInset")))]
					+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
					[
						RatMenu::Label(LOCTEXT("WaitHostK", "Esperando o host..."), 24)
					]
				]
			];
		}
		Row->AddSlot().AutoWidth().VAlign(VAlign_Center)
		[
			Plank(TEXT("T_M_Plank"), FVector2D(380.f, 62.f), LOCTEXT("BackMenuK", "VOLTAR AO MENU"), 24, [W]() { if (W.IsValid()) { W->ReturnToMainMenu(); } })
		];
		Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center)[Row];
		ChildSlot.HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0.f, 0.f, 0.f, 36.f))[Buttons];
		return;
	}

	// pausa: quadro de madeira com as tábuas (a partida continua rodando no multiplayer)
	Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 4.f)
	[
		RatMenu::Label(LOCTEXT("PauseK", "PAUSA"), 46, RatMenu::Yellow, 3.f)
	];
	Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 14.f)
	[
		SNew(STextBlock).Text(LOCTEXT("NoPauseK", "A partida continua rodando para os outros ratos."))
		.Font(RatMenu::Font(16, 1.f, "Bold")).ColorAndOpacity(FSlateColor(RatMenu::Cream))
	];
	Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 5.f)
	[
		Plank(TEXT("T_M_Plank"), PlankSize, LOCTEXT("ResumeK", "CONTINUAR"), 26, [W]() { if (W.IsValid()) { W->ClosePauseMenu(); } })
	];
	Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 5.f)
	[
		Plank(TEXT("T_M_Plank"), PlankSize, LOCTEXT("BackMenuP", "VOLTAR AO MENU"), 26, [W]() { if (W.IsValid()) { W->ReturnToMainMenu(); } })
	];
	Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 5.f)
	[
		Plank(TEXT("T_M_Plank"), PlankSize, LOCTEXT("QuitK", "SAIR DO JOGO"), 26, [W]() { if (W.IsValid()) { W->QuitGame(); } })
	];
	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()
		[
			SNew(SImage).Image(FCoreStyle::Get().GetBrush("GenericWhiteBox")).ColorAndOpacity(FSlateColor(FLinearColor(0.05f, 0.03f, 0.02f, 0.55f)))
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(700.f).HeightOverride(560.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SImage).Image(Brush(TEXT("T_M_Board")))]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Buttons]
			]
		]
	];
}
#undef LOCTEXT_NAMESPACE
