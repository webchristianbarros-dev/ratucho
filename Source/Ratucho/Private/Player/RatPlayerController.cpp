#include "Player/RatPlayerController.h"

#include "AI/RatCat.h"
#include "Gameplay/RatVehicle.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Characters/RatCharacter.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Characters/RatMovementComponent.h"
#include "Combat/RatWeaponComponent.h"
#include "Combat/RatProjectile.h"
#include "Engine/Engine.h"
#include "Game/RatSettings.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Engine/GameViewportClient.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Game/RatuchoGameMode.h"
#include "Game/RatuchoGameState.h"
#include "Gameplay/Cheese.h"
#include "GameFramework/SpringArmComponent.h"
#include "EngineUtils.h"
#include "World/RatTunnel.h"
#include "Components/CapsuleComponent.h"
#include "Characters/RatPuppetComponent.h"
#include "World/RatSpawnPoints.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Kismet/GameplayStatics.h"
#include "AudioDevice.h"
#include "Misc/App.h"
#include "RenderTimer.h"
#include "DynamicRHI.h"
#include "Misc/CommandLine.h"
#include "RatuchoLog.h"
#include "TimerManager.h"
#include "UnrealClient.h"
#include "UI/RatMenus.h"
#include "UI/RatSfx.h"
#include "Widgets/SWeakWidget.h"

ARatPlayerController::ARatPlayerController()
{
}

void ARatPlayerController::BeginPlay()
{
	Super::BeginPlay();
	if (IsLocalController())
	{
		RatSettings::ApplyAudio(GetWorld());
		// carrega já o que seria lido do disco no meio da partida (1º tiro, 1ª explosão, 1º efeito): evita travadas
		RatSfx::Preload();
		static TStrongObjectPtr<UObject> FxGlow;
		if (!FxGlow.IsValid())
		{
			FxGlow.Reset(LoadObject<UObject>(nullptr, TEXT("/Game/Ratucho/Materials/Master/M_RatFXGlow.M_RatFXGlow"), nullptr, LOAD_NoWarn | LOAD_Quiet));
		}
		EnsureInputCreated();
		AddMappingContext();
		SetInputMode(FInputModeGameOnly());
		bShowMouseCursor = false;
		HideEngineScreenMessages();

		// Teste visual: -RatShots=N tira 4 screenshots a cada N segundos (Saved/Screenshots).
		int32 ShotInterval = 0;
		if (FParse::Value(FCommandLine::Get(), TEXT("RatShots="), ShotInterval) && ShotInterval > 0)
		{
			FTimerHandle Handle;
			GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this]()
			{
				static int32 Count = 0;
				if (Count++ < 4)
				{
					FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("RatShot_%d"), Count), false, false);
				}
			}), static_cast<float>(ShotInterval), true);
		}
	}
}

void ARatPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	HideMenu();
	Super::EndPlay(EndPlayReason);
}

const FRatInputActions& ARatPlayerController::GetInputActions()
{
	EnsureInputCreated();
	return Actions;
}

void ARatPlayerController::EnsureInputCreated()
{
	if (GameplayContext)
	{
		return;
	}
	auto MakeAction = [this](const TCHAR* Name, EInputActionValueType Type)
	{
		UInputAction* IA = NewObject<UInputAction>(this, Name);
		IA->ValueType = Type;
		return IA;
	};
	Actions.Move        = MakeAction(TEXT("IA_Move"), EInputActionValueType::Axis2D);
	Actions.Look        = MakeAction(TEXT("IA_Look"), EInputActionValueType::Axis2D);
	Actions.Jump        = MakeAction(TEXT("IA_Jump"), EInputActionValueType::Boolean);
	Actions.Sprint      = MakeAction(TEXT("IA_Sprint"), EInputActionValueType::Boolean);
	Actions.Fire        = MakeAction(TEXT("IA_Fire"), EInputActionValueType::Boolean);
	Actions.Aim         = MakeAction(TEXT("IA_Aim"), EInputActionValueType::Boolean);
	Actions.Interact    = MakeAction(TEXT("IA_Interact"), EInputActionValueType::Boolean);
	Actions.ThrowCheese = MakeAction(TEXT("IA_ThrowCheese"), EInputActionValueType::Boolean);
	Actions.Reload      = MakeAction(TEXT("IA_Reload"), EInputActionValueType::Boolean);
	Actions.Scoreboard  = MakeAction(TEXT("IA_Scoreboard"), EInputActionValueType::Boolean);
	Actions.Pause       = MakeAction(TEXT("IA_Pause"), EInputActionValueType::Boolean);
	Actions.Weapon1     = MakeAction(TEXT("IA_Weapon1"), EInputActionValueType::Boolean);
	Actions.Weapon2     = MakeAction(TEXT("IA_Weapon2"), EInputActionValueType::Boolean);
	Actions.Weapon3     = MakeAction(TEXT("IA_Weapon3"), EInputActionValueType::Boolean);
	Actions.Weapon4     = MakeAction(TEXT("IA_Weapon4"), EInputActionValueType::Boolean);
	Actions.WeaponNext  = MakeAction(TEXT("IA_WeaponNext"), EInputActionValueType::Boolean);

	GameplayContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Gameplay"));

	auto MapMove = [this](FKey Key, bool bSwizzle, bool bNegate)
	{
		FEnhancedActionKeyMapping& M = GameplayContext->MapKey(Actions.Move, Key);
		if (bSwizzle)
		{
			UInputModifierSwizzleAxis* Swizzle = NewObject<UInputModifierSwizzleAxis>(GameplayContext);
			Swizzle->Order = EInputAxisSwizzle::YXZ;
			M.Modifiers.Add(Swizzle);
		}
		if (bNegate)
		{
			M.Modifiers.Add(NewObject<UInputModifierNegate>(GameplayContext));
		}
	};
	const RatSettings::FData& Cfg = RatSettings::Get();   // teclas escolhidas em Configurações
	auto K = [&Cfg](ERatBind B) { return Cfg.Keys[static_cast<int32>(B)]; };
	MapMove(K(ERatBind::Forward), true, false);
	MapMove(K(ERatBind::Back), true, true);
	MapMove(K(ERatBind::Right), false, false);
	MapMove(K(ERatBind::Left), false, true);
	// setas também andam/dirigem (mesmo esquema do WASD)
	MapMove(EKeys::Up, true, false);
	MapMove(EKeys::Down, true, true);
	MapMove(EKeys::Right, false, false);
	MapMove(EKeys::Left, false, true);
	{
		FEnhancedActionKeyMapping& M = GameplayContext->MapKey(Actions.Look, EKeys::Mouse2D);
		UInputModifierNegate* NegY = NewObject<UInputModifierNegate>(GameplayContext);
		NegY->bX = false;
		NegY->bY = true;
		NegY->bZ = false;
		if (!Cfg.bInvertY) { M.Modifiers.Add(NegY); }   // padrão: mouse para cima olha para cima
	}
	GameplayContext->MapKey(Actions.Jump, K(ERatBind::Jump));
	GameplayContext->MapKey(Actions.Sprint, K(ERatBind::Sprint));
	GameplayContext->MapKey(Actions.Sprint, EKeys::RightShift);
	GameplayContext->MapKey(Actions.Fire, K(ERatBind::Fire));
	GameplayContext->MapKey(Actions.Aim, K(ERatBind::Aim));
	GameplayContext->MapKey(Actions.Interact, K(ERatBind::Interact));
	GameplayContext->MapKey(Actions.ThrowCheese, K(ERatBind::ThrowCheese));
	GameplayContext->MapKey(Actions.Reload, K(ERatBind::Reload));
	GameplayContext->MapKey(Actions.Scoreboard, K(ERatBind::Scoreboard));
	GameplayContext->MapKey(Actions.Pause, EKeys::Escape);
	GameplayContext->MapKey(Actions.Weapon1, EKeys::One);
	GameplayContext->MapKey(Actions.Weapon2, EKeys::Two);
	GameplayContext->MapKey(Actions.Weapon3, EKeys::Three);
	GameplayContext->MapKey(Actions.Weapon4, EKeys::Four);
	GameplayContext->MapKey(Actions.WeaponNext, EKeys::MouseScrollUp);
	GameplayContext->MapKey(Actions.WeaponNext, EKeys::MouseScrollDown);
}

void ARatPlayerController::HideEngineScreenMessages()
{
	// Mensagens de depuração do motor ("REFLECTION CAPTURES NEED TO BE REBUILT"...) cobriam o HUD.
	if (IsLocalController())
	{
		ConsoleCommand(TEXT("DisableAllScreenMessages"), false);
	}
}

void ARatPlayerController::AddMappingContext()
{
	if (UEnhancedInputLocalPlayerSubsystem* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
	{
		Sub->RemoveMappingContext(GameplayContext);
		Sub->AddMappingContext(GameplayContext, 0);
	}
}

void ARatPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	EnsureInputCreated();
	if (UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(InputComponent))
	{
		// Tab: SEGURAR para ver o ranking (fecha ao soltar).
		EIC->BindAction(Actions.Scoreboard, ETriggerEvent::Started, this, &ARatPlayerController::Input_ScoreboardStarted);
		EIC->BindAction(Actions.Scoreboard, ETriggerEvent::Completed, this, &ARatPlayerController::Input_ScoreboardCompleted);
		EIC->BindAction(Actions.Pause, ETriggerEvent::Started, this, &ARatPlayerController::Input_Pause);
	}
}

void ARatPlayerController::Input_ScoreboardStarted(const FInputActionValue&) { bScoreboardHeld = true; }
void ARatPlayerController::Input_ScoreboardCompleted(const FInputActionValue&) { bScoreboardHeld = false; }

void ARatPlayerController::Input_Pause(const FInputActionValue&)
{
	if (MenuWidget.IsValid())
	{
		if (!bMenuIsEndScreen)
		{
			HideMenu();
		}
		return;
	}
	ShowMenu(false);
}

void ARatPlayerController::ClientHitConfirmed_Implementation(bool bKilled, float Damage, bool bHeadshot, FVector_NetQuantize Location)
{
	const double Now = GetWorld()->GetTimeSeconds();
	LastHitConfirmTime = Now;
	bLastHitWasKill = bKilled;
	bLastHitHead = bHeadshot;
	// tiro na cabeça: "tink" mais agudo e alto
	RatSfx::PlayCue(this, bKilled ? ERatSfx::KillConfirm : (bHeadshot ? ERatSfx::Headshot : ERatSfx::HitConfirm));
	DamageNumbers.RemoveAll([Now](const FDamageNumber& D) { return Now - D.Time > 1.0; });
	DamageNumbers.Add({ FVector(Location) + FVector(FMath::FRandRange(-8.f, 8.f), FMath::FRandRange(-8.f, 8.f), 0.f), Damage, bHeadshot, bKilled, Now });
}

bool ARatPlayerController::CanRestart() const
{
	// Host do Listen Server = controller local que também é autoridade.
	return IsLocalController() && HasAuthority();
}

void ARatPlayerController::RequestRestart()
{
	ServerRequestRestart();
}

void ARatPlayerController::ServerRequestRestart_Implementation()
{
	if (!IsLocalController())
	{
		return; // cliente remoto não pode reiniciar a partida de todos
	}
	if (ARatuchoGameMode* GM = GetWorld()->GetAuthGameMode<ARatuchoGameMode>())
	{
		GM->RestartRound();
	}
}

void ARatPlayerController::ReturnToMainMenu()
{
	HideMenu();
	if (HasAuthority())
	{
		// Host: encerra a sessão para todos e volta ao menu.
		UGameplayStatics::OpenLevel(this, FName(RatuchoDefaults::MenuMap));
	}
	else
	{
		ConsoleCommand(TEXT("disconnect"));
	}
}

void ARatPlayerController::QuitGame()
{
	ConsoleCommand(TEXT("quit"));
}

void ARatPlayerController::ClosePauseMenu()
{
	if (!bMenuIsEndScreen)
	{
		HideMenu();
	}
}

void ARatPlayerController::ShowMenu(bool bEndScreen)
{
	if (!IsLocalController() || !GEngine || !GEngine->GameViewport)
	{
		return;
	}
	HideMenu();
	bMenuIsEndScreen = bEndScreen;
	MenuWidget = SNew(SRatInGameMenu).Owner(this).bEndScreen(bEndScreen);
	MenuContainer = SNew(SWeakWidget).PossiblyNullContent(MenuWidget);
	GEngine->GameViewport->AddViewportWidgetContent(MenuContainer.ToSharedRef(), 20);

	FInputModeGameAndUI Mode;
	Mode.SetWidgetToFocus(MenuWidget);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	Mode.SetHideCursorDuringCapture(false);
	SetInputMode(Mode);
	bShowMouseCursor = true;
	SetIgnoreLookInput(true);
	if (ARatCharacter* Rat = Cast<ARatCharacter>(GetPawn()))
	{
		if (Rat->GetWeapon())
		{
			Rat->GetWeapon()->SetTriggerHeld(false);
		}
	}
}

void ARatPlayerController::HideMenu()
{
	if (MenuContainer.IsValid() && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(MenuContainer.ToSharedRef());
	}
	const bool bHadMenu = MenuWidget.IsValid();
	MenuContainer.Reset();
	MenuWidget.Reset();
	if (bHadMenu && IsLocalController())
	{
		SetInputMode(FInputModeGameOnly());
		bShowMouseCursor = false;
		ResetIgnoreLookInput();
	}
}

void ARatPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	if (!IsLocalController())
	{
		return;
	}

	// Diagnóstico das "travadinhas" (-RatHitchLog): quadros lentos, saltos de posição do rato e resumo de FPS
	static const bool bHitchLog = FParse::Param(FCommandLine::Get(), TEXT("RatHitchLog"));
	if (bHitchLog)
	{
		static double SumDt = 0.0; static int32 Frames = 0, Hitches = 0, Jumps = 0, Pops = 0, Snaps = 0; static float WorstDt = 0.f;
		static FVector LastLoc = FVector::ZeroVector; static uint8 LastMode = 0; static float LastMeshYaw = 0.f;
		static TArray<float> Dts;
		SumDt += DeltaTime; ++Frames; WorstDt = FMath::Max(WorstDt, DeltaTime); Dts.Add(DeltaTime * 1000.f);
		const ARatCharacter* R = Cast<ARatCharacter>(GetPawn());
		const UCharacterMovementComponent* CM = R ? R->GetCharacterMovement() : nullptr;
		const uint8 Mode = CM ? static_cast<uint8>(CM->MovementMode) * 10 + CM->CustomMovementMode : 0;
		if (DeltaTime > 0.04f)
		{
			++Hitches;
			UE_LOG(LogRatucho, Display, TEXT("[Hitch] quadro %.0f ms modo=%d vel=%.0f | jogo=%.0f desenho=%.0f rhi=%.0f gpu=%.0f ms"), DeltaTime * 1000.f, Mode, CM ? CM->Velocity.Size() : 0.f,
				FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime), FPlatformTime::ToMilliseconds(GRHIThreadTime), FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
		}
		if (R)
		{
			const FVector L = R->GetActorLocation();
			const float Expected = (CM ? CM->Velocity.Size() : 0.f) * DeltaTime;
			const float Moved = FVector::Dist(L, LastLoc);
			if (!LastLoc.IsZero() && !R->IsDead() && Moved > Expected * 1.8f + 25.f && Moved < 600.f)
			{
				++Jumps;
				UE_LOG(LogRatucho, Display, TEXT("[Hitch] tranco: andou %.0f cm (esperado %.0f) modo %d->%d em %s"), Moved, Expected, LastMode, Mode, *L.ToCompactString());
			}
			// andando no chão: degrau "de estalo" (Z pula sem cair) e giro brusco do corpo
			static float LastVisZ = 0.f;
			const float VisZ = R->VisualRoot ? R->VisualRoot->GetComponentLocation().Z : L.Z;   // altura do corpo desenhado
			if (!LastLoc.IsZero() && Mode == 10 && LastMode == 10 && FMath::Abs(VisZ - LastVisZ) > 6.f)
			{
				++Pops;
				UE_LOG(LogRatucho, Display, TEXT("[Hitch] degrau: Z %+.0f cm num quadro em %s"), VisZ - LastVisZ, *L.ToCompactString());
			}
			LastVisZ = VisZ;
			if (const USceneComponent* MeshC = R->VisualRoot.Get())   // o corpo desenhado (a malha da cápsula é oculta)
			{
				const float MY = MeshC->GetComponentRotation().Yaw;
				const float DY = FMath::Abs(FMath::FindDeltaAngleDegrees(LastMeshYaw, MY));
				if (DY > 30.f && DeltaTime < 0.04f && !R->IsDead())
				{
					++Snaps;
					UE_LOG(LogRatucho, Display, TEXT("[Hitch] giro: %.0f° num quadro modo=%d"), DY, Mode);
				}
				LastMeshYaw = MY;
			}
			LastLoc = L; LastMode = Mode;
		}
		if (SumDt >= 5.0)
		{
			Dts.Sort();
			const float P50 = Dts[Dts.Num() / 2], P95 = Dts[FMath::Min(Dts.Num() - 1, Dts.Num() * 95 / 100)];
			UE_LOG(LogRatucho, Display, TEXT("[Hitch] 5 s: %.0f fps médio, quadro p50 %.0f ms p95 %.0f ms pior %.0f ms, %d lentos, %d trancos, %d degraus, %d giros"),
				Frames / SumDt, P50, P95, WorstDt * 1000.f, Hitches, Jumps, Pops, Snaps);
			SumDt = 0.0; Frames = 0; Hitches = 0; Jumps = 0; Pops = 0; Snaps = 0; WorstDt = 0.f; Dts.Reset();
		}
	}

	// Tela de resultado aparece/desaparece conforme a fase replicada.
	if (const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>())
	{
		const bool bEnded = GS->Phase == ERatMatchPhase::Ended;
		if (bEnded && (!MenuWidget.IsValid() || !bMenuIsEndScreen))
		{
			ShowMenu(true);
		}
		else if (!bEnded && MenuWidget.IsValid() && bMenuIsEndScreen)
		{
			HideMenu();
		}

		// Vencedor: a câmera de todos voa até ele e gira devagar em volta da comemoração.
		ARatCharacter* WinnerRat = nullptr;
		if (bEnded && GS->Winner)
		{
			for (ARatCharacter* R : TActorRange<ARatCharacter>(GetWorld()))
			{
				if (R->GetPlayerState() == GS->Winner && !R->IsDead()) { WinnerRat = R; break; }
			}
		}
		if (WinnerRat)
		{
			if (!WinnerCam)
			{
				FActorSpawnParameters P;
				P.ObjectFlags |= RF_Transient;
				WinnerCam = GetWorld()->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), WinnerRat->GetActorTransform(), P);
				WinnerCamAngle = WinnerRat->GetActorRotation().Yaw;
				if (WinnerCam && WinnerCam->GetCameraComponent())
				{
					WinnerCam->GetCameraComponent()->SetFieldOfView(60.f);
					WinnerCam->GetCameraComponent()->bConstrainAspectRatio = false;
				}
			}
			if (WinnerCam)
			{
				WinnerCamAngle += DeltaTime * 18.f;
				const FVector Focus = WinnerRat->GetActorLocation() + FVector(0.f, 0.f, 30.f);
				FVector Eye = Focus + FRotator(0.f, WinnerCamAngle, 0.f).Vector() * 280.f + FVector(0.f, 0.f, 80.f);
				// não atravessa móveis: encurta até o primeiro obstáculo (como o braço da câmera normal)
				FHitResult CamHit;
				FCollisionQueryParams CQ(SCENE_QUERY_STAT(RatWinnerCam), false, WinnerRat);
				if (GetWorld()->SweepSingleByChannel(CamHit, Focus, Eye, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(14.f), CQ))
				{
					Eye = CamHit.Location;
				}
				WinnerCam->SetActorLocationAndRotation(Eye, (Focus - Eye).Rotation());
				if (GetViewTarget() != WinnerCam)
				{
					SetViewTargetWithBlend(WinnerCam, 1.2f, VTBlend_Cubic);
				}
			}
		}
		else if (WinnerCam)
		{
			SetViewTargetWithBlend(GetPawn(), 0.4f);
			WinnerCam->Destroy();
			WinnerCam = nullptr;
		}
	}

	TickAutoMove(DeltaTime);
}

void ARatPlayerController::RatSoundTest()
{
	// toca um som gravado e um sintetizado e registra o estado do áudio (por que o exe estaria mudo?)
	RatSfx::PlayCue(this, ERatSfx::FirePistol);
	RatSfx::PlayCue(this, ERatSfx::Medal);
	for (const float Delay : { 0.15f, 1.f, 3.f })
	{
		FTimerHandle H;
		GetWorldTimerManager().SetTimer(H, FTimerDelegate::CreateWeakLambda(this, [this, Delay]()
		{
			FAudioDeviceHandle Dev = GetWorld()->GetAudioDevice();
			FAudioDevice* D = Dev.GetAudioDevice();
			if (Delay < 0.5f && GEngine)
			{
				GEngine->Exec(GetWorld(), TEXT("au.DumpActiveSounds"));   // a lista é montada na thread de áudio
			}
			UE_LOG(LogRatucho, Display, TEXT("[SoundTest] +%.2fs device=%d foco=%d volApp=%.2f volFundo=%.2f useSound=%d volume=%.2f"),
				Delay, D ? (int32)D->DeviceID : -1, (int32)FApp::HasFocus(),
				FApp::GetVolumeMultiplier(), FApp::GetUnfocusedVolumeMultiplier(), GEngine ? (int32)GEngine->UseSound() : -1,
				RatSettings::Get().MasterVolume);
		}), Delay, false);
	}
}

void ARatPlayerController::RatTestKill(int32 Mode)
{
	// 9 = sequência para captura: elimina 2 seguidos (dupla) e depois é eliminado (killcam), começando em 9 s
	if (Mode == 9)
	{
		const float T0 = 9.f;
		for (const TPair<float, int32>& Step : { TPair<float, int32>(T0, 0), TPair<float, int32>(T0 + 1.2f, 0), TPair<float, int32>(T0 + 5.f, 1) })
		{
			FTimerHandle H;
			GetWorldTimerManager().SetTimer(H, FTimerDelegate::CreateUObject(this, &ARatPlayerController::RatTestKill, Step.Value), Step.Key, false);
		}
		return;
	}
	// passa pelo caminho real de dano (ApplyDirectHit -> TakeDamage -> Die -> GameMode/feed), só escolhe o alvo
	ARatCharacter* Me = Cast<ARatCharacter>(GetPawn());
	if (!HasAuthority() || !Me)
	{
		return;
	}
	ARatCharacter* Other = nullptr;
	float Best = TNumericLimits<float>::Max();
	for (ARatCharacter* R : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (R != Me && !R->IsDead() && FVector::DistSquared(R->GetActorLocation(), Me->GetActorLocation()) < Best)
		{
			Best = FVector::DistSquared(R->GetActorLocation(), Me->GetActorLocation());
			Other = R;
		}
	}
	if (!Other)
	{
		return;
	}
	ARatCharacter* Victim = Mode == 0 ? Other : Me;
	ARatCharacter* Killer = Mode == 0 ? Me : Other;
	const FVector Dir = (Victim->GetActorLocation() - Killer->GetActorLocation()).GetSafeNormal();
	const FVector At = Victim->GetActorLocation() + FVector(0.f, 0.f, 30.f);
	const FHitResult Hit(Victim, Victim->GetCapsuleComponent(), At, -Dir);
	ARatProjectile::ApplyDirectHit(Hit, 999.f, Dir, ERatWeaponType::Rifle, Killer->GetController(), Killer);
	UE_LOG(LogRatucho, Display, TEXT("[TestKill] %s -> %s"), *Killer->GetDisplayName(), *Victim->GetDisplayName());
}

void ARatPlayerController::RatAutoMove(int32 Mode)
{
	AutoMoveMode = Mode;
	AutoStartTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	AutoMoveTime = 0.f;
	UE_LOG(LogRatucho, Display, TEXT("RatAutoMove %d"), Mode);
	if (Mode == 0)
	{
		if (ARatCharacter* Rat = Cast<ARatCharacter>(GetPawn()))
		{
			Rat->GetRatMovement()->SetSprinting(false);
			Rat->GetWeapon()->SetTriggerHeld(false);
		}
	}
}

void ARatPlayerController::TickAutoMove(float DeltaTime)
{
	ARatCharacter* Rat = Cast<ARatCharacter>(GetPawn());
	if (AutoMoveMode == 0 || !Rat || Rat->IsDead())
	{
		return;
	}
	AutoMoveTime += DeltaTime;
	// -RatLogBones: altura dos ossos acima do chão (base da cápsula), para ajustar poses sem depender da câmera
	if (FParse::Param(FCommandLine::Get(), TEXT("RatLogBones")) && FMath::Fmod(AutoMoveTime, 0.4f) < DeltaTime && Rat->Puppet)
	{
		const float Floor = Rat->GetActorLocation().Z - Rat->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		FString Line;
		for (const TCHAR* B : { TEXT("foot_l"), TEXT("foot_r"), TEXT("hand_l"), TEXT("hand_r"), TEXT("pelvis"), TEXT("chest"), TEXT("head") })
		{
			Line += FString::Printf(TEXT(" %s=%.0f"), B, Rat->Puppet->GetBoneLocation(FName(B)).Z - Floor);
		}
		UE_LOG(LogRatucho, Display, TEXT("[Bones] vel=%.0f quad=%.2f%s"), Rat->GetVelocity().Size2D(), Rat->Puppet->GetQuadAlpha(), *Line);
	}
	// Vitrine: começa no centro livre da cozinha, câmera mais afastada para ver o corpo inteiro.
	if (AutoMoveMode >= 4 && AutoMoveMode != 8 && AutoMoveMode != 10 && !bAutoPlaced && HasAuthority())
	{
		bAutoPlaced = true;
		if (AutoMoveMode != 6)
		{
			Rat->SetActorLocation(FVector(0.f, -450.f, 80.f), false, nullptr, ETeleportType::TeleportPhysics);
		}
		if (Rat->CameraBoom)
		{
			Rat->CameraBoom->TargetArmLength = 330.f;
		}
	}
	// 16 = teste de escalada: coloca o rato de frente para cada móvel grande (vindo do meio da sala), empurra para
	// frente por 8 s e registra a maior altura alcançada em cada um.
	if (AutoMoveMode == 16)
	{
		if (!HasAuthority())
		{
			return;
		}
		static TArray<TWeakObjectPtr<AActor>> Pieces;
		static int32 PieceIdx = -1;
		static float PieceTime = 0.f, BaseZ = 0.f, MaxZ = 0.f;
		static bool bEverClimbed = false;
		static FVector PushDir = FVector::ForwardVector;
		static FVector LightStart = FVector::ZeroVector;
		if (PieceIdx < 0)
		{
			// só começa com a rodada valendo (o início da rodada reposiciona os ratos e estragaria a 1ª medida)
			const ARatuchoGameState* CGS = GetWorld()->GetGameState<ARatuchoGameState>();
			if (!CGS || CGS->Phase != ERatMatchPhase::InProgress)
			{
				return;
			}
			Pieces.Reset();
			static const TCHAR* Wanted[] = { TEXT("Fridge"), TEXT("Stove"), TEXT("SinkCounter"), TEXT("LowShelf"), TEXT("Island"), TEXT("DiningSet"),
				TEXT("BarrelCrate"), TEXT("Crate"), TEXT("Cart"), TEXT("TrashCan"), TEXT("Stool") };
			for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
			{
				const UStaticMesh* M = It->GetStaticMeshComponent() ? It->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
				const FString N = GetNameSafe(M);
				if (It->IsHidden())
				{
					continue;   // móvel antigo guardado (trocado pelo novo)
				}
				for (const TCHAR* W : Wanted)
				{
					if (N.Equals(FString(TEXT("SM_RZ_")) + W) || N.Equals(FString(TEXT("SM_K_")) + W)) { Pieces.Add(*It); break; }
				}
			}
			PieceIdx = 0; PieceTime = 999.f;
			UE_LOG(LogRatucho, Display, TEXT("[ClimbTest] %d móveis"), Pieces.Num());
		}
		PieceTime += DeltaTime;
		if (PieceTime > 8.f)
		{
			if (PieceTime < 900.f && Pieces.IsValidIndex(PieceIdx - 1) && Pieces[PieceIdx - 1].IsValid())
			{
				const AActor* Grabbed = Rat->GetRatMovement()->GetLastClimbActor();
				const UStaticMeshComponent* GC = Grabbed ? Grabbed->FindComponentByClass<UStaticMeshComponent>() : nullptr;
				UE_LOG(LogRatucho, Display, TEXT("[ClimbTest] %s: subiu %.0f cm (escalou=%d, agarrou em %s)"),
					*GetNameSafe(Pieces[PieceIdx - 1]->FindComponentByClass<UStaticMeshComponent>()->GetStaticMesh()), MaxZ - BaseZ, bEverClimbed ? 1 : 0,
					GC ? *GetNameSafe(GC->GetStaticMesh()) : *GetNameSafe(Grabbed));
			}
			if (!Pieces.IsValidIndex(PieceIdx))
			{
				AutoMoveMode = 0;
				UE_LOG(LogRatucho, Display, TEXT("[ClimbTest] fim"));
				return;
			}
			const FBox B = Pieces[PieceIdx]->GetComponentsBoundingBox();
			const FVector C = B.GetCenter(), E = B.GetExtent();
			// vem pelo lado mais livre (o que tem mais espaço fora do móvel, sem parede nem outro móvel colado)
			FVector Side = FVector::ForwardVector;
			float BestFree = -1.f;
			for (const FVector& S : { FVector(1.f, 0.f, 0.f), FVector(-1.f, 0.f, 0.f), FVector(0.f, 1.f, 0.f), FVector(0.f, -1.f, 0.f) })
			{
				const float Ext = S.X != 0.f ? E.X : E.Y;
				const FVector From = FVector(C.X, C.Y, 80.f) + S * (Ext + 40.f);
				if (FMath::Abs(From.X) > 2480.f || FMath::Abs(From.Y) > 1690.f)
				{
					continue;   // atrás da face da parede (vão entre o painel e a parede de fora): não é lado de verdade
				}
				FHitResult H;
				FCollisionQueryParams Q(SCENE_QUERY_STAT(RatClimbTestSide), false, Rat);
				Q.AddIgnoredActor(Pieces[PieceIdx].Get());
				const FVector StartTry = FVector(C.X, C.Y, 80.f) + S * (Ext + 90.f);
				// o ponto de partida já encosta em outro móvel/parede (lado colado no vizinho): volumes de túnel não contam
				TArray<FOverlapResult> Ov;
				GetWorld()->OverlapMultiByChannel(Ov, StartTry, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(60.f), Q);
				if (Ov.ContainsByPredicate([](const FOverlapResult& O) { return O.GetActor() && O.GetActor()->IsA<AStaticMeshActor>(); }))
				{
					continue;
				}
				const float Free = GetWorld()->SweepSingleByChannel(H, From, From + S * 400.f, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(40.f), Q) ? H.Distance : 400.f;
				if (Free > BestFree) { BestFree = Free; Side = S; }
			}
			if (GetNameSafe(Pieces[PieceIdx]->FindComponentByClass<UStaticMeshComponent>()->GetStaticMesh()).Contains(TEXT("LowShelf")))
			{
				Side = FVector(1.f, 0.f, 0.f);   // estante: a frente é aberta (nichos); escala pela lateral maciça, como os bots
			}
			FVector Start = FVector(C.X, C.Y, 80.f) + Side * ((Side.X != 0.f ? E.X : E.Y) + 90.f);
			if (GetNameSafe(Pieces[PieceIdx]->FindComponentByClass<UStaticMeshComponent>()->GetStaticMesh()).Contains(TEXT("DiningSet")))
			{
				// mesa: mira numa perna (pelo meio passaria por baixo do tampo sem encostar em nada)
				const FVector Perp(-Side.Y, Side.X, 0.f);
				Start += Perp * ((Side.X != 0.f ? E.Y : E.X) * 0.28f);
			}
			Rat->SetActorLocation(Start, false, nullptr, ETeleportType::TeleportPhysics);
			Rat->GetRatMovement()->SetMovementMode(MOVE_Falling);
			UE_LOG(LogRatucho, Display, TEXT("[ClimbTest] -> %s lado %s início %s"), *GetNameSafe(Pieces[PieceIdx].Get()), *Side.ToCompactString(), *Rat->GetActorLocation().ToCompactString());
			PushDir = -Side;
			LightStart = Start;
			SetControlRotation(FRotator(-10.f, PushDir.Rotation().Yaw + 35.f, 0.f));
			PieceTime = 0.f; BaseZ = Start.Z; MaxZ = Start.Z; bEverClimbed = false;
			Rat->GetRatMovement()->ClearLastClimbActor();
			++PieceIdx;
		}
		// móveis leves: 4 s só andando (não pode agarrar), depois pulando contra eles (tem que agarrar)
		static bool bJumpPhase = false;
		const FString TestName = Pieces.IsValidIndex(PieceIdx - 1) && Pieces[PieceIdx - 1].IsValid()
			? GetNameSafe(Pieces[PieceIdx - 1]->FindComponentByClass<UStaticMeshComponent>()->GetStaticMesh()) : FString();
		const bool bNow = PieceTime > 4.f && (TestName.Contains(TEXT("DiningSet")) || TestName.Contains(TEXT("Stool")));
		if (bNow && !bJumpPhase)
		{
			const AActor* G = Rat->GetRatMovement()->GetLastClimbActor();
			const UStaticMeshComponent* GM = G ? G->FindComponentByClass<UStaticMeshComponent>() : nullptr;
			UE_LOG(LogRatucho, Display, TEXT("[ClimbTest] %s andando: agarrou em %s"), *TestName, GM ? *GetNameSafe(GM->GetStaticMesh()) : TEXT("nada"));
			Rat->SetActorLocation(LightStart, false, nullptr, ETeleportType::TeleportPhysics);
			Rat->GetRatMovement()->SetMovementMode(MOVE_Falling);
			Rat->GetRatMovement()->ClearLastClimbActor();
			MaxZ = BaseZ;
		}
		bJumpPhase = bNow;
		if (bNow)
		{
			if (FMath::Fmod(PieceTime, 1.f) < 0.1f && !Rat->GetRatMovement()->IsClimbing()) { Rat->Jump(); }
			else { Rat->StopJumping(); }
		}
		Rat->AddMovementInput(PushDir, 1.f);
		MaxZ =FMath::Max(MaxZ, Rat->GetActorLocation().Z);
		bEverClimbed |= Rat->GetRatMovement()->IsClimbing();
		return;
	}
	// Modos de vitrine (câmera de lado, para capturas de teste):
	// 4 = só caminhada em círculo, 5 = só corrida de 4 patas em círculo, 6 = vai reto para +X (escalar o móvel).
	if (AutoMoveMode == 8)
	{
		// Teste dos túneis: começa no primeiro buraco e atravessa a rede a cada 2,5 s.
		if (!HasAuthority())
		{
			return;
		}
		if (!bAutoPlaced)
		{
			for (ARatTunnel* T : TActorRange<ARatTunnel>(GetWorld()))
			{
				if (T && T->Order == 0)
				{
					const FTransform X = T->GetExitTransform();
					Rat->SetActorLocation(X.GetLocation() + FVector(0.f, 0.f, 40.f), false, nullptr, ETeleportType::TeleportPhysics);
					SetControlRotation(X.Rotator() + FRotator(-12.f, 180.f, 0.f));
					bAutoPlaced = true;
					break;
				}
			}
			return;
		}
		if (FMath::Fmod(AutoMoveTime, 2.5f) < DeltaTime)
		{
			if (ARatTunnel* T = Rat->GetOverlappingTunnel())
			{
				const bool bOk = T->TravelServer(Rat);
				ARatTunnel* D = T->GetDestination();
				UE_LOG(LogRatucho, Display, TEXT("[Tunnel] %s -> %s viajou=%d agora em %s"), *T->DisplayName.ToString(),
					D ? *D->DisplayName.ToString() : TEXT("-"), bOk ? 1 : 0, *Rat->GetActorLocation().ToCompactString());
				SetControlRotation(Rat->GetActorRotation() + FRotator(-12.f, 180.f, 0.f));
			}
			else
			{
				UE_LOG(LogRatucho, Display, TEXT("[Tunnel] fora de qualquer buraco em %s"), *Rat->GetActorLocation().ToCompactString());
			}
		}
		return;
	}
	if (AutoMoveMode == 15)
	{
		// Test drive: a cada 9 s entra num veículo diferente (skate, patinete, iogurte, lata) e dirige em zigue-zague.
		if (HasAuthority())
		{
			TArray<ARatVehicle*> Vs;
			for (ARatVehicle* V : TActorRange<ARatVehicle>(GetWorld())) { Vs.Add(V); }
			Vs.Sort([](const ARatVehicle& A, const ARatVehicle& B) { return A.GetType() < B.GetType(); });
			const double T = GetWorld()->GetTimeSeconds() - AutoStartTime;
			int32 StartIdx = 0;
			FParse::Value(FCommandLine::Get(), TEXT("RatVehStart="), StartIdx);
			const int32 Idx = Vs.Num() ? ((static_cast<int32>(T / 9.0) + StartIdx) % Vs.Num()) : -1;
			ARatVehicle* Want = Vs.IsValidIndex(Idx) ? Vs[Idx] : nullptr;
			ARatVehicle* Cur = Rat->GetDrivenVehicle();
			if (Cur && Cur != Want)
			{
				Cur->ServerExit(false);
				Cur = nullptr;
			}
			if (!Cur && Want && !Rat->IsDead())
			{
				Rat->SetActorLocation(Want->GetActorLocation() - Want->GetActorRightVector() * 140.f + FVector(0.f, 0.f, 60.f), false, nullptr, ETeleportType::TeleportPhysics);
				Want->ServerEnter(Rat);
				Cur = Rat->GetDrivenVehicle();
			}
			if (Cur)
			{
				const float Phase = static_cast<float>(FMath::Fmod(T, 9.0));
				Cur->SetDriveInput(FVector2D(FMath::Sin(Phase * 1.3f) * 0.8f, Phase < 7.f ? 1.f : -0.6f));
				Cur->SetBoost(Phase > 3.f && Phase < 3.3f);
				Cur->SetDrift(Phase > 4.5f && Phase < 6.f);
				if (FMath::Fmod(T, 1.0) < GetWorld()->GetDeltaSeconds())
				{
					UE_LOG(LogRatucho, Display, TEXT("[VehTest] %s vel=%.0f vida=%.0f%% pos=%s"), *Cur->GetDisplayName().ToString(), Cur->GetSpeed(), Cur->GetHealthFrac() * 100.f, *Cur->GetActorLocation().ToCompactString());
				}
			}
		}
		if (const ARatVehicle* Cur = Rat->GetDrivenVehicle())
		{
			const FRotator Want(-16.f, Cur->GetActorRotation().Yaw + 25.f, 0.f);
			SetControlRotation(FMath::RInterpTo(GetControlRotation(), Want, GetWorld()->GetDeltaSeconds(), 4.f));
		}
		return;
	}
	if (AutoMoveMode == 14)
	{
		// Câmera no gato: o rato fica escondido, voando alto atrás dele (fora do alcance), olhando para o gato.
		for (ARatCat* Cat : TActorRange<ARatCat>(GetWorld()))
		{
			Rat->SetActorHiddenInGame(true);
			Rat->GetCharacterMovement()->SetMovementMode(MOVE_Flying);
			const FVector Back = -Cat->GetActorForwardVector().GetSafeNormal2D();
			const FVector Side = FVector::CrossProduct(FVector::UpVector, Back);
			const FVector Want = Cat->GetActorLocation() + Back * 700.f + Side * 500.f + FVector(0.f, 0.f, 600.f);
			if (HasAuthority())
			{
				Rat->SetActorLocation(FMath::VInterpTo(Rat->GetActorLocation(), Want, GetWorld()->GetDeltaSeconds(), 3.f), false, nullptr, ETeleportType::TeleportPhysics);
			}
			if (Rat->CameraBoom) { Rat->CameraBoom->TargetArmLength = 300.f; Rat->CameraBoom->bDoCollisionTest = false; }
			SetControlRotation((Cat->GetActorLocation() - Rat->GetActorLocation()).Rotation());
			break;
		}
		return;
	}
	if (AutoMoveMode == 17)
	{
		// Vistoria do mapa: câmera parada em cada canto da cozinha por 3 s (rato escondido, sem braço de câmera).
		static const FVector Views[][2] = {
			{ FVector(1300, 400, 1000), FVector(2150, 850, 650) },     // pia + torradeira (de cima)
			{ FVector(-1500, 200, 900), FVector(-2400, 1400, 400) },   // canto sudeste: porta vermelha, janela, vaso
			{ FVector(200, -300, 1100), FVector(900, -650, 900) },     // liquidificador na ilha
			{ FVector(-1000, -800, 1000), FVector(-1600, -1550, 750) },// estante: micro-ondas
			{ FVector(1300, -600, 1000), FVector(2200, -1100, 500) },  // geladeira + fogão + coifa
			{ FVector(-600, 300, 1000), FVector(-1250, 1150, 560) },   // mesa de jantar
			{ FVector(1150, 750, 120), FVector(2150, 850, 650) },      // pia (do chão)
			{ FVector(400, 700, 120), FVector(900, 1700, 400) },       // parede leste: vaso, prateleira
			{ FVector(-1200, -500, 120), FVector(-2400, -700, 250) },  // parede sul: lixeira, barril
			{ FVector(-800, -500, 120), FVector(-1300, -1650, 650) },  // parede oeste: estante, micro-ondas, trilho
			{ FVector(1400, 900, 120), FVector(2300, 1600, 200) },     // vaso do canto nordeste
		};
		const int32 N = UE_ARRAY_COUNT(Views);
		const int32 Idx = FMath::FloorToInt(AutoMoveTime / 3.f) % N;
		if (HasAuthority())
		{
			Rat->SetActorLocation(Views[Idx][0], false, nullptr, ETeleportType::TeleportPhysics);
		}
		Rat->SetActorHiddenInGame(true);
		if (Rat->CameraBoom) { Rat->CameraBoom->TargetArmLength = 0.f; Rat->CameraBoom->bDoCollisionTest = false; Rat->CameraBoom->SocketOffset = FVector::ZeroVector; }
		SetControlRotation((Views[Idx][1] - Views[Idx][0]).Rotation());
		return;
	}
	if (AutoMoveMode == 13)
	{
		// Fundo do menu: câmera alta olhando a cozinha, rato escondido.
		if (HasAuthority() && !bAutoPlaced)
		{
			bAutoPlaced = true;
			Rat->SetActorLocation(FVector(-1700.f, -1500.f, 80.f), false, nullptr, ETeleportType::TeleportPhysics);
		}
		Rat->SetActorHiddenInGame(true);
		if (Rat->CameraBoom) { Rat->CameraBoom->TargetArmLength = 900.f; Rat->CameraBoom->bDoCollisionTest = false; }
		SetControlRotation(FRotator(-14.f, 38.f, 0.f));
		return;
	}
	if (AutoMoveMode == 12)
	{
		// Vitrine do movimento: de lado, perto; ciclo parado (1,5 s) -> andando (3 s) -> correndo (3 s).
		const float Cyc = FMath::Fmod(AutoMoveTime, 7.5f);
		if (HasAuthority() && AutoRunStart.IsZero())
		{
			// ponto livre do chão com 1500 cm livres em +Y (mapa do gato)
			for (ARatCat* Cat : TActorRange<ARatCat>(GetWorld()))
			{
				TArray<FVector> Pts;
				Cat->GetFloorPoints(Pts);
				FCollisionQueryParams Q(SCENE_QUERY_STAT(RatRunTest), false, Rat);
				for (const FVector& P : Pts)
				{
					const FVector A(P.X, P.Y, Cat->GetFloorZ() + 60.f);
					if (!GetWorld()->SweepTestByChannel(A, A + FVector(0.f, 1500.f, 0.f), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(40.f, 35.f), Q))
					{
						AutoRunStart = A; break;
					}
				}
			}
			if (AutoRunStart.IsZero())
			{
				FCollisionQueryParams Q(SCENE_QUERY_STAT(RatRunTest2), false, Rat);
				for (const ARatSpawnPoint* SP : TActorRange<ARatSpawnPoint>(GetWorld()))
				{
					for (const FVector& Dir : { FVector(0.f, 1500.f, 0.f), FVector(0.f, -1500.f, 0.f) })
					{
						const FVector A = SP->GetActorLocation() + FVector(0.f, 0.f, 40.f) - Dir.GetSafeNormal() * 0.f;
						if (AutoRunStart.IsZero() && Dir.Y > 0.f && !GetWorld()->SweepTestByChannel(A, A + Dir, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(40.f, 35.f), Q))
						{
							AutoRunStart = A;
						}
					}
				}
			}
			if (AutoRunStart.IsZero()) { AutoRunStart = FVector(-300.f, -1500.f, 80.f); }
		}
		if (HasAuthority() && Cyc < DeltaTime)
		{
			Rat->SetActorLocation(AutoRunStart, false, nullptr, ETeleportType::TeleportPhysics);
			Rat->SetActorRotation(FRotator(0.f, 90.f, 0.f));
		}
		if (Rat->CameraBoom) { Rat->CameraBoom->TargetArmLength = 230.f; }
		SetControlRotation(FRotator(-24.f, 0.f, 0.f));
		if (Cyc > 1.5f)
		{
			Rat->AddMovementInput(FVector(0.f, 1.f, 0.f), 1.f);
		}
		Rat->GetRatMovement()->SetSprinting(Cyc > 4.5f);
		return;
	}
	if (AutoMoveMode == 11)
	{
		// Vitrine da pegada: rato parado de perfil (e depois de frente), câmera perto; troca de arma a cada 2 s.
		if (HasAuthority())
		{
			Rat->SetActorRotation(FRotator(0.f, 90.f, 0.f));
			if (Rat->CameraBoom) { Rat->CameraBoom->TargetArmLength = 230.f; }
			const int32 W = static_cast<int32>(AutoMoveTime / 2.f) % RatuchoDefaults::NumWeapons;
			if (Rat->GetWeapon() && static_cast<int32>(Rat->GetWeapon()->GetWeaponType()) != W)
			{
				Rat->GetWeapon()->ServerSetWeapon(static_cast<ERatWeaponType>(W));
			}
		}
		const bool bFront = FMath::Fmod(AutoMoveTime, 2.f) > 1.f;
		SetControlRotation(FRotator(-22.f, bFront ? -90.f : 0.f, 0.f));
		return;
	}
	if (AutoMoveMode == 10)
	{
		// Vitrine do queijo: fica a ~9 m dele, no chão, olhando para ele.
		const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
		if (const ACheese* Cheese = GS ? GS->Cheese : nullptr)
		{
			const FVector CL = Cheese->GetActorLocation();
			if (!bAutoPlaced && HasAuthority())
			{
				bAutoPlaced = true;
				FVector Dir = (FVector(0.f, 0.f, CL.Z) - CL).GetSafeNormal2D();
				if (Dir.IsNearlyZero()) { Dir = FVector(-1.f, 0.f, 0.f); }
				Rat->SetActorLocation(FVector(CL.X, CL.Y, 0.f) + Dir * 900.f + FVector(0.f, 0.f, 60.f), false, nullptr, ETeleportType::TeleportPhysics);
			}
			const FRotator Look = (CL + FVector(0.f, 0.f, 200.f) - Rat->GetActorLocation()).Rotation();
			SetControlRotation(FRotator(FMath::Clamp(Look.Pitch, -20.f, 35.f), Look.Yaw, 0.f));
		}
		return;
	}
	if (AutoMoveMode == 9)
	{
		// Galeria de tiro: parado no centro, mirando ao longo da cozinha, atirando sem parar.
		SetControlRotation(FRotator(-4.f, 90.f + 18.f * FMath::Sin(AutoMoveTime * 0.7f), 0.f));
		Rat->GetWeapon()->SetTriggerHeld(true);
		return;
	}
	if (AutoMoveMode == 7)
	{
		// Teste do queijo: teleporta até ele, pega e anda em círculo (alternando andar/correr).
		const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
		ACheese* Cheese = GS ? GS->Cheese : nullptr;
		if (Cheese && !Rat->IsCarryingCheese())
		{
			if (Cheese->IsFree() && HasAuthority())
			{
				Rat->SetActorLocation(Cheese->GetActorLocation() + FVector(-60.f, 0.f, 40.f), false, nullptr, ETeleportType::TeleportPhysics);
				Cheese->TryPickup(Rat, true);
				bAutoPlaced = false; // depois de pegar, volta ao centro para andar em campo aberto
			}
			return;
		}
		const float Yaw = AutoMoveTime * 80.f;
		SetControlRotation(FRotator(-10.f, Yaw + 85.f, 0.f));
		Rat->AddMovementInput(FRotator(0.f, Yaw, 0.f).Vector(), 1.f);
		Rat->GetRatMovement()->SetSprinting(FMath::Fmod(AutoMoveTime, 6.f) > 3.f);
		if (!bAutoPlaced && HasAuthority())
		{
			bAutoPlaced = true;
			Rat->SetActorLocation(FVector(0.f, -450.f, 80.f), false, nullptr, ETeleportType::TeleportPhysics);
			if (Rat->CameraBoom) { Rat->CameraBoom->TargetArmLength = 330.f; }
		}
		return;
	}
	if (AutoMoveMode >= 4)
	{
		const bool bClimbTest = AutoMoveMode == 6;
		float Yaw = bClimbTest ? 0.f : AutoMoveTime * 80.f;
		if (AutoMoveMode == 5)
		{
			// corrida em linha reta (+Y) repetida a cada 2,4 s, câmera de lado
			Yaw = 90.f;
			if (HasAuthority() && FMath::Fmod(AutoMoveTime, 2.4f) < DeltaTime)
			{
				Rat->SetActorLocation(FVector(-150.f, -650.f, 80.f), false, nullptr, ETeleportType::TeleportPhysics);
				Rat->SetActorRotation(FRotator(0.f, 90.f, 0.f));
			}
		}
		SetControlRotation(FRotator(-10.f, Yaw + (bClimbTest ? 115.f : 85.f), 0.f));
		Rat->AddMovementInput(FRotator(0.f, Yaw, 0.f).Vector(), 1.f);
		Rat->GetRatMovement()->SetSprinting(AutoMoveMode == 5);
		AutoMoveLogTimer += DeltaTime;
		if (AutoMoveLogTimer >= 0.5f)
		{
			AutoMoveLogTimer = 0.f;
			UE_LOG(LogRatucho, Display, TEXT("[AutoMove] modo=%d Loc=%s Vel=%s Climb=%d Sprint=%d"), AutoMoveMode,
				*Rat->GetActorLocation().ToCompactString(), *Rat->GetVelocity().ToCompactString(),
				Rat->GetRatMovement()->IsClimbing() ? 1 : 0, Rat->GetRatMovement()->IsSprinting() ? 1 : 0);
		}
		return;
	}
	// Modo 3 = vitrine: círculo menor e câmera de lado (para ver a marcha bípede/quadrúpede).
	const float Yaw = AutoMoveTime * (AutoMoveMode == 3 ? 55.f : 25.f);
	SetControlRotation(FRotator(-8.f, Yaw + (AutoMoveMode == 3 ? 80.f : 0.f), 0.f));
	Rat->AddMovementInput(FRotator(0.f, Yaw, 0.f).Vector(), 1.f);
	Rat->GetRatMovement()->SetSprinting(FMath::Fmod(AutoMoveTime, 6.f) < 3.f);
	if (FMath::Fmod(AutoMoveTime, 2.f) < DeltaTime)
	{
		Rat->Jump();
	}
	else
	{
		Rat->StopJumping();
	}
	if (AutoMoveMode == 2)
	{
		Rat->GetWeapon()->SetTriggerHeld(true);
		if (FParse::Param(FCommandLine::Get(), TEXT("RatAutoAim")) && !Rat->IsAiming()) { Rat->SetAimingForTest(true); }
	}

	AutoMoveLogTimer += DeltaTime;
	if (AutoMoveLogTimer >= 1.f)
	{
		AutoMoveLogTimer = 0.f;
		UE_LOG(LogRatucho, Display, TEXT("[AutoMove] %s Role=%d Loc=%s Speed=%.0f Sprint=%d HP=%.0f Ammo=%d"),
			*Rat->GetDisplayName(), static_cast<int32>(Rat->GetLocalRole()), *Rat->GetActorLocation().ToCompactString(),
			Rat->GetVelocity().Size2D(), Rat->GetRatMovement()->IsSprinting() ? 1 : 0, Rat->GetHealth(), Rat->GetWeapon()->GetAmmo());
	}
}
