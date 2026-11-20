#include "Game/RatuchoMenuGameMode.h"
#include "Game/RatSettings.h"

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Game/RatuchoGameMode.h"
#include "Game/RatuchoTypes.h"
#include "GameFramework/GameUserSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "RatuchoLog.h"
#include "TimerManager.h"
#include "UnrealClient.h"
#include "UI/RatMenus.h"
#include "UI/RatMenuStage.h"
#include "Widgets/SWeakWidget.h"

#define LOCTEXT_NAMESPACE "RatuchoMenu"

ARatuchoMenuGameMode::ARatuchoMenuGameMode()
{
	DefaultPawnClass = nullptr;
	PlayerControllerClass = ARatMenuPlayerController::StaticClass();
	HUDClass = nullptr;
}

void ARatMenuPlayerController::BeginPlay()
{
	Super::BeginPlay();
	RatSettings::ApplyAudio(GetWorld());
	if (!IsLocalController() || !GEngine || !GEngine->GameViewport)
	{
		return;
	}
	// Primeira execução: qualidade "Personalizado/auto" vira Médio (perfil seguro p/ GTX 1050 Ti).
	if (UGameUserSettings* GUS = GEngine->GetGameUserSettings())
	{
		if (GUS->GetOverallScalabilityLevel() < 0)
		{
			GUS->SetOverallScalabilityLevel(1);
			GUS->ApplySettings(false);
		}
	}
	// estúdios 3D bem longe do cenário do menu (cada um com sua luz)
	for (int32 i = 0; i < 3; ++i)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		ARatMenuStage* S = GetWorld()->SpawnActor<ARatMenuStage>(ARatMenuStage::StaticClass(), FTransform(FVector(200000.f + i * 3000.f, 0.f, 20000.f)), P);
		Stages.Add(S);
	}
	{
		// ratos do início: Pedrinho e Nina com roupas sorteadas a cada abertura
		auto RandAcc = [](int32 (&A)[5]) { for (int32 s = 0; s < 5; ++s) { const int32 N = RatuchoDefaults::Accessories(s).Num(); A[s] = FMath::RandRange(0, 99) < (s < 3 ? 55 : 45) ? FMath::RandRange(0, N - 1) : -1; } };
		int32 A0[5], A1[5];
		RandAcc(A0); RandAcc(A1);
		if (Stages[0]) { Stages[0]->SetLook(0, A0, 0); Stages[0]->SetFacing(10.f); }
		if (Stages[1]) { Stages[1]->SetLook(1, A1, 3); Stages[1]->SetFacing(-70.f); }
	}
	const ARatuchoGameMode* Defaults = GetDefault<ARatuchoGameMode>();
	// Testes: -RatMenuPage=N abre direto numa página; -RatMenuChar=N e -RatMenuAcc=H,E,P pré-selecionam rato e roupas.
	int32 StartPage = 0, StartChar = 0;
	FParse::Value(FCommandLine::Get(), TEXT("RatMenuPage="), StartPage);
	FParse::Value(FCommandLine::Get(), TEXT("RatMenuChar="), StartChar);
	FIntVector StartAcc(-1, -1, -1);
	FString AccStr;
	if (FParse::Value(FCommandLine::Get(), TEXT("RatMenuAcc="), AccStr, false))
	{
		TArray<FString> Parts;
		AccStr.ParseIntoArray(Parts, TEXT(","));
		for (int32 i = 0; i < FMath::Min(3, Parts.Num()); ++i)
		{
			StartAcc[i] = FCString::Atoi(*Parts[i]);
		}
	}
	Menu = SNew(SRatMainMenu).Owner(this).MaxBots(Defaults->MaxBots).DefaultBots(Defaults->DefaultBots)
		.StartPage(StartPage).StartChar(StartChar).StartAcc(StartAcc);
	Container = SNew(SWeakWidget).PossiblyNullContent(Menu);
	GEngine->GameViewport->AddViewportWidgetContent(Container.ToSharedRef(), 10);

	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(Menu);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	SetInputMode(Mode);
	bShowMouseCursor = true;

	int32 ShotInterval = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("RatShots="), ShotInterval) && ShotInterval > 0)
	{
		FTimerHandle Handle;
		GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateLambda([]()
		{
			FScreenshotRequest::RequestScreenshot(TEXT("RatShot_Menu"), true, false);
		}), static_cast<float>(ShotInterval), false);
	}
}

void ARatMenuPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (Container.IsValid() && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Container.ToSharedRef());
	}
	Container.Reset();
	Menu.Reset();
	Super::EndPlay(EndPlayReason);
}

void ARatMenuPlayerController::StartMatch(int32 NumBots, int32 Weapon, int32 CharacterIndex, int32 Head, int32 Eyes, int32 Neck, int32 Top, int32 Bottom)
{
	const FString Options = FString::Printf(TEXT("listen?Bots=%d?Weapon=%d?Char=%d?Head=%d?Eyes=%d?Neck=%d?Top=%d?Bottom=%d"), NumBots, Weapon, CharacterIndex, Head, Eyes, Neck, Top, Bottom);
	UE_LOG(LogRatucho, Display, TEXT("Iniciando partida: %s %s"), RatuchoDefaults::KitchenMap, *Options);
	UGameplayStatics::OpenLevel(this, FName(RatuchoDefaults::KitchenMap), true, Options);
}

void ARatMenuPlayerController::JoinMatch(const FString& Address, int32 Weapon, int32 CharacterIndex, int32 Head, int32 Eyes, int32 Neck, int32 Top, int32 Bottom)
{
	FString Addr = Address.TrimStartAndEnd();
	if (Addr.IsEmpty())
	{
		Addr = TEXT("127.0.0.1");
	}
	LastJoinAddress = Addr;
	const FString URL = FString::Printf(TEXT("%s?Weapon=%d?Char=%d?Head=%d?Eyes=%d?Neck=%d?Top=%d?Bottom=%d"), *Addr, Weapon, CharacterIndex, Head, Eyes, Neck, Top, Bottom);
	UE_LOG(LogRatucho, Display, TEXT("Conectando em %s"), *URL);
	ClientTravel(URL, TRAVEL_Absolute);
}

FString ARatMenuPlayerController::LastJoinAddress;

void ARatMenuPlayerController::ToggleFullscreen()
{
	if (UGameUserSettings* GUS = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		const bool bFull = GUS->GetFullscreenMode() != EWindowMode::Windowed;
		GUS->SetFullscreenMode(bFull ? EWindowMode::Windowed : EWindowMode::WindowedFullscreen);
		if (!bFull)
		{
			GUS->SetScreenResolution(GUS->GetDesktopResolution());
		}
		GUS->ApplySettings(false);
		GUS->SaveSettings();
	}
}

bool ARatMenuPlayerController::IsFullscreen() const
{
	const UGameUserSettings* GUS = GEngine ? GEngine->GetGameUserSettings() : nullptr;
	return GUS && GUS->GetFullscreenMode() != EWindowMode::Windowed;
}

FText ARatMenuPlayerController::GetGraphicsQualityLabel() const
{
	const UGameUserSettings* GUS = GEngine ? GEngine->GetGameUserSettings() : nullptr;
	const int32 Level = GUS ? GUS->GetOverallScalabilityLevel() : 1;
	switch (Level)
	{
	case 0:  return LOCTEXT("Low", "Baixo");
	case 1:  return LOCTEXT("Medium", "Médio");
	case -1: return LOCTEXT("Custom", "Personalizado");
	default: return LOCTEXT("High", "Alto");
	}
}

FText ARatMenuPlayerController::CycleGraphicsQuality()
{
	if (UGameUserSettings* GUS = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		int32 Level = GUS->GetOverallScalabilityLevel();
		Level = (Level < 0 || Level >= 2) ? 0 : Level + 1; // Baixo(0) → Médio(1) → Alto(2) → Baixo
		GUS->SetOverallScalabilityLevel(Level);
		GUS->ApplySettings(false);
		UE_LOG(LogRatucho, Display, TEXT("Qualidade gráfica: %d"), Level);
	}
	return GetGraphicsQualityLabel();
}

void ARatMenuPlayerController::QuitGame()
{
	ConsoleCommand(TEXT("quit"));
}

#undef LOCTEXT_NAMESPACE
