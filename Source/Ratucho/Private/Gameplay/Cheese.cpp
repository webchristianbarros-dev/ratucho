#include "Gameplay/Cheese.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "World/RatSpawnPoints.h"
#include "EngineUtils.h"

#include "Characters/RatCharacter.h"
#include "Combat/RatProjectile.h"
#include "Components/PointLightComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/RatuchoGameMode.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "RatuchoLog.h"
#include "UObject/ConstructorHelpers.h"

ACheese::ACheese()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(30.f);
	bAlwaysRelevant = true; // o HUD de todos precisa saber onde está

	Collision = CreateDefaultSubobject<USphereComponent>(TEXT("Collision"));
	Collision->InitSphereRadius(26.f);
	Collision->SetCollisionObjectType(ECC_PhysicsBody);
	Collision->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Collision->SetCollisionResponseToAllChannels(ECR_Ignore);
	Collision->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	Collision->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	// A câmera (spring arm) não pode bater no queijo carregado nas costas — senão ela "entra" na cabeça do rato.
	Collision->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Collision->SetCanEverAffectNavigation(false);
	RootComponent = Collision;

	VisualRoot = CreateDefaultSubobject<USceneComponent>(TEXT("VisualRoot"));
	VisualRoot->SetupAttachment(Collision);

	// Fatia de queijo provisória: cunha (cilindro de 3 lados não existe nas formas
	// básicas, então usamos um cubo achatado inclinado + brilho).
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(VisualRoot);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// Cubo de queijo com furos (Tripo, ~45 cm, origem na base). Base no chão: desce o raio da colisão.
	// Se o asset novo não existir, cai para a cunha antiga do Blender.
	// RATAZANA: o gorgonzola (modelo próprio, 50 cm, origem na base) é o queijo da partida.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Gorgonzola(TEXT("/Game/Ratucho/Assets/Kitchen/SM_K_Gorgonzola.SM_K_Gorgonzola"));
	float ArtScale = 1.0f;
	if (Gorgonzola.Succeeded())
	{
		Mesh->SetStaticMesh(Gorgonzola.Object);
		bArtMesh = true;
	}
	Mesh->SetRelativeLocation(FVector(0.f, 0.f, -24.f));
	Mesh->SetRelativeScale3D(FVector(ArtScale));
	Mesh->SetRelativeRotation(FRotator(0.f, 25.f, 0.f));

	Glow = CreateDefaultSubobject<UPointLightComponent>(TEXT("Glow"));
	Glow->SetupAttachment(VisualRoot);
	Glow->SetRelativeLocation(FVector(0.f, 0.f, 40.f));
	Glow->SetIntensity(1800.f);
	Glow->SetAttenuationRadius(260.f);
	Glow->SetLightColor(FLinearColor(1.f, 0.8f, 0.25f));
	Glow->SetCastShadows(false);

	Beam = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Beam"));
	Beam->SetupAttachment(Collision);
	Beam->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Beam->SetCastShadow(false);
	Beam->SetUsingAbsoluteRotation(true);
	Beam->SetUsingAbsoluteScale(true);
	Beam->SetCanEverAffectNavigation(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamCyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BeamMat(TEXT("/Game/Ratucho/Materials/FX/M_CheeseBeam2.M_CheeseBeam2"));
	if (BeamCyl.Succeeded())
	{
		Beam->SetStaticMesh(BeamCyl.Object);
	}
	if (BeamMat.Succeeded())
	{
		Beam->SetMaterial(0, BeamMat.Object);
	}
	else
	{
		Beam->SetVisibility(false);
	}

	Movement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Movement"));
	Movement->SetUpdatedComponent(Collision);
	Movement->bAutoActivate = false;
	Movement->bShouldBounce = true;
	Movement->Bounciness = 0.25f;
	Movement->Friction = 0.6f;
	Movement->BounceVelocityStopSimulatingThreshold = 60.f;
	Movement->ProjectileGravityScale = 1.f;
	Movement->InitialSpeed = 0.f;
	Movement->MaxSpeed = 3000.f;
}

void ACheese::BeginPlay()
{
	Super::BeginPlay();
	LastSafeLocation = GetActorLocation();
	LastTrailLoc = GetActorLocation();
	ApplyCarriedState(Carrier != nullptr);
	if (HasAuthority())
	{
		Movement->OnProjectileStop.AddDynamic(this, &ACheese::HandleProjectileStop);
	}
}

void ACheese::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACheese, Carrier);
}

bool ACheese::TryPickup(ARatCharacter* Rat, bool bRequireRange)
{
	if (!HasAuthority() || !Rat || !IsFree() || Rat->IsDead())
	{
		return false;
	}
	if (ARatuchoGameMode* GM = GetWorld()->GetAuthGameMode<ARatuchoGameMode>())
	{
		if (!GM->IsRoundInProgress())
		{
			return false;
		}
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (LastDropper.Get() == Rat && Now - LastDropTime < RepickCooldown)
	{
		return false;
	}
	if (bRequireRange && FVector::Dist(Rat->GetActorLocation(), GetActorLocation()) > PickupRange)
	{
		return false;
	}

	Movement->StopMovementImmediately();
	Movement->Deactivate();
	ARatCharacter* Old = Carrier;
	Carrier = Rat;
	AttachToComponent(Rat->GetCheeseSocket(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	ApplyCarriedState(true);
	OnRep_Carrier(Old);

	if (ARatuchoGameMode* GM = GetWorld()->GetAuthGameMode<ARatuchoGameMode>())
	{
		GM->NotifyCheeseEvent(ERatCheeseEvent::PickedUp, Rat->GetPlayerState());
	}
	return true;
}

void ACheese::Throw(ARatCharacter* From)
{
	if (!HasAuthority() || !From || Carrier != From)
	{
		return;
	}
	ARatCharacter* Old = Carrier;
	Carrier = nullptr;
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	ApplyCarriedState(false);

	// Sai à frente do rato, num ponto livre (sem atravessar parede).
	const FVector Fwd = From->GetActorForwardVector();
	FVector Start = From->GetActorLocation() + FVector(0.f, 0.f, 30.f);
	FVector Desired = Start + Fwd * 50.f;
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CheeseThrow), false, this);
	Params.AddIgnoredActor(From);
	if (GetWorld()->SweepSingleByChannel(Hit, Start, Desired, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeSphere(Collision->GetScaledSphereRadius()), Params))
	{
		Desired = Hit.Location;
	}
	SetActorLocation(Desired, false, nullptr, ETeleportType::TeleportPhysics);

	LastDropper = From;
	LastDropTime = GetWorld()->GetTimeSeconds();

	Movement->SetUpdatedComponent(Collision);
	Movement->Velocity = Fwd * ThrowForwardSpeed + FVector::UpVector * ThrowUpSpeed + From->GetVelocity() * 0.5f;
	Movement->Activate(true);
	OnRep_Carrier(Old);

	if (ARatuchoGameMode* GM = GetWorld()->GetAuthGameMode<ARatuchoGameMode>())
	{
		GM->NotifyCheeseEvent(ERatCheeseEvent::Thrown, From->GetPlayerState());
	}
}

void ACheese::DropAt(const FVector& DropLocation, bool bFromLeave)
{
	if (!HasAuthority() || IsFree())
	{
		return;
	}
	ARatCharacter* Old = Carrier;
	APlayerState* OldPS = Old ? Old->GetPlayerState() : nullptr;
	Carrier = nullptr;
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	ApplyCarriedState(false);
	LastDropper = Old;
	LastDropTime = GetWorld()->GetTimeSeconds();
	PlaceOnGround(DropLocation);
	OnRep_Carrier(Old);

	if (ARatuchoGameMode* GM = GetWorld()->GetAuthGameMode<ARatuchoGameMode>())
	{
		GM->NotifyCheeseEvent(bFromLeave ? ERatCheeseEvent::DroppedOnLeave : ERatCheeseEvent::DroppedOnDeath, OldPS);
	}
}

void ACheese::PlaceOnGround(const FVector& Location)
{
	if (!HasAuthority())
	{
		return;
	}
	Movement->StopMovementImmediately();
	Movement->Deactivate();
	const FVector Safe = FindSafeGroundLocation(Location);
	SetActorLocation(Safe, false, nullptr, ETeleportType::TeleportPhysics);
	SetActorRotation(FRotator::ZeroRotator);
	LastSafeLocation = Safe;
}

FVector ACheese::FindSafeGroundLocation(const FVector& Desired) const
{
	UWorld* World = GetWorld();
	const float R = Collision->GetScaledSphereRadius();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CheeseGround), false, this);
	if (Carrier)
	{
		Params.AddIgnoredActor(Carrier);
	}

	// Desce até o chão a partir de um pouco acima do ponto desejado.
	FVector Result = Desired;
	FHitResult Hit;
	const FVector Start = Desired + FVector(0.f, 0.f, 60.f);
	const FVector End = Desired - FVector(0.f, 0.f, 3000.f);
	if (World->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeSphere(R), Params) && !Hit.bStartPenetrating)
	{
		Result = Hit.Location + FVector(0.f, 0.f, 2.f);
	}

	// Correção final de penetração (paredes, cantos).
	FVector Adjusted = Result;
	FRotator Rot = FRotator::ZeroRotator;
	if (World->FindTeleportSpot(this, Adjusted, Rot))
	{
		Result = Adjusted;
	}
	return EnsureReachable(Result);
}

FVector ACheese::EnsureReachable(const FVector& P) const
{
	// Em cima dos móveis vale (os ratos escalam). Num vão fechado (teto baixo logo acima: dentro de prateleira,
	// embaixo de armário) e sem caminho a pé até lá, o queijo vai para o ponto alcançável mais perto.
	UWorld* World = GetWorld();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(CheeseReach), false, this);
	FHitResult Up;
	const bool bLowCeiling = World->LineTraceSingleByChannel(Up, P + FVector(0.f, 0.f, 20.f), P + FVector(0.f, 0.f, 170.f), ECC_WorldStatic, Q);
	UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	if (!Nav)
	{
		return P;
	}
	FVector Anchor = FVector::ZeroVector;
	bool bHaveAnchor = false;
	for (const ARatSpawnPoint* S : TActorRange<ARatSpawnPoint>(World))
	{
		Anchor = S->GetActorLocation(); bHaveAnchor = true; break;
	}
	if (!bHaveAnchor)
	{
		return P;
	}
	FNavLocation OnNav;
	const bool bOnNav = Nav->ProjectPointToNavigation(P, OnNav, FVector(90.f, 90.f, 160.f));
	UNavigationPath* Path = Nav->FindPathToLocationSynchronously(World, Anchor, bOnNav ? OnNav.Location : P);
	const bool bReach = bOnNav && Path && Path->IsValid() && !Path->IsPartial();
	// Teto bem baixo (embaixo da pia/fogão/armário): a malha de navegação entra no vão, mas o rato não cabe.
	// Fechado dentro de um móvel (colisão por triângulos: de dentro, os traços não acertam nada): vindo de fora,
	// do lado do meio da sala, um rato bate numa parede antes de chegar ao queijo -> leva para fora dessa face
	{
		const FVector ToMid = FVector(-P.X, -P.Y, 0.f).GetSafeNormal();
		if (!ToMid.IsNearlyZero())
		{
			const FVector Outer = P + ToMid * 600.f + FVector(0.f, 0.f, 40.f);
			FHitResult Wall;
			if (World->SweepSingleByChannel(Wall, Outer, P + FVector(0.f, 0.f, 40.f), FQuat::Identity, ECC_WorldStatic,
				FCollisionShape::MakeCapsule(26.f, 30.f), Q) && !Wall.bStartPenetrating && Wall.Distance < 560.f)
			{
				FVector Out = Wall.Location + ToMid * 50.f;
				FNavLocation OutNav;
				if (Nav->ProjectPointToNavigation(Out, OutNav, FVector(150.f, 150.f, 200.f)))
				{
					Out = OutNav.Location;
				}
				FHitResult Floor;
				if (World->LineTraceSingleByChannel(Floor, Out + FVector(0.f, 0.f, 80.f), Out - FVector(0.f, 0.f, 300.f), ECC_WorldStatic, Q))
				{
					Out = Floor.ImpactPoint + FVector(0.f, 0.f, Collision->GetScaledSphereRadius() + 2.f);
				}
				UE_LOG(LogRatucho, Display, TEXT("[Cheese] fechado dentro de móvel em %s; levado para fora em %s"), *P.ToCompactString(), *Out.ToCompactString());
				return Out;
			}
		}
	}
	bool bTooLow = bLowCeiling && Up.ImpactPoint.Z - P.Z < 110.f;
	// dentro do volume de um móvel o traço de baixo para cima não acerta nada: confere de cima para baixo
	// (um "telhado" logo acima) e se um rato caberia ali
	FHitResult Roof;
	if (World->LineTraceSingleByChannel(Roof, P + FVector(0.f, 0.f, 1500.f), P + FVector(0.f, 0.f, 15.f), ECC_WorldStatic, Q)
		&& Roof.ImpactPoint.Z - P.Z > 15.f && Roof.ImpactPoint.Z - P.Z < 250.f)
	{
		bTooLow = true;
	}
	if (World->OverlapBlockingTestByChannel(P + FVector(0.f, 0.f, 45.f), FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeCapsule(26.f, 30.f), Q))
	{
		bTooLow = true;
	}
	if (!bTooLow && (bReach || !bLowCeiling))
	{
		return P;
	}
	// procura o chão aberto mais perto (andável e com espaço livre acima) em anéis em volta
	for (float Rad = 120.f; Rad <= 1200.f; Rad += 120.f)
	{
		for (int32 A = 0; A < 16; ++A)
		{
			const FVector Dir(FMath::Cos(A * PI / 8.f), FMath::Sin(A * PI / 8.f), 0.f);
			FNavLocation Cand;
			if (!Nav->ProjectPointToNavigation(P + Dir * Rad, Cand, FVector(60.f, 60.f, 200.f)))
			{
				continue;
			}
			FHitResult Above;
			if (World->LineTraceSingleByChannel(Above, Cand.Location + FVector(0.f, 0.f, 20.f), Cand.Location + FVector(0.f, 0.f, 260.f), ECC_WorldStatic, Q))
			{
				continue;
			}
			UNavigationPath* CandPath = Nav->FindPathToLocationSynchronously(World, Anchor, Cand.Location);
			if (!CandPath || !CandPath->IsValid() || CandPath->IsPartial())
			{
				continue;
			}
			const FVector Out = Cand.Location + FVector(0.f, 0.f, Collision->GetScaledSphereRadius() + 2.f);
			UE_LOG(LogRatucho, Display, TEXT("[Cheese] embaixo de móvel em %s; levado para o chão aberto em %s"), *P.ToCompactString(), *Out.ToCompactString());
			return Out;
		}
	}
	FVector Out = LastSafeLocation.IsNearlyZero() ? Anchor : LastSafeLocation;
	if (Path && Path->PathPoints.Num() > 0)
	{
		Out = Path->PathPoints.Last();   // ponta do caminho a pé mais perto do vão
	}
	FHitResult Down;
	if (World->LineTraceSingleByChannel(Down, Out + FVector(0.f, 0.f, 60.f), Out - FVector(0.f, 0.f, 300.f), ECC_WorldStatic, Q))
	{
		Out = Down.ImpactPoint + FVector(0.f, 0.f, Collision->GetScaledSphereRadius() + 2.f);
	}
	UE_LOG(LogRatucho, Display, TEXT("[Cheese] caiu num vão sem acesso em %s; levado para %s"), *P.ToCompactString(), *Out.ToCompactString());
	return Out;
}

void ACheese::HandleProjectileStop(const FHitResult& ImpactResult)
{
	// Aterrissou depois do lançamento: fica exatamente ali, apoiado no chão.
	PlaceOnGround(GetActorLocation());
}

void ACheese::ApplyCarriedState(bool bCarried)
{
	Collision->SetCollisionEnabled(bCarried ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
	VisualRoot->SetRelativeScale3D(bCarried ? FVector(0.38f) : FVector(1.f));
	Glow->SetIntensity(bCarried ? 900.f : 1800.f);
	// facho: largo e alto no chão; fino quando alguém carrega (dá para seguir o portador pela cozinha)
	const float BeamH = bCarried ? 1100.f : 1600.f;
	const float BeamR = bCarried ? 0.22f : 0.6f;
	Beam->SetWorldScale3D(FVector(BeamR, BeamR, BeamH / 100.f));
	Beam->SetRelativeLocation(FVector(0.f, 0.f, BeamH * 0.5f - 20.f));
	Beam->SetWorldRotation(FRotator::ZeroRotator);
	if (UMaterialInstanceDynamic* MID = Beam->CreateAndSetMaterialInstanceDynamic(0))
	{
		MID->SetScalarParameterValue(TEXT("Intensity"), bCarried ? 4.5f : 10.0f);
		MID->SetVectorParameterValue(TEXT("Color"), bCarried ? FLinearColor(1.f, 0.5f, 0.05f) : FLinearColor(1.f, 0.62f, 0.05f));
	}
}

void ACheese::TickCosmeticTrail(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const FVector Loc = Mesh ? Mesh->Bounds.Origin : GetActorLocation();
	TrailTimer += DeltaSeconds;
	const bool bCarried = !IsFree();
	const float Speed = DeltaSeconds > 0.f ? FVector::Dist(Loc, LastTrailLoc) / DeltaSeconds : 0.f;
	LastTrailLoc = Loc;
	// livre: faíscas subindo devagar em volta; carregado/voando: rastro de migalhas brilhantes atrás
	const bool bMoving = Speed > 60.f && Speed < 5000.f;
	const float Interval = bMoving ? 0.045f : (bCarried ? 0.18f : 0.12f);
	if (TrailTimer < Interval)
	{
		return;
	}
	TrailTimer = 0.f;
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	const FVector Jit = FMath::VRand() * (bCarried ? 8.f : 26.f);
	if (ARatImpactFX* S = GetWorld()->SpawnActor<ARatImpactFX>(Loc + Jit, FRotator::ZeroRotator, P))
	{
		S->Init(FMath::RandBool() ? FLinearColor(1.f, 0.78f, 0.15f) : FLinearColor(1.f, 0.95f, 0.55f), FMath::FRandRange(0.06f, 0.11f));
		const FVector Vel = bMoving ? FVector(FMath::FRandRange(-20.f, 20.f), FMath::FRandRange(-20.f, 20.f), FMath::FRandRange(10.f, 50.f))
		                            : FVector(FMath::FRandRange(-12.f, 12.f), FMath::FRandRange(-12.f, 12.f), FMath::FRandRange(40.f, 90.f));
		S->MakeSpark(Vel, bMoving ? 0.9f : 1.2f, bMoving ? 60.f : -20.f);
	}
}

void ACheese::OnRep_Carrier(ARatCharacter* OldCarrier)
{
	ApplyCarriedState(Carrier != nullptr);
	if (OldCarrier)
	{
		OldCarrier->OnCheeseCarryChanged(false);
	}
	if (Carrier)
	{
		Carrier->OnCheeseCarryChanged(true);
	}
}

void ACheese::ServerTickAutoPickup()
{
	if (!IsFree() || Movement->IsActive())
	{
		return;
	}
	ARatCharacter* Best = nullptr;
	float BestDist = BotAutoPickupRange;
	for (ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (Rat && Rat->IsBotControlled() && !Rat->IsDead())
		{
			const float D = FVector::Dist(Rat->GetActorLocation(), GetActorLocation());
			if (D < BestDist)
			{
				BestDist = D;
				Best = Rat;
			}
		}
	}
	if (Best)
	{
		TryPickup(Best, false);
	}
}

void ACheese::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		ServerTickAutoPickup();

		// Segurança: se cair para fora do mundo, volta ao último ponto seguro.
		if (IsFree() && GetActorLocation().Z < OutOfWorldZ)
		{
			UE_LOG(LogRatucho, Warning, TEXT("Queijo saiu do mundo; restaurando último ponto seguro."));
			PlaceOnGround(LastSafeLocation);
		}
		else if (IsFree() && !Movement->IsActive())
		{
			LastSafeLocation = GetActorLocation();
		}
	}

	// Cosmético: gira e flutua quando livre.
	BobTime += DeltaSeconds;
	TickCosmeticTrail(DeltaSeconds);
	Beam->SetWorldRotation(FRotator::ZeroRotator);
	// quem carrega não vê o próprio facho (ficaria na frente da câmera); os outros veem
	// (HiddenInGame: a visibilidade do rato é propagada aos anexos e reativaria o facho a cada quadro)
	Beam->SetHiddenInGame(Carrier && Carrier->IsLocallyControlled());
	if (IsFree())
	{
		VisualRoot->SetRelativeLocation(FVector(0.f, 0.f, 8.f + FMath::Sin(BobTime * 3.f) * 6.f));
		VisualRoot->AddLocalRotation(FRotator(0.f, 90.f * DeltaSeconds, 0.f));
	}
	else
	{
		VisualRoot->SetRelativeLocation(FVector::ZeroVector);
	}
}
