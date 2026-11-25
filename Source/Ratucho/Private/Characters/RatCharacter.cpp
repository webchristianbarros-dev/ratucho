#include "Characters/RatCharacter.h"
#include "Game/RatSettings.h"

#include "AI/RatBotController.h"
#include "Camera/CameraComponent.h"
#include "Characters/RatMovementComponent.h"
#include "Gameplay/RatVehicle.h"
#include "Combat/RatProjectile.h"
#include "Characters/RatPuppetComponent.h"
#include "Combat/RatWeaponComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Game/RatuchoGameMode.h"
#include "Game/RatuchoGameState.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/SpringArmComponent.h"
#include "Gameplay/Cheese.h"
#include "InputActionValue.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/RatPlayerController.h"
#include "Player/RatPlayerState.h"
#include "UI/RatSfx.h"
#include "UObject/ConstructorHelpers.h"
#include "World/RatTunnel.h"
#include "Components/SkeletalMeshComponent.h"

namespace RatDims
{
	// Rato ~68 cm no mundo do jogo; cozinha em escala ~8x (ver docs/BALANCE.md).
	constexpr float CapsuleRadius = 30.f;
	constexpr float CapsuleHalfHeight = 34.f;
}

ARatCharacter::ARatCharacter(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<URatMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;

	GetCapsuleComponent()->InitCapsuleSize(RatDims::CapsuleRadius, RatDims::CapsuleHalfHeight);

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;

	RatMovement = Cast<URatMovementComponent>(GetCharacterMovement());

	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	// Enquadramento da referência: câmera baixa e próxima, rato grande no quadro, levemente à esquerda.
	CameraBoom->SetRelativeLocation(FVector(0.f, 0.f, 30.f));
	CameraBoom->TargetArmLength = 200.f;
	CameraBoom->SocketOffset = FVector(0.f, 38.f, 34.f);
	CameraBoom->bUsePawnControlRotation = true;
	CameraBoom->bDoCollisionTest = true;
	CameraBoom->ProbeSize = 14.f;
	CameraBoom->ProbeChannel = ECC_Camera;
	CameraBoom->bEnableCameraLag = true;
	CameraBoom->CameraLagSpeed = 14.f;
	CameraBoom->CameraLagMaxDistance = 60.f;

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	FollowCamera->bUsePawnControlRotation = false;
	FollowCamera->SetFieldOfView(80.f);

	Weapon = CreateDefaultSubobject<URatWeaponComponent>(TEXT("Weapon"));

	VisualRoot = CreateDefaultSubobject<USceneComponent>(TEXT("VisualRoot"));
	VisualRoot->SetupAttachment(RootComponent);
	VisualRoot->SetRelativeLocation(FVector(0.f, 0.f, -RatDims::CapsuleHalfHeight));

	// Rato do Blender: frente da malha = +Y -> gira -90° para alinhar com o ator (+X).
	Puppet = CreateDefaultSubobject<URatPuppetComponent>(TEXT("Puppet"));
	Puppet->SetupAttachment(VisualRoot);
	Puppet->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	// Rato do Tripo convertido para o nosso esqueleto (mesmos nomes de ossos); cai para o rato antigo se faltar.
	// RATAZANA: personagens próprios (Pedrinho, Nina, Juno), mesmo esqueleto; cada um com sua malha e material.
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkPedrinho(TEXT("/Game/Ratucho/Characters/RatHQ/SK_RatHQ_Pedrinho.SK_RatHQ_Pedrinho"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkNina(TEXT("/Game/Ratucho/Characters/RatHQ/SK_RatHQ_Nina.SK_RatHQ_Nina"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkJuno(TEXT("/Game/Ratucho/Characters/RatHQ/SK_RatHQ_Juno.SK_RatHQ_Juno"));
	CharacterMeshes = { SkPedrinho.Object, SkNina.Object, SkJuno.Object };
	if (SkPedrinho.Succeeded())
	{
		Puppet->SetSkinnedAssetAndUpdate(SkPedrinho.Object);
	}
	Puppet->SetCastShadow(true);

	for (int32 i = 0; i < 3; ++i)
	{
		UStaticMeshComponent* A = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Accessory%d"), i));
		A->SetupAttachment(Puppet);
		A->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		A->SetCanEverAffectNavigation(false);
		A->SetVisibility(false);
		AccessoryComps.Add(A);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		// roupa de cima e de baixo: malhas 3D com o mesmo esqueleto do rato (copiam a pose do boneco)
		USkeletalMeshComponent* K = CreateDefaultSubobject<USkeletalMeshComponent>(*FString::Printf(TEXT("Cloth%d"), i));
		K->SetupAttachment(Puppet);
		K->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		K->SetCanEverAffectNavigation(false);
		K->bUseBoundsFromLeaderPoseComponent = true;
		K->SetCastShadow(true);
		K->SetVisibility(false);
		ClothComps.Add(K);
	}

	CheeseSocket = CreateDefaultSubobject<USceneComponent>(TEXT("CheeseSocket"));
	CheeseSocket->SetupAttachment(Puppet);

	WeaponMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WeaponMesh"));
	WeaponMesh->SetupAttachment(Puppet);
	WeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WeaponMesh->SetCanEverAffectNavigation(false);
	// RATAZANA: as 4 armas próprias (ordem de ERatWeaponType)
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W0(RatuchoDefaults::WeaponArt(ERatWeaponType::CheesePistol).MeshPath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W1(RatuchoDefaults::WeaponArt(ERatWeaponType::Rifle).MeshPath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W2(RatuchoDefaults::WeaponArt(ERatWeaponType::KetchupCannon).MeshPath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W3(RatuchoDefaults::WeaponArt(ERatWeaponType::GooGun).MeshPath);
	WeaponMeshAssets = { W0.Object, W1.Object, W2.Object, W3.Object };
	WeaponMesh->SetStaticMesh(W0.Object);

	GetMesh()->SetVisibility(false);
}

void ARatCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARatCharacter, Health);
	DOREPLIFETIME(ARatCharacter, bIsDead);
	DOREPLIFETIME(ARatCharacter, InvulnerableUntil);
	DOREPLIFETIME(ARatCharacter, DeathDir);
	DOREPLIFETIME(ARatCharacter, bKillHead);
	DOREPLIFETIME(ARatCharacter, DrivenVehicle);
	DOREPLIFETIME(ARatCharacter, bAiming);
}

void ARatCharacter::BeginPlay()
{
	Super::BeginPlay();
	Health = MaxHealth;
	ApplyColors();
	UpdateWeaponVisual(Weapon ? Weapon->GetWeaponType() : ERatWeaponType::CheesePistol);
}

void ARatCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority() && DrivenVehicle)
	{
		DrivenVehicle->ServerExit(false); // rato destruído dirigindo (nova rodada/desconexão): libera o veículo
	}
	// Portador destruído (desconexão, troca de mapa): o queijo cai onde ele estava.
	if (HasAuthority() && bCarryingCheese)
	{
		if (ACheese* Cheese = FindCheese())
		{
			if (Cheese->GetCarrier() == this)
			{
				Cheese->DropAt(GetActorLocation(), true);
			}
		}
	}
	Super::EndPlay(EndPlayReason);
}

ACheese* ARatCharacter::FindCheese() const
{
	const ARatuchoGameState* GS = GetWorld() ? GetWorld()->GetGameState<ARatuchoGameState>() : nullptr;
	return GS ? GS->Cheese : nullptr;
}

bool ARatCharacter::IsInvulnerable() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS && GS->GetServerWorldTimeSeconds() < InvulnerableUntil;
}

FString ARatCharacter::GetDisplayName() const
{
	const APlayerState* PS = GetPlayerState();
	return PS ? PS->GetPlayerName() : TEXT("Rato");
}

// ============================================================================
// Regras (servidor)
// ============================================================================

void ARatCharacter::ServerInitForRound(ERatWeaponType WeaponType, float InvulnerabilitySeconds)
{
	if (!HasAuthority())
	{
		return;
	}
	Health = MaxHealth;
	bIsDead = false;
	LastDamager.Reset();
	const AGameStateBase* GS = GetWorld()->GetGameState();
	InvulnerableUntil = (GS ? GS->GetServerWorldTimeSeconds() : 0.0) + InvulnerabilitySeconds;
	if (Weapon)
	{
		Weapon->ServerSetWeapon(WeaponType);
	}
}

void ARatCharacter::ServerFreeze()
{
	if (!HasAuthority())
	{
		return;
	}
	if (Weapon)
	{
		Weapon->ServerResetState();
	}
	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
}

float ARatCharacter::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (!HasAuthority() || bIsDead || DamageAmount <= 0.f || IsInvulnerable())
	{
		return 0.f;
	}
	if (const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>())
	{
		if (GS->Phase != ERatMatchPhase::InProgress)
		{
			return 0.f;
		}
	}
	// Sem dano próprio na primeira versão.
	if (EventInstigator && EventInstigator == GetController())
	{
		return 0.f;
	}

	// arma/região do golpe (os tiros avisam antes; o resto = "outro")
	const uint8 HitWeapon = PendingHitWeapon;
	const bool bHitHead = bPendingHitHead;
	PendingHitWeapon = 255;
	bPendingHitHead = false;
	if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
	{
		LastHitDir = static_cast<const FPointDamageEvent&>(DamageEvent).ShotDirection.GetSafeNormal2D();
	}
	else if (DamageCauser)
	{
		LastHitDir = (GetActorLocation() - DamageCauser->GetActorLocation()).GetSafeNormal2D();
	}

	const float Applied = FMath::Min(Health, DamageAmount);
	const float Old = Health;
	Health -= Applied;
	if (EventInstigator)
	{
		LastDamager = EventInstigator;
		if (ARatBotController* Bot = Cast<ARatBotController>(GetController()))
		{
			Bot->NotifyDamagedBy(EventInstigator);
		}
	}
	OnRep_Health(Old); // no servidor RepNotify não dispara sozinho

	if (Health <= 0.f)
	{
		KillWeapon = HitWeapon;
		bKillHead = bHitHead;
		DeathDir = LastHitDir;
		Die(EventInstigator);
	}
	return Applied;
}

void ARatCharacter::FellOutOfWorld(const UDamageType& DmgType)
{
	if (HasAuthority() && !bIsDead)
	{
		Health = 0.f;
		Die(nullptr); // queda: não conta como eliminação de outro participante
	}
}

void ARatCharacter::KillByCat()
{
	if (!HasAuthority() || bIsDead || IsInvulnerable())
	{
		return;
	}
	const float Old = Health;
	Health = 0.f;
	OnRep_Health(Old);
	bKilledByCat = true;
	Die(nullptr);
}

void ARatCharacter::Die(AController* Killer)
{
	if (!HasAuthority() || bIsDead)
	{
		return;
	}
	bIsDead = true;
	if (DrivenVehicle)
	{
		DrivenVehicle->ServerExit(false);
	}

	if (bCarryingCheese)
	{
		if (ACheese* Cheese = FindCheese())
		{
			const float HH = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
			Cheese->DropAt(GetActorLocation() - FVector(0.f, 0.f, HH * 0.5f), false);
		}
	}

	if (Weapon)
	{
		Weapon->ServerResetState();
	}
	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
	OnRep_IsDead();

	if (ARatuchoGameMode* GM = GetWorld()->GetAuthGameMode<ARatuchoGameMode>())
	{
		GM->OnRatKilled(this, Killer);
	}
}

void ARatCharacter::OnRep_Health(float OldHealth)
{
	if (Health < OldHealth)
	{
		DamageFlash = 1.f;
		VisualScale = FVector(1.15f, 1.15f, 0.85f);
		HurtTilt = 1.f;
		// quem levou o tiro ouve um guincho de dor (só o dono, em 2D)
		if (IsLocallyControlled() && !IsBotControlled() && Health > 0.f)
		{
			RatSfx::PlayCue(this, ERatSfx::Hurt, nullptr, FMath::FRandRange(0.92f, 1.1f));
		}
	}
}

void ARatCharacter::OnRep_IsDead()
{
	if (bIsDead)
	{
		// Corpo não bloqueia tiros nem outros ratos.
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Ignore);
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
		DeathAnim = 0.f;
		const FVector Loc = GetActorLocation();
		RatSfx::PlayCue(this, ERatSfx::Death, &Loc);
		if (WeaponMesh) { WeaponMesh->SetVisibility(false); }
	}
}

// ============================================================================
// Ações do jogador
// ============================================================================

void ARatCharacter::ServerInteract_Implementation()
{
	if (bIsDead)
	{
		return;
	}
	// Dirigindo: E sai do veículo.
	if (DrivenVehicle)
	{
		DrivenVehicle->ServerExit(false);
		return;
	}
	// Dentro de um buraco de rato: atravessa os móveis por dentro até o próximo buraco.
	if (ARatTunnel* Tunnel = GetOverlappingTunnel())
	{
		if (Tunnel->TravelServer(this))
		{
			return;
		}
	}
	ACheese* Cheese = FindCheese();
	if (Cheese && Cheese->IsFree() && FVector::Dist(Cheese->GetActorLocation(), GetActorLocation()) <= Cheese->PickupRange)
	{
		Cheese->TryPickup(this, true); // servidor valida alcance, posse única e fase
		return;
	}
	// Perto de um veículo livre: entra e dirige.
	if (ARatVehicle* Vehicle = FindEnterableVehicle())
	{
		Vehicle->ServerEnter(this);
		return;
	}
	if (Cheese)
	{
		Cheese->TryPickup(this, true);
	}
}

ARatVehicle* ARatCharacter::FindEnterableVehicle() const
{
	ARatVehicle* Best = nullptr;
	float BestD = MAX_flt;
	for (ARatVehicle* V : TActorRange<ARatVehicle>(GetWorld()))
	{
		if (V->CanEnter(this))
		{
			const float D = FVector::DistSquared(V->GetActorLocation(), GetActorLocation());
			if (D < BestD) { BestD = D; Best = V; }
		}
	}
	return Best;
}

void ARatCharacter::SetDrivenVehicle(ARatVehicle* Vehicle)
{
	DrivenVehicle = Vehicle;
	ApplyDrivingState();
}

void ARatCharacter::OnRep_DrivenVehicle()
{
	ApplyDrivingState();
}

void ARatCharacter::ApplyDrivingState()
{
	if (!RatMovement)
	{
		return;
	}
	if (DrivenVehicle)
	{
		// no assento: o movimento do rato para (o veículo o carrega); continua levando tiro e segurando o queijo
		RatMovement->StopMovementImmediately();
		RatMovement->DisableMovement();
		RatMovement->SetComponentTickEnabled(false);
		RatMovement->SetSprinting(false);
		if (CameraBoom) { CameraBoom->TargetArmLength = 330.f; } // câmera mais longe para ver o veículo
	}
	else
	{
		if (CameraBoom) { CameraBoom->TargetArmLength = 200.f; }
		RatMovement->SetComponentTickEnabled(true);
		if (!bIsDead)
		{
			RatMovement->SetMovementMode(MOVE_Falling);
		}
	}
	LastDriveInput = FVector2D(99.f, 99.f);
}

void ARatCharacter::SendDriveInput(const FVector2D& Input)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!Input.Equals(LastDriveInput, 0.02f) || Now - LastDriveSend > 0.15)
	{
		LastDriveInput = Input;
		LastDriveSend = Now;
		ServerDriveInput(Input);
	}
}

void ARatCharacter::ServerDriveInput_Implementation(FVector2D Input)
{
	if (DrivenVehicle)
	{
		DrivenVehicle->SetDriveInput(Input);
	}
}

void ARatCharacter::ServerVehicleDrift_Implementation(bool bOn)
{
	if (DrivenVehicle) { DrivenVehicle->SetDrift(bOn); }
}

void ARatCharacter::ServerVehicleBoost_Implementation(bool bOn)
{
	if (DrivenVehicle) { DrivenVehicle->SetBoost(bOn); }
}

ARatTunnel* ARatCharacter::GetOverlappingTunnel() const
{
	TArray<AActor*> Found;
	GetOverlappingActors(Found, ARatTunnel::StaticClass());
	return Found.Num() > 0 ? Cast<ARatTunnel>(Found[0]) : nullptr;
}

void ARatCharacter::ServerThrowCheese_Implementation()
{
	if (bIsDead)
	{
		return;
	}
	if (ACheese* Cheese = FindCheese())
	{
		Cheese->Throw(this); // só funciona se este rato for o portador
	}
}

void ARatCharacter::ServerSelectWeapon_Implementation(ERatWeaponType NewType)
{
	// Troca de arma (1/2/rodinha): validada no servidor; a escolha fica no PlayerState (sobrevive ao respawn).
	if (bIsDead || !Weapon || Weapon->GetWeaponType() == NewType)
	{
		return;
	}
	Weapon->ServerSetWeapon(NewType);
	if (ARatPlayerState* PS = GetPlayerState<ARatPlayerState>())
	{
		PS->Weapon = NewType;
	}
}

void ARatCharacter::Input_Weapon1(const FInputActionValue&) { ServerSelectWeapon(ERatWeaponType::CheesePistol); }
void ARatCharacter::Input_Weapon2(const FInputActionValue&) { ServerSelectWeapon(ERatWeaponType::Rifle); }
void ARatCharacter::Input_Weapon3(const FInputActionValue&) { ServerSelectWeapon(ERatWeaponType::KetchupCannon); }
void ARatCharacter::Input_Weapon4(const FInputActionValue&) { ServerSelectWeapon(ERatWeaponType::GooGun); }
void ARatCharacter::Input_WeaponNext(const FInputActionValue& Value)
{
	if (Weapon)
	{
		// rodinha para cima = próxima, para baixo = anterior
		const float Dir = Value.Get<float>() < 0.f ? -1.f : 1.f;
		const int32 N = RatuchoDefaults::NumWeapons;
		const int32 Cur = static_cast<int32>(Weapon->GetWeaponType());
		ServerSelectWeapon(static_cast<ERatWeaponType>((Cur + (Dir > 0.f ? 1 : N - 1)) % N));
	}
}

void ARatCharacter::OnCheeseCarryChanged(bool bCarrying)
{
	bCarryingCheese = bCarrying;
}

void ARatCharacter::NotifyLocalFired()
{
	CombatFacingUntil = GetWorld()->GetTimeSeconds() + 0.9;
	// coice da câmera por arma (mirando, metade)
	float Kick = 1.1f;
	if (Weapon)
	{
		switch (Weapon->GetWeaponType())
		{
		case ERatWeaponType::Rifle:         Kick = 2.6f; break;
		case ERatWeaponType::KetchupCannon: Kick = 3.4f; break;
		case ERatWeaponType::GooGun:        Kick = 0.45f; break;
		default: break;
		}
	}
	Kick *= bAiming ? 0.55f : 1.f;
	RecoilPending += Kick;
	RecoilToRecover = FMath::Min(RecoilToRecover + Kick * 0.6f, 8.f);
	RecoilYawPending += FMath::FRandRange(-0.25f, 0.25f) * Kick;
	NotifyFiredVisual();
	SetCombatFacing(true);
}

void ARatCharacter::SetCombatFacing(bool bEnable)
{
	if (bCombatFacing == bEnable || !RatMovement)
	{
		return;
	}
	bCombatFacing = bEnable;
	RatMovement->bOrientRotationToMovement = !bEnable;
	RatMovement->bUseControllerDesiredRotation = bEnable;
}

void ARatCharacter::UpdateWeaponVisual(ERatWeaponType WeaponType)
{
	if (!WeaponMesh)
	{
		return;
	}
	const int32 I = static_cast<int32>(WeaponType);
	if (WeaponMeshAssets.IsValidIndex(I) && WeaponMeshAssets[I])
	{
		WeaponMesh->SetStaticMesh(WeaponMeshAssets[I]);
	}
	// pegada: leva o ponto da mão (Grip) da arma para a origem e gira o cano para a frente do personagem (+Y da malha)
	const FRatWeaponArt& Art = RatuchoDefaults::WeaponArt(WeaponType);
	const FQuat R(FVector::UpVector, FMath::DegreesToRadians(Art.Yaw));
	WeaponGripFix = FTransform(R, R.RotateVector(-Art.Grip));
	HeldGunLength = FMath::Abs(Art.Muzzle.X - Art.Grip.X);
}

void ARatCharacter::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	ApplyColors();
}

void ARatCharacter::OnRep_PlayerState()
{
	Super::OnRep_PlayerState();
	ApplyColors();
}

void ARatCharacter::ApplyAccessories()
{
	const ARatPlayerState* PS = GetPlayerState<ARatPlayerState>();
	const USkeletalMesh* SK = Puppet ? Cast<USkeletalMesh>(Puppet->GetSkinnedAsset()) : nullptr;
	if (!PS || !SK)
	{
		return;
	}
	const FString Rat = RatuchoDefaults::CharacterAssetName(PS->Character);
	// Roupas de corpo: peças 3D que seguem o esqueleto do rato + mangas pintadas na pele (TopTex do M_RatSkin)
	{
		static const TCHAR* Params[2] = { TEXT("TopTex"), TEXT("BottomTex") };
		const int32 Cloth[2] = { PS->AccTop, PS->AccBottom };
		for (int32 k = 0; k < 2; ++k)
		{
			RatuchoDefaults::ApplyCloth(ClothComps.IsValidIndex(k) ? ClothComps[k].Get() : nullptr, Puppet, k, Cloth[k], Rat);
			UTexture* T = RatuchoDefaults::ClothSkinLayer(k, Cloth[k], Rat);
			for (UMaterialInstanceDynamic* MID : FurMIDs)
			{
				if (MID && T) { MID->SetTextureParameterValue(Params[k], T); }
			}
		}
	}
	const int32 Choice[3] = { PS->AccHead, PS->AccEyes, PS->AccNeck };
	static const FName Bones[3] = { TEXT("head"), TEXT("head"), TEXT("chest") };
	const FReferenceSkeleton& Ref = SK->GetRefSkeleton();
	for (int32 Slot = 0; Slot < 3 && Slot < AccessoryComps.Num(); ++Slot)
	{
		UStaticMeshComponent* A = AccessoryComps[Slot];
		const TArrayView<const FRatAccessory> Cat = RatuchoDefaults::Accessories(Slot);
		if (!A || !Cat.IsValidIndex(Choice[Slot]))
		{
			if (A) { A->SetVisibility(false); }
			continue;
		}
		const FString Path = FString::Printf(TEXT("/Game/Ratucho/Characters/Ratazana/Accessories/SM_Acc_%s_%s.SM_Acc_%s_%s"),
			Cat[Choice[Slot]].Id, *Rat, Cat[Choice[Slot]].Id, *Rat);
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Path);
		const int32 BI = Ref.FindBoneIndex(Bones[Slot]);
		if (!M || BI == INDEX_NONE)
		{
			A->SetVisibility(false);
			continue;
		}
		// a malha do acessório está no espaço do personagem (pose de repouso): relativo ao osso = inverso do osso em repouso
		FTransform BoneCS = Ref.GetRefBonePose()[BI];
		for (int32 P = Ref.GetParentIndex(BI); P != INDEX_NONE; P = Ref.GetParentIndex(P))
		{
			BoneCS = BoneCS * Ref.GetRefBonePose()[P];
		}
		A->SetStaticMesh(M);
		A->AttachToComponent(Puppet, FAttachmentTransformRules::KeepRelativeTransform, Bones[Slot]);
		A->SetRelativeTransform(BoneCS.Inverse());
		A->SetVisibility(true);
	}
}

void ARatCharacter::ApplyColors()
{
	if (const ARatPlayerState* PS = GetPlayerState<ARatPlayerState>())
	{
		FurColor = PS->RatColor;
	}
	FurMIDs.Reset();
	if (!Puppet)
	{
		return;
	}
	const ARatPlayerState* RatPS = GetPlayerState<ARatPlayerState>();
	const int32 CharIdx = RatPS ? static_cast<int32>(RatPS->Character) : 0;
	// RATAZANA: troca a malha do personagem (o material vem na própria malha); MIDs para o brilho de dano.
	if (CharacterMeshes.IsValidIndex(CharIdx) && CharacterMeshes[CharIdx])
	{
		if (Puppet->GetSkinnedAsset() != CharacterMeshes[CharIdx])
		{
			Puppet->EmptyOverrideMaterials();   // sem os materiais do rato anterior (UV diferente)
			Puppet->SetSkinnedAssetAndUpdate(CharacterMeshes[CharIdx]);
		}
		for (int32 Slot = 0; Slot < Puppet->GetNumMaterials(); ++Slot)
		{
			if (UMaterialInstanceDynamic* MID = Puppet->CreateDynamicMaterialInstance(Slot))
			{
				FurMIDs.Add(MID);
			}
		}
		ApplyAccessories();
		return;
	}
	// Rato do Tripo (antigo): uma instância de material por personagem, aplicada em todos os slots.
	if (CharacterMaterials.IsValidIndex(CharIdx) && CharacterMaterials[CharIdx] && Puppet->GetMaterialIndex(TEXT("M_RatFur")) == INDEX_NONE)
	{
		for (int32 Slot = 0; Slot < Puppet->GetNumMaterials(); ++Slot)
		{
			Puppet->SetMaterial(Slot, CharacterMaterials[CharIdx]);
			if (UMaterialInstanceDynamic* MID = Puppet->CreateDynamicMaterialInstance(Slot))
			{
				FurMIDs.Add(MID);
			}
		}
		return;
	}
	const int32 FurSlot = Puppet->GetMaterialIndex(TEXT("M_RatFur"));
	if (FurSlot != INDEX_NONE)
	{
		if (UMaterialInstanceDynamic* MID = Puppet->CreateDynamicMaterialInstance(FurSlot))
		{
			MID->SetVectorParameterValue(TEXT("Color"), FurColor);
			// barriga/focinho: versão clara e quente da cor do pelo
			MID->SetVectorParameterValue(TEXT("BellyColor"), FMath::Lerp(FurColor, FLinearColor(0.96f, 0.86f, 0.74f), 0.65f));
			FurMIDs.Add(MID);
		}
	}
}

// ============================================================================
// Input
// ============================================================================

void ARatCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	ARatPlayerController* PC = Cast<ARatPlayerController>(GetController());
	if (!EIC || !PC)
	{
		return;
	}
	const FRatInputActions& A = PC->GetInputActions();
	EIC->BindAction(A.Move, ETriggerEvent::Triggered, this, &ARatCharacter::Input_Move);
	EIC->BindAction(A.Move, ETriggerEvent::Completed, this, &ARatCharacter::Input_MoveCompleted);
	EIC->BindAction(A.Look, ETriggerEvent::Triggered, this, &ARatCharacter::Input_Look);
	EIC->BindAction(A.Jump, ETriggerEvent::Started, this, &ARatCharacter::Input_JumpStarted);
	EIC->BindAction(A.Jump, ETriggerEvent::Completed, this, &ARatCharacter::Input_JumpCompleted);
	EIC->BindAction(A.Sprint, ETriggerEvent::Started, this, &ARatCharacter::Input_SprintStarted);
	EIC->BindAction(A.Sprint, ETriggerEvent::Completed, this, &ARatCharacter::Input_SprintCompleted);
	EIC->BindAction(A.Fire, ETriggerEvent::Started, this, &ARatCharacter::Input_FireStarted);
	EIC->BindAction(A.Fire, ETriggerEvent::Completed, this, &ARatCharacter::Input_FireCompleted);
	if (A.Aim)
	{
		EIC->BindAction(A.Aim, ETriggerEvent::Started, this, &ARatCharacter::Input_AimStarted);
		EIC->BindAction(A.Aim, ETriggerEvent::Completed, this, &ARatCharacter::Input_AimCompleted);
	}
	EIC->BindAction(A.Interact, ETriggerEvent::Started, this, &ARatCharacter::Input_Interact);
	EIC->BindAction(A.ThrowCheese, ETriggerEvent::Started, this, &ARatCharacter::Input_ThrowCheese);
	EIC->BindAction(A.Reload, ETriggerEvent::Started, this, &ARatCharacter::Input_Reload);
	EIC->BindAction(A.Weapon1, ETriggerEvent::Started, this, &ARatCharacter::Input_Weapon1);
	EIC->BindAction(A.Weapon2, ETriggerEvent::Started, this, &ARatCharacter::Input_Weapon2);
	EIC->BindAction(A.Weapon3, ETriggerEvent::Started, this, &ARatCharacter::Input_Weapon3);
	EIC->BindAction(A.Weapon4, ETriggerEvent::Started, this, &ARatCharacter::Input_Weapon4);
	EIC->BindAction(A.WeaponNext, ETriggerEvent::Started, this, &ARatCharacter::Input_WeaponNext);
}

void ARatCharacter::Input_Move(const FInputActionValue& Value)
{
	const FVector2D V = Value.Get<FVector2D>();
	if (!Controller || bIsDead)
	{
		return;
	}
	if (DrivenVehicle)
	{
		SendDriveInput(V); // W/S acelerador, A/D volante
		return;
	}
	const FRotator Yaw(0.f, Controller->GetControlRotation().Yaw, 0.f);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), V.Y);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), V.X);
}

void ARatCharacter::Input_Look(const FInputActionValue& Value)
{
	// mirando: bem mais devagar (luneta do rifle ainda mais) para acertar com calma
	const float AimSlow = FMath::Lerp(1.f, (Weapon && Weapon->GetWeaponType() == ERatWeaponType::Rifle) ? 0.3f : 0.6f, AimBlend);
	const FVector2D V = Value.Get<FVector2D>() * LookSensitivity * RatSettings::Get().MouseSensitivity * AimSlow;
	if (!V.IsNearlyZero(0.01f)) { LastLookInputTime = GetWorld()->GetTimeSeconds(); }
	AddControllerYawInput(V.X);
	AddControllerPitchInput(V.Y);
}

void ARatCharacter::Input_SprintStarted(const FInputActionValue&)   { if (DrivenVehicle) { ServerVehicleBoost(true); return; } if (RatMovement) { RatMovement->SetSprinting(true); } }
void ARatCharacter::Input_SprintCompleted(const FInputActionValue&) { if (DrivenVehicle) { ServerVehicleBoost(false); return; } if (RatMovement) { RatMovement->SetSprinting(false); } }
void ARatCharacter::Input_MoveCompleted(const FInputActionValue&)   { if (DrivenVehicle) { SendDriveInput(FVector2D::ZeroVector); } }
void ARatCharacter::Input_AimStarted(const FInputActionValue&)      { if (!bIsDead && !DrivenVehicle) { bAiming = true; ServerSetAiming(true); } }
void ARatCharacter::Input_AimCompleted(const FInputActionValue&)    { bAiming = false; ServerSetAiming(false); }
void ARatCharacter::ServerSetAiming_Implementation(bool bOn)       { bAiming = bOn && !bIsDead; }
void ARatCharacter::Input_JumpStarted(const FInputActionValue&)     { if (DrivenVehicle) { ServerVehicleDrift(true); return; } if (!bIsDead) { Jump(); } }
void ARatCharacter::Input_JumpCompleted(const FInputActionValue&)   { if (DrivenVehicle) { ServerVehicleDrift(false); return; } StopJumping(); }
void ARatCharacter::Input_FireStarted(const FInputActionValue&)     { if (Weapon) { Weapon->SetTriggerHeld(true); } }
void ARatCharacter::Input_FireCompleted(const FInputActionValue&)   { if (Weapon) { Weapon->SetTriggerHeld(false); } }
void ARatCharacter::Input_Interact(const FInputActionValue&)        { ServerInteract(); }
void ARatCharacter::Input_ThrowCheese(const FInputActionValue&)     { if (bCarryingCheese) { ServerThrowCheese(); } }
void ARatCharacter::Input_Reload(const FInputActionValue&)          { if (Weapon) { Weapon->RequestReload(); } }

bool ARatCharacter::CanJumpInternal_Implementation() const
{
	if (bIsDead)
	{
		return false;
	}
	if (RatMovement && RatMovement->IsClimbing())
	{
		return true;
	}
	return Super::CanJumpInternal_Implementation();
}

// ============================================================================
// Feedback visual
// ============================================================================

void ARatCharacter::OnJumped_Implementation()
{
	Super::OnJumped_Implementation();
	VisualScale = FVector(0.85f, 0.85f, 1.25f);
}

void ARatCharacter::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);
	const float Impact = FMath::Clamp(LastFallSpeed / HardLandingSpeed, 0.f, 1.f);
	VisualScale = FVector(1.05f + 0.3f * Impact, 1.05f + 0.3f * Impact, 0.95f - 0.4f * Impact);
}

void ARatCharacter::OnMovementModeChanged(EMovementMode PrevMovementMode, uint8 PreviousCustomMode)
{
	Super::OnMovementModeChanged(PrevMovementMode, PreviousCustomMode);
	if (GetLocalRole() == ROLE_SimulatedProxy && RatMovement)
	{
		if (PrevMovementMode == MOVE_Falling && RatMovement->IsMovingOnGround())
		{
			VisualScale = FVector(1.15f, 1.15f, 0.8f);
		}
		else if (RatMovement->IsFalling() && GetVelocity().Z > 100.f)
		{
			VisualScale = FVector(0.85f, 0.85f, 1.25f);
		}
	}
}

void ARatCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (RatMovement && RatMovement->IsFalling())
	{
		LastFallSpeed = FMath::Max(0.f, -GetVelocity().Z);
	}

	// Jogador local: volta a orientar pelo movimento depois de parar de atirar.
	if (IsLocallyControlled() && !IsBotControlled() && bCombatFacing && GetWorld()->GetTimeSeconds() > CombatFacingUntil)
	{
		SetCombatFacing(false);
	}

	VisualScale = FMath::VInterpTo(VisualScale, FVector::OneVector, DeltaSeconds, 10.f);

	// Mira (local): aproxima a câmera e fecha o campo de visão; o rifle vira luneta (zoom forte)
	if (IsLocallyControlled() && FollowCamera && CameraBoom && !DrivenVehicle)
	{
		const bool bAim = bAiming && !bIsDead;
		AimBlend = FMath::FInterpTo(AimBlend, bAim ? 1.f : 0.f, DeltaSeconds, 12.f);
		const bool bScope = Weapon && Weapon->GetWeaponType() == ERatWeaponType::Rifle;
		FollowCamera->SetFieldOfView(FMath::Lerp(DefaultFOV, bScope ? 22.f : 62.f, AimBlend));
		CameraBoom->TargetArmLength = FMath::Lerp(DefaultArm, bScope ? 90.f : 140.f, AimBlend);
		// mirando: câmera por cima do ombro direito (a cabeça grande do rato não tapa a mira)
		CameraBoom->SocketOffset = FMath::Lerp(FVector(0.f, 38.f, 34.f), FVector(0.f, 64.f, 30.f), AimBlend);
		if (bAim && !bCombatFacing) { SetCombatFacing(true); }
		// "soco" no campo de visão a cada tiro (sensação de impacto)
		const float Since = static_cast<float>(GetWorld()->GetTimeSeconds() - LastFireVisualTime);
		FollowCamera->SetFieldOfView(FollowCamera->FieldOfView + 2.2f * FMath::Max(0.f, 1.f - Since / 0.09f) * (1.f - 0.6f * AimBlend));
	}
	// Killcam (local, morto): a câmera se afasta do corpo e vira para quem te eliminou
	if (IsLocallyControlled() && !IsBotControlled() && bIsDead && Controller && CameraBoom)
	{
		KillCamBlend = FMath::Min(1.f, KillCamBlend + DeltaSeconds * 1.2f);
		CameraBoom->TargetArmLength = FMath::Lerp(DefaultArm, 430.f, FMath::SmoothStep(0.f, 1.f, KillCamBlend));
		const ARatuchoGameState* KGS = GetWorld()->GetGameState<ARatuchoGameState>();
		const APlayerState* KPS = KGS ? KGS->LocalKillerPS.Get() : nullptr;
		const APawn* KP = KPS ? KPS->GetPawn() : nullptr;
		if (KP && KP != this && GetWorld()->GetTimeSeconds() - KGS->LocalDeathTime < 10.0)
		{
			FRotator Want = (KP->GetActorLocation() - GetActorLocation()).Rotation();
			Want.Pitch = FMath::Clamp(Want.Pitch - 14.f, -50.f, 15.f);
			Controller->SetControlRotation(FMath::RInterpTo(Controller->GetControlRotation(), Want, DeltaSeconds, 3.5f));
		}
	}
	// Coice da câmera (local): sobe rápido e volta ~60% devagar, como num FPS
	if (IsLocallyControlled() && Controller && !IsBotControlled() && (RecoilPending > 0.001f || RecoilToRecover > 0.001f))
	{
		FRotator R = Controller->GetControlRotation();
		const float Up = FMath::Min(RecoilPending, DeltaSeconds * 70.f);
		RecoilPending -= Up;
		float Down = 0.f;
		if (RecoilPending <= 0.001f && GetWorld()->GetTimeSeconds() - LastFireVisualTime > 0.08)
		{
			Down = FMath::Min(RecoilToRecover, DeltaSeconds * 9.f);
			RecoilToRecover -= Down;
		}
		R.Pitch = FRotator::NormalizeAxis(R.Pitch + Up - Down);
		R.Yaw += RecoilYawPending * FMath::Min(1.f, DeltaSeconds * 25.f);
		RecoilYawPending *= 1.f - FMath::Min(1.f, DeltaSeconds * 25.f);
		Controller->SetControlRotation(R);
	}
	// Dirigindo (local): câmera de perseguição — volta para trás do veículo quando o mouse fica parado,
	// olha um pouco de cima e se afasta/abre o campo de visão com a velocidade.
	if (IsLocallyControlled() && DrivenVehicle && Controller && CameraBoom && FollowCamera)
	{
		const FVector Vel = DrivenVehicle->GetVelocity();
		const float Speed = Vel.Size2D();
		const float SpeedK = FMath::Clamp(Speed / 1400.f, 0.f, 1.f);
		CameraBoom->TargetArmLength = FMath::FInterpTo(CameraBoom->TargetArmLength, 340.f + 140.f * SpeedK, DeltaSeconds, 3.f);
		FollowCamera->SetFieldOfView(FMath::FInterpTo(FollowCamera->FieldOfView, DefaultFOV + 12.f * SpeedK, DeltaSeconds, 3.f));
		if (GetWorld()->GetTimeSeconds() - LastLookInputTime > 0.6)
		{
			// derrapando, segue para onde o carro vai (não para onde o nariz aponta)
			const float HeadingYaw = (Speed > 250.f ? Vel.Rotation().Yaw : DrivenVehicle->GetActorRotation().Yaw);
			FRotator R = Controller->GetControlRotation();
			const float Rate = 1.5f + 2.5f * SpeedK;
			R.Yaw = FMath::RInterpTo(FRotator(0.f, R.Yaw, 0.f), FRotator(0.f, HeadingYaw, 0.f), DeltaSeconds, Rate).Yaw;
			R.Pitch = FMath::FInterpTo(FRotator::NormalizeAxis(R.Pitch), -14.f, DeltaSeconds, 2.f);
			Controller->SetControlRotation(R);
		}
	}

	if (VisualRoot)
	{
		FRotator Target(0.f, 0.f, 0.f);
		const FVector BaseLoc(0.f, 0.f, -RatDims::CapsuleHalfHeight);
		if (bIsDead)
		{
			// Morte de desenho animado (DeathAnim = segundos desde a morte):
			// pula girando → cai de costas e quica → patinhas tremendo → "puf" de fumaça e estrelas e some.
			const float T0 = DeathAnim;
			DeathAnim += DeltaSeconds;
			const float T = DeathAnim;
			FVector Off = BaseLoc;
			FRotator R = FRotator::ZeroRotator;
			FVector Sc = FVector::OneVector;
			// o tiro empurra o corpo: voa para longe de quem atirou (no espaço local do rato) e capota
			const FVector Push = GetActorTransform().InverseTransformVectorNoScale(FVector(DeathDir)) * (bKillHead ? 150.f : 105.f);
			const float Fly = FMath::Clamp(T / 0.32f, 0.f, 1.f);
			Off += Push * (1.f - FMath::Square(1.f - Fly));
			if (T < 0.32f)
			{
				const float A = T / 0.32f;
				Off.Z += (bKillHead ? 95.f : 75.f) * FMath::Sin(A * PI);   // salto
				R = FRotator(90.f * A, (bKillHead ? 1080.f : 720.f) * A, 0.f);   // gira e vai deitando
				Sc = FVector(1.f - 0.15f * FMath::Sin(A * PI), 1.f - 0.15f * FMath::Sin(A * PI), 1.f + 0.25f * FMath::Sin(A * PI));
			}
			else
			{
				const float B = T - 0.32f;
				const float Bounce = FMath::Abs(FMath::Sin(B * 14.f)) * 22.f * FMath::Exp(-B * 6.f); // quiques
				Off.Z += 16.f + Bounce;                               // deitado de costas (não afunda no chão)
				const float Twitch = (T < 2.3f) ? FMath::Sin(T * 38.f) * 4.f * FMath::Exp(-(T - 0.32f) * 1.2f) : 0.f;
				R = FRotator(90.f, 0.f, Twitch);
				if (B < 0.15f)
				{
					Sc = FVector(1.f, 1.f, 1.f) + FVector(0.25f, 0.25f, -0.3f) * (1.f - B / 0.15f); // amassa ao bater no chão
				}
				if (T > 2.4f)
				{
					const float C = FMath::Clamp((T - 2.4f) / 0.35f, 0.f, 1.f);
					Sc *= FMath::Max(0.f, 1.f - C * C);                // encolhe até sumir
					R.Yaw += 540.f * C;
				}
			}
			// estrelinhas girando sobre a cabeça enquanto está "apagado" (tonto de desenho animado)
			if (T > 0.45f && T < 2.3f && FMath::FloorToInt(T0 / 0.22f) != FMath::FloorToInt(T / 0.22f))
			{
				const float Ang = T * 7.f;
				const FVector Head = VisualRoot->GetComponentTransform().TransformPosition(FVector(0.f, 0.f, 70.f));
				const FVector At = Head + FVector(FMath::Cos(Ang) * 26.f, FMath::Sin(Ang) * 26.f, 18.f);
				ARatImpactFX::SpawnBurst(GetWorld(), At, FVector::UpVector, FLinearColor(1.f, 0.9f, 0.25f), 0.12f, 2, 60.f);
			}
			if (T0 < 2.4f && T >= 2.4f)
			{
				// puf! fumaça branca + estrelinhas amarelas no lugar do corpo (só visual, em cada máquina)
				const FVector At = VisualRoot->GetComponentLocation() + FVector(0.f, 0.f, 30.f);
				ARatImpactFX::SpawnBurst(GetWorld(), At, FVector::UpVector, FLinearColor(0.95f, 0.95f, 0.95f), 0.45f, 14, 260.f);
				ARatImpactFX::SpawnBurst(GetWorld(), At, FVector::UpVector, FLinearColor(1.f, 0.85f, 0.2f), 0.6f, 10, 420.f);
			}
			VisualRoot->SetRelativeLocation(Off);
			VisualRoot->SetRelativeScale3D(Sc);
			VisualRoot->SetRelativeRotation(R);
		}
		else if (const ARatuchoGameState* WGS = GetWorld()->GetGameState<ARatuchoGameState>();
			WGS && WGS->Phase == ERatMatchPhase::Ended && WGS->Winner && WGS->Winner == GetPlayerState())
		{
			// Comemoração do vencedor: pulinhos girando com o queijo, confete colorido em volta
			if (CelebrateTime <= 0.f)
			{
				RatSfx::PlayCue(this, ERatSfx::Fanfare);   // fanfarra para todos (2D)
			}
			CelebrateTime += DeltaSeconds;
			const float Hop = FMath::Abs(FMath::Sin(CelebrateTime * 6.f));
			VisualRoot->SetRelativeLocation(BaseLoc + FVector(0.f, 0.f, 42.f * Hop));
			VisualRoot->SetRelativeScale3D(FVector(1.f + 0.12f * (1.f - Hop), 1.f + 0.12f * (1.f - Hop), 1.f - 0.15f * (1.f - Hop) + 0.1f * Hop));
			VisualRoot->SetRelativeRotation(FRotator(0.f, FMath::Fmod(CelebrateTime * 160.f, 360.f), 0.f));
			if (CelebrateTime - LastConfetti > 0.45f)
			{
				LastConfetti = CelebrateTime;
				static const FLinearColor Colors[] = { FLinearColor(1.f, 0.82f, 0.15f), FLinearColor(1.f, 0.3f, 0.35f), FLinearColor(0.3f, 0.75f, 1.f), FLinearColor(0.45f, 1.f, 0.45f) };
				const FVector At = GetActorLocation() + FVector(FMath::FRandRange(-120.f, 120.f), FMath::FRandRange(-120.f, 120.f), 160.f);
				ARatImpactFX::SpawnBurst(GetWorld(), At, FVector::UpVector, Colors[FMath::RandRange(0, 3)], 0.5f, 16, 380.f);
				RatSfx::PlayCue(this, ERatSfx::ConfettiPop, &At, FMath::FRandRange(0.85f, 1.25f), 0.7f);
			}
		}
		else
		{
			CelebrateTime = 0.f;
			// Degrau suave: andando, a cápsula sobe/desce um degrau num quadro; o corpo desenhado acompanha em ~0,1 s
			const float ActorZ = GetActorLocation().Z;
			const bool bWalkingNow = RatMovement && RatMovement->IsMovingOnGround();
			if (bVisualYawInit && bWalkingNow && bWasWalkingVisual)
			{
				const float DZ = ActorZ - LastActorZ;
				if (FMath::Abs(DZ) > 3.f && FMath::Abs(DZ) < 45.f)
				{
					VisualZOffset = FMath::Clamp(VisualZOffset - DZ, -45.f, 45.f);
				}
			}
			VisualZOffset = FMath::FInterpTo(VisualZOffset, 0.f, DeltaSeconds, 18.f);
			LastActorZ = ActorZ;
			bWasWalkingVisual = bWalkingNow;
			VisualRoot->SetRelativeLocation(BaseLoc + FVector(0.f, 0.f, VisualZOffset));
			VisualRoot->SetRelativeScale3D(VisualScale);
			// tranco ao levar dano: balança para o lado e volta (some em ~0.3 s)
			HurtTilt = FMath::Max(0.f, HurtTilt - DeltaSeconds * 3.5f);
			AliveRot = FMath::RInterpTo(AliveRot, Target, DeltaSeconds, 12.f);
			// Giro visual contínuo: quando a física vira o rato de uma vez (agarrar a parede, subir a borda,
			// passar a mirar), o corpo desenhado acompanha a no máximo ~1200°/s em vez de estalar num quadro.
			const float ActorYaw = GetActorRotation().Yaw;
			if (bVisualYawInit)
			{
				VisualYawOffset = FMath::Clamp(VisualYawOffset - FMath::FindDeltaAngleDegrees(LastActorYaw, ActorYaw), -180.f, 180.f);
				VisualYawOffset = FMath::FInterpConstantTo(VisualYawOffset, 0.f, DeltaSeconds, FMath::Max(1200.f, FMath::Abs(VisualYawOffset) * 10.f));
			}
			bVisualYawInit = true;
			LastActorYaw = ActorYaw;
			const FRotator Turn(0.f, VisualYawOffset, 0.f);
			VisualRoot->SetRelativeRotation(HurtTilt > 0.f ? AliveRot + Turn + FRotator(-9.f * HurtTilt, 0.f, 14.f * HurtTilt * FMath::Sin(HurtTilt * 18.f)) : AliveRot + Turn);
		}

		if (bIsDead || CelebrateTime > 0.f)
		{
			bVisualYawInit = false;   // reaparecer/comemorar: começa alinhado, sem girar do jeito antigo
			VisualYawOffset = 0.f;
			VisualZOffset = 0.f;
			bWasWalkingVisual = false;
		}
		// Invulnerabilidade pós-respawn: pisca discretamente.
		const bool bBlink = !bIsDead && IsInvulnerable() && FMath::Fmod(GetWorld()->GetTimeSeconds(), 0.25) < 0.08;
		VisualRoot->SetVisibility(!bBlink, true);
		if (bIsDead && WeaponMesh)
		{
			WeaponMesh->SetVisibility(false);
		}
	}

	UpdateAnimation(DeltaSeconds);

	// câmera encostada (parede atrás): não desenha o próprio rato para o dono, senão a orelha tapa a tela
	if (IsLocallyControlled() && FollowCamera && Puppet)
	{
		const FVector Head = Puppet->GetComponentLocation() + FVector(0.f, 0.f, 45.f);
		const bool bScoped = bAiming && Weapon && Weapon->GetWeaponType() == ERatWeaponType::Rifle && AimBlend > 0.6f;   // luneta: só a mira
		const bool bTooClose = bScoped || FVector::Dist(FollowCamera->GetComponentLocation(), Head) < 70.f;
		if (bTooClose != bHiddenForCamera)
		{
			bHiddenForCamera = bTooClose;
			Puppet->SetOwnerNoSee(bTooClose);
			TArray<USceneComponent*> Kids;
			Puppet->GetChildrenComponents(true, Kids);
			for (USceneComponent* K : Kids)
			{
				if (UPrimitiveComponent* P = Cast<UPrimitiveComponent>(K)) { P->SetOwnerNoSee(bTooClose); }
			}
		}
	}

	// Flash vermelho ao levar dano (emissivo no pelo).
	if (DamageFlash > 0.f || bFlashActive)
	{
		DamageFlash = FMath::Max(0.f, DamageFlash - DeltaSeconds * 5.f);
		bFlashActive = DamageFlash > 0.f;
		const FLinearColor C = FLinearColor(1.f, 0.08f, 0.04f) * (DamageFlash * 2.f);
		for (UMaterialInstanceDynamic* MID : FurMIDs)
		{
			if (MID)
			{
				MID->SetVectorParameterValue(TEXT("Flash"), C);          // material antigo (vetor)
				MID->SetScalarParameterValue(TEXT("Flash"), DamageFlash);  // M_TripoPBR (escalar)
			}
		}
	}
}

void ARatCharacter::UpdateAnimation(float DeltaSeconds)
{
	if (!Puppet || !RatMovement)
	{
		return;
	}
	// Distância à câmera: ratos longe animam a cada 2 frames (economia de CPU).
	FRatPoseInput In;
	const FVector Vel = GetVelocity();
	In.Speed2D = Vel.Size2D();
	In.WalkSpeed = RatMovement->MaxWalkSpeed;
	In.bSprintGait = In.Speed2D > RatMovement->MaxWalkSpeed * 1.15f; // vale para proxies (sem flag de corrida)
	In.bFalling = RatMovement->IsFalling();
	In.VerticalSpeed = Vel.Z;
	In.bClimbing = RatMovement->IsClimbing();
	In.ClimbSpeed = Vel.Z;
	In.bDead = bIsDead;
	In.RecoilAlpha = FMath::Clamp(1.f - static_cast<float>(GetWorld()->GetTimeSeconds() - LastFireVisualTime) / 0.18f, 0.f, 1.f);
	In.AimPitch = FRotator::NormalizeAxis(GetBaseAimRotation().Pitch);
	In.bCarryingCheese = bCarryingCheese;
	// mirando ou atirando: braços esticados e arma na altura do rosto (fica assim um instante depois do tiro)
	In.bAiming = bAiming || GetWorld()->GetTimeSeconds() - LastFireVisualTime < 0.9;
	In.GunLength = HeldGunLength;
	Puppet->UpdatePuppet(In, DeltaSeconds);

	if (WeaponMesh)
	{
		WeaponMesh->SetRelativeTransform(WeaponGripFix * Puppet->GetWeaponTransform());
	}
	if (CheeseSocket)
	{
		CheeseSocket->SetRelativeTransform(Puppet->GetCheeseTransform());
	}
}
