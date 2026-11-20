#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateBrush.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"

class ARatPlayerController;
class ARatMenuPlayerController;
class SEditableTextBox;
class SButton;
class UTexture2D;

/** Menu dentro da partida: pausa (Esc) ou botões da tela de resultado. */
class RATUCHO_API SRatInGameMenu : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SRatInGameMenu) : _bEndScreen(false) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ARatPlayerController>, Owner)
		SLATE_ARGUMENT(bool, bEndScreen)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual bool SupportsKeyboardFocus() const override { return true; }

private:
	const FSlateBrush* Brush(const FString& Name);
	TSharedRef<SWidget> Plank(const FString& Tex, const FVector2D& Size, const FText& Label, int32 FontSize, TFunction<void()> OnClick);
	TWeakObjectPtr<ARatPlayerController> Owner;
	TMap<FString, TSharedPtr<FSlateBrush>> Brushes;
	TArray<TStrongObjectPtr<UTexture2D>> Textures;
};

/**
 * Menu principal da RATAZANA, montado com as peças do kit de menu (T_M_*):
 * abertura com o logo → início (tábuas de madeira) → escolha do rato e do guarda-roupa → carregando.
 */
class RATUCHO_API SRatMainMenu : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SRatMainMenu) : _StartPage(0), _StartChar(0), _StartAcc(-1, -1, -1) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ARatMenuPlayerController>, Owner)
		SLATE_ARGUMENT(int32, MaxBots)
		SLATE_ARGUMENT(int32, DefaultBots)
		SLATE_ARGUMENT(int32, StartPage)
		SLATE_ARGUMENT(int32, StartChar)
		/** Acessórios iniciais (cabeça, olhos, pescoço); -1 = nenhum. */
		SLATE_ARGUMENT(FIntVector, StartAcc)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;
	virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;
	virtual FReply OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent) override;

	enum EPage : int32 { Intro = 0, Home = 1, Setup = 2, Loading = 3, Settings = 4 };

private:
	TSharedRef<SWidget> BuildIntro();
	TSharedRef<SWidget> BuildHome();
	TSharedRef<SWidget> BuildSetup();
	TSharedRef<SWidget> BuildLoading();
	TSharedRef<SWidget> BuildSettings();
	/** Linha de configuração: nome à esquerda, controle à direita. */
	TSharedRef<SWidget> SettingRow(const FText& Name, const TSharedRef<SWidget>& Control);
	/** Botãozinho de tábua (menos, mais, setas) das configurações. */
	TSharedRef<SWidget> SmallPlank(const TAttribute<FText>& Label, TFunction<void()> OnClick, float Width = 64.f);
	TSharedRef<SWidget> BuildShowcase();
	TSharedRef<SWidget> BuildWardrobe();
	TSharedRef<SWidget> BuildSlotGrid(int32 Slot);

	/** Botão feito de uma textura do kit: cresce no hover, encolhe no clique. */
	TSharedRef<SWidget> ImageButton(const FString& Tex, const FVector2D& Size, const TSharedRef<SWidget>& Content, TFunction<void()> OnClick, TAttribute<bool> Selected = false);

	/** Pincel de uma textura de /Game/Ratucho/UI/Textures (carregada uma vez e mantida viva). */
	const FSlateBrush* Brush(const FString& Name);
	FString RatAsset() const;
	/** Pincel com a imagem ao vivo de um estúdio 3D do menu (0/1 início, 2 seleção). */
	const FSlateBrush* StageBrush(int32 Index);
	TSharedPtr<FSlateBrush> StageBrushes[3];
	void GoTo(int32 NewPage);
	void Launch();

	TWeakObjectPtr<ARatMenuPlayerController> Owner;
	TSharedPtr<SEditableTextBox> AddressBox;
	TMap<FString, TSharedPtr<FSlateBrush>> Brushes;
	TArray<TStrongObjectPtr<UTexture2D>> Textures;
	TSharedPtr<FSlateBrush> TileBrush;
	TSharedPtr<FSlateBrush> TileSelBrush;
	FSlateBrush NoBrush;

	int32 Page = Intro;
	double Time = 0.0;
	double PageTime = 0.0;
	bool bJoinMode = false;
	bool bLaunched = false;
	int32 TipIndex = 0;
	int32 MaxBots = 7;
	int32 NumBots = 5;
	int32 Weapon = 0;
	int32 CharacterIdx = 0;
	int32 WardrobeSlot = 0;
	int32 Acc[5] = { -1, -1, -1, -1, -1 };   // cabeça, olhos, pescoço, roupa de cima, roupa de baixo
	int32 WaitingBind = -1;   // configurações: esperando a nova tecla desta ação
	FText StatusMsg;          // aviso no início (ex.: não achou a partida do amigo)
	void CaptureBind(const FKey& Key);
};
