#include "Gameplay/RatVehicle.h"

#include "Characters/RatCharacter.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Game/RatuchoGameState.h"
#include "Net/UnrealNetwork.h"
#include "RatuchoLog.h"
#include "UI/RatSfx.h"

#define LOCTEXT_NAMESPACE "RatuchoVehicle"

namespace
{
	constexpr float Gravity = 2400.f;
	constexpr float RespawnSeconds = 20.f;
}

const FRatVehicleSpec& ARatVehicle::Spec(ERatVehicleType Type)
{
	// Tamanho de brinquedo do rato (rato = 72 cm): patinete com o guidão no ombro, rato dentro do pote/da lata.
	//  malha                                                                                   nome                    vel.    acel.   curva  ader. vida   atrop. caixa (meia)              pés    x      escala giro
	static const FRatVehicleSpec Specs[] = {
		{ TEXT("/Game/Ratucho/Assets/Ratazana/Vehicles/SM_Veh_Skate.SM_Veh_Skate"),           TEXT("Skate"),               1450.f, 950.f,  120.f, 0.35f,  60.f, 22.f, FVector(62.f, 24.f, 16.f),  32.f,   0.f, false, false, 0.59f,   0.f },
		{ TEXT("/Game/Ratucho/Assets/Ratazana/Vehicles/SM_Veh_Scooter.SM_Veh_Scooter"),       TEXT("Patinete"),            1200.f, 1150.f, 165.f, 0.8f,   80.f, 28.f, FVector(62.f, 22.f, 16.f),  20.f, -18.f, false, true,  0.54f,   0.f },
		{ TEXT("/Game/Ratucho/Assets/Ratazana/Vehicles/SM_Veh_YogurtCart.SM_Veh_YogurtCart"), TEXT("Carrinho de Iogurte"),  950.f, 720.f,  100.f, 0.9f,  170.f, 45.f, FVector(58.f, 44.f, 30.f),  22.f,  24.f, false, false, 0.63f, 180.f },
		{ TEXT("/Game/Ratucho/Assets/Ratazana/Vehicles/SM_Veh_CanCar.SM_Veh_CanCar"),         TEXT("Lata Turbo"),          1080.f, 820.f,  105.f, 0.85f, 220.f, 60.f, FVector(96.f, 58.f, 48.f),  30.f, -52.f, false, true,  0.95f,   0.f },
	};
	return Specs[FMath::Clamp(static_cast<int32>(Type), 0, 3)];
}

ARatVehicle::ARatVehicle()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(60.f);

	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	RootComponent = Box;
	Box->SetBoxExtent(FVector(100.f, 40.f, 25.f));
	Box->SetCollisionObjectType(ECC_WorldDynamic);
	Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Box->SetCollisionResponseToAllChannels(ECR_Block);
	Box->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Box->SetCanEverAffectNavigation(false);

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Box);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);

	Seat = CreateDefaultSubobject<USceneComponent>(TEXT("Seat"));
	Seat->SetupAttachment(Box);
}

void ARatVehicle::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARatVehicle, Type);
	DOREPLIFETIME(ARatVehicle, Driver);
	DOREPLIFETIME(ARatVehicle, Health);
	DOREPLIFETIME(ARatVehicle, Speed);
	DOREPLIFETIME(ARatVehicle, bBroken);
	DOREPLIFETIME(ARatVehicle, BoostUntil);
	DOREPLIFETIME(ARatVehicle, BoostReadyAt);
	DOREPLIFETIME(ARatVehicle, bDrifting);
}

FText ARatVehicle::GetDisplayName() const
{
	return FText::FromString(GetSpec().Name);
}

float ARatVehicle::GetBoostFrac() const
{
	if (!GetSpec().bHasBoost)
	{
		return 0.f;
	}
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	const double Now = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
	return BoostReadyAt <= Now ? 1.f : 1.f - static_cast<float>((BoostReadyAt - Now) / 6.0);
}

void ARatVehicle::InitVehicle(ERatVehicleType InType, const FTransform& Home)
{
	Type = InType;
	ApplyTypeVisual();
	// procura uma vaga livre perto do ponto pedido (nada encostado na caixa)
	const FRatVehicleSpec& S = GetSpec();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RatVehPark), false, this);
	const FCollisionShape Shape = FCollisionShape::MakeBox(S.BoxExtent + FVector(15.f, 15.f, -4.f));
	FTransform Best = Home;
	bool bFound = false;
	for (float R = 0.f; R <= 900.f && !bFound; R += 150.f)
	{
		for (int32 k = 0; k < (R == 0.f ? 1 : 12) && !bFound; ++k)
		{
			const float A = k * PI / 6.f;
			const FVector P = Home.GetLocation() + FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 4.f);
			FHitResult Floor;
			const bool bFloor = GetWorld()->LineTraceSingleByChannel(Floor, P, P - FVector(0.f, 0.f, S.BoxExtent.Z + 60.f), ECC_WorldStatic, Q)
				&& Floor.ImpactNormal.Z > 0.7f;
			const bool bReach = R == 0.f || !GetWorld()->LineTraceTestByChannel(Home.GetLocation(), P, ECC_WorldStatic, Q); // sem parede no meio
			if (bFloor && bReach && !GetWorld()->OverlapBlockingTestByChannel(P, Home.GetRotation(), ECC_WorldDynamic, Shape, Q))
			{
				Best.SetLocation(P);
				bFound = true;
			}
		}
	}
	HomeTransform = Best;
	ResetToHome();
}

void ARatVehicle::ApplyTypeVisual()
{
	const FRatVehicleSpec& S = GetSpec();
	Box->SetBoxExtent(S.BoxExtent);
	if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, S.Mesh))
	{
		Body->SetStaticMesh(M);
	}
	Body->SetRelativeLocation(FVector(0.f, 0.f, -S.BoxExtent.Z));
	Body->SetRelativeScale3D(FVector(S.MeshScale));
	Seat->SetRelativeLocation(FVector(S.SeatX, 0.f, -S.BoxExtent.Z + S.SeatZ));
}

void ARatVehicle::OnRep_Type()
{
	ApplyTypeVisual();
}

void ARatVehicle::ResetToHome()
{
	if (!HasAuthority())
	{
		return;
	}
	if (Driver)
	{
		ServerExit(false);
	}
	Health = GetSpec().MaxHealth;
	Speed = 0.f; VelZ = 0.f; LateralVel = FVector::ZeroVector;
	bBroken = false;
	OnRep_Broken();
	SetActorTransform(HomeTransform, false, nullptr, ETeleportType::TeleportPhysics);
}

// ============================================================================ entrar / sair

bool ARatVehicle::CanEnter(const ARatCharacter* Rat) const
{
	return Rat && !Rat->IsDead() && !Driver && !bBroken && !Rat->GetDrivenVehicle()
		&& FVector::Dist(Rat->GetActorLocation(), GetActorLocation()) < FMath::Max(GetSpec().BoxExtent.X, GetSpec().BoxExtent.Y) + 160.f;
}

void ARatVehicle::ServerEnter(ARatCharacter* Rat)
{
	if (!HasAuthority() || !CanEnter(Rat))
	{
		return;
	}
	Driver = Rat;
	LastDriver = Rat;
	DriveInput = FVector2D::ZeroVector;
	bBoostHeld = false;
	Box->IgnoreActorWhenMoving(Rat, true);
	// parado: vira para onde o jogador está olhando (o W anda para a frente da tela, não "para trás" do skate)
	if (FMath::Abs(Speed) < 150.f)
	{
		const float LookYaw = Rat->GetBaseAimRotation().Yaw;
		SetActorRotation(FRotator(0.f, LookYaw, 0.f), ETeleportType::TeleportPhysics);
		Speed = 0.f;
	}
	Rat->SetDrivenVehicle(this);
	AttachDriverLocal();
	{
		const FVector L = GetActorLocation();
		RatSfx::PlayCue(this, ERatSfx::VehicleEnter, &L);   // servidor/host (os clientes tocam no OnRep_Driver)
	}
	UE_LOG(LogRatucho, Display, TEXT("[Veh] %s entrou no %s"), *Rat->GetDisplayName(), GetSpec().Name);
}

void ARatVehicle::AttachDriverLocal()
{
	if (Driver)
	{
		const float HH = Driver->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		Driver->AttachToComponent(Seat, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Driver->SetActorRelativeLocation(FVector(0.f, 0.f, HH));
		Driver->SetActorRelativeRotation(FRotator::ZeroRotator);
	}
}

void ARatVehicle::OnRep_Driver()
{
	if (Driver)
	{
		const FVector L = GetActorLocation();
		RatSfx::PlayCue(this, ERatSfx::VehicleEnter, &L);
		Box->IgnoreActorWhenMoving(Driver, true);
		AttachDriverLocal();
	}
}

void ARatVehicle::ServerExit(bool bEjected)
{
	if (!HasAuthority() || !Driver)
	{
		return;
	}
	ARatCharacter* Rat = Driver;
	Driver = nullptr;
	DriveInput = FVector2D::ZeroVector;
	bDriftHeld = false;
	bBoostHeld = false;
	Box->IgnoreActorWhenMoving(Rat, false);
	Rat->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	// desce ao lado do veículo (lado esquerdo, depois o direito, depois em cima)
	const FRatVehicleSpec& S = GetSpec();
	const float HH = Rat->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float R = Rat->GetCapsuleComponent()->GetScaledCapsuleRadius();
	FVector Out = GetActorLocation() + FVector(0.f, 0.f, HH - S.BoxExtent.Z + 10.f);
	for (const FVector& Dir : { -GetActorRightVector(), GetActorRightVector(), -GetActorForwardVector(), GetActorForwardVector() })
	{
		const FVector P = GetActorLocation() + Dir * (S.BoxExtent.Y + R + 40.f) + FVector(0.f, 0.f, HH - S.BoxExtent.Z + 10.f);
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RatVehExit), false, this);
		Q.AddIgnoredActor(Rat);
		if (!GetWorld()->OverlapBlockingTestByChannel(P, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R, HH), Q))
		{
			Out = P;
			break;
		}
	}
	Rat->SetActorLocation(Out, false, nullptr, ETeleportType::TeleportPhysics);
	Rat->SetActorRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
	Rat->SetDrivenVehicle(nullptr);
	if (bEjected)
	{
		Rat->LaunchCharacter(GetActorForwardVector() * Speed * 0.5f + FVector(0.f, 0.f, 650.f), true, true);
	}
	UE_LOG(LogRatucho, Display, TEXT("[Veh] %s saiu do %s%s"), *Rat->GetDisplayName(), S.Name, bEjected ? TEXT(" (arremessado)") : TEXT(""));
}

void ARatVehicle::ServerJump()
{
	if (HasAuthority() && GetSpec().bCanJump && bGrounded && !bBroken)
	{
		VelZ = 820.f;
		bGrounded = false;
		VisualBump = 1.f;
	}
}

// ============================================================================ dano

float ARatVehicle::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (!HasAuthority() || bBroken || DamageAmount <= 0.f)
	{
		return 0.f;
	}
	if (Driver && EventInstigator && EventInstigator == Driver->GetController())
	{
		return 0.f; // o próprio motorista não quebra o carro
	}
	Health = FMath::Max(0.f, Health - DamageAmount);
	VisualBump = FMath::Max(VisualBump, 0.5f);
	if (Health <= 0.f)
	{
		Break();
	}
	return DamageAmount;
}

void ARatVehicle::Break()
{
	if (Driver)
	{
		ServerExit(true);
	}
	bBroken = true;
	OnRep_Broken();
	MulticastCrash(GetActorLocation(), 1.f);
	RespawnAt = GetWorld()->GetTimeSeconds() + RespawnSeconds;
	UE_LOG(LogRatucho, Display, TEXT("[Veh] %s quebrou; volta em %.0f s"), GetSpec().Name, RespawnSeconds);
}

void ARatVehicle::OnRep_Broken()
{
	SetActorHiddenInGame(bBroken);
	SetActorEnableCollision(!bBroken);
}

void ARatVehicle::MulticastCrash_Implementation(FVector_NetQuantize At, float Strength)
{
	VisualBump = FMath::Max(VisualBump, Strength);
	const FVector L = At;
	RatSfx::PlayCue(this, ERatSfx::VehicleCrash, &L, 1.f, FMath::Clamp(Strength, 0.4f, 1.f));
}

// ============================================================================ física de arcade

void ARatVehicle::Simulate(float Dt)
{
	const FRatVehicleSpec& S = GetSpec();
	const double Now = GetWorld()->GetTimeSeconds();
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	const double SNow = GS ? GS->GetServerWorldTimeSeconds() : Now;
	const bool bCanDrive = Driver && !Driver->IsDead() && (!GS || GS->Phase != ERatMatchPhase::Ended);
	const float Throttle = bCanDrive ? DriveInput.Y : 0.f;
	const float Steer = bCanDrive ? DriveInput.X : 0.f;

	// turbo (patinete e lata): Shift, 1,5 s, recarrega em 6 s
	if (bCanDrive && S.bHasBoost && bBoostHeld && SNow >= BoostReadyAt)
	{
		BoostUntil = SNow + 1.5;
		BoostReadyAt = SNow + 6.0;
		VisualBump = 0.6f;
	}
	const bool bBoost = SNow < BoostUntil;
	const float CarryMul = (Driver && Driver->IsCarryingCheese()) ? 0.85f : 1.f; // portador do queijo é mais lento
	const float Max = S.MaxSpeed * CarryMul * (bBoost ? 1.4f : 1.f);

	if (bGrounded)
	{
		if (Throttle > 0.05f)
		{
			Speed += S.Accel * Throttle * (Speed < 0.f ? 2.2f : 1.f) * (bBoost ? 1.8f : 1.f) * Dt;
		}
		else if (Throttle < -0.05f)
		{
			Speed += S.Accel * Throttle * (Speed > 0.f ? 2.2f : 0.7f) * Dt;
		}
		else
		{
			const float Drag = (Type == ERatVehicleType::Skate ? 260.f : 520.f) * Dt;
			Speed = FMath::Abs(Speed) <= Drag ? 0.f : Speed - FMath::Sign(Speed) * Drag;
		}
		Speed = FMath::Clamp(Speed, -Max * 0.4f, Max);
	}

	// volante: vira mais conforme a velocidade; de ré inverte. Velocidade antiga vira deslize lateral (derrapagem).
	// Espaço segurado = freio de mão: a traseira solta, vira bem mais e a velocidade vira derrapagem de lado
	const bool bDrift = bCanDrive && bDriftHeld && bGrounded && FMath::Abs(Speed) > 250.f;
	bDrifting = bDrift && FMath::Abs(Steer) > 0.2f;
	const FVector OldVel = GetActorForwardVector() * Speed + LateralVel;
	const float TurnFactor = FMath::Clamp(FMath::Abs(Speed) / 380.f, 0.f, 1.f) * (bGrounded ? 1.f : 0.35f) * (bDrift ? 1.75f : 1.f);
	float Yaw = GetActorRotation().Yaw + Steer * S.TurnRate * TurnFactor * FMath::Sign(Speed == 0.f ? 1.f : Speed) * Dt;
	const FVector F = FRotator(0.f, Yaw, 0.f).Vector();
	if (bGrounded)
	{
		const float Grip = bDrift ? 0.08f : S.Grip;
		Speed = FVector::DotProduct(OldVel, F);
		LateralVel = (OldVel - F * Speed) * FMath::Exp(-Grip * 9.f * Dt);
		if (bDrift)
		{
			Speed *= FMath::Exp(-0.35f * Dt); // derrapar gasta um pouco de velocidade
			VisualBump = FMath::Max(VisualBump, 0.12f);
		}
	}
	SetActorRotation(FRotator(0.f, Yaw, 0.f));

	// chão: gruda (rampas e degraus baixos) ou cai
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RatVehGround), false, this);
	if (Driver) { Q.AddIgnoredActor(Driver); }
	FVector Loc = GetActorLocation();
	FHitResult Ground;
	const bool bHitGround = GetWorld()->LineTraceSingleByChannel(Ground, Loc, Loc - FVector(0.f, 0.f, S.BoxExtent.Z + 45.f), ECC_WorldStatic, Q);
	if (bHitGround && VelZ <= 0.f && Ground.ImpactNormal.Z > 0.6f)
	{
		bGrounded = true;
		VelZ = 0.f;
		Loc.Z = Ground.ImpactPoint.Z + S.BoxExtent.Z + 1.f;
		SetActorLocation(Loc, false, nullptr, ETeleportType::None);
	}
	else
	{
		bGrounded = false;
		VelZ -= Gravity * Dt;
	}

	// anda varrendo a caixa: ratos são atropelados, paredes freiam e fazem deslizar
	FVector Delta = (F * Speed + LateralVel) * Dt + FVector(0.f, 0.f, VelZ * Dt);
	for (int32 Iter = 0; Iter < 5 && !Delta.IsNearlyZero(0.1f); ++Iter)
	{
		FHitResult Hit;
		AddActorWorldOffset(Delta, true, &Hit);
		if (!Hit.bBlockingHit)
		{
			break;
		}
		if (UE_LOG_ACTIVE(LogRatucho, Verbose) && Now - LastHitLog > 0.5)
		{
			LastHitLog = Now;
			UE_LOG(LogRatucho, Verbose, TEXT("[VehHit] %s bateu em %s/%s pen=%d n=%s t=%.2f"), S.Name, *GetNameSafe(Hit.GetActor()), *GetNameSafe(Hit.GetComponent()),
				Hit.bStartPenetrating ? 1 : 0, *Hit.Normal.ToCompactString(), Hit.Time);
		}
		if (Hit.bStartPenetrating)
		{
			// começou encostado/dentro de algo (estacionou colado num móvel): empurra para fora e tenta de novo
			const FVector Push = Hit.Normal.GetSafeNormal2D().IsNearlyZero() ? FVector(0.f, 0.f, Hit.Normal.Z > 0.f ? 1.f : 0.f) : Hit.Normal.GetSafeNormal2D();
			AddActorWorldOffset(Push * (Hit.PenetrationDepth + 2.f), false);
			if (Push.IsNearlyZero())
			{
				break; // preso embaixo de algo: não "teleporta" para cima do móvel
			}
			continue;
		}
		ARatCharacter* Rat = Cast<ARatCharacter>(Hit.GetActor());
		if (Rat && Rat != Driver)
		{
			if (FMath::Abs(Speed) > 320.f && Now - LastRamTime > 0.25)
			{
				LastRamTime = Now;
				const float Frac = FMath::Clamp(FMath::Abs(Speed) / S.MaxSpeed, 0.f, 1.f);
				AController* Inst = Driver ? Driver->GetController() : nullptr;
				Rat->TakeDamage(S.RamDamage * Frac, FDamageEvent(), Inst, this);
				Rat->LaunchCharacter(F * FMath::Sign(Speed) * (450.f + 500.f * Frac) + FVector(0.f, 0.f, 380.f + 300.f * Frac), true, true);
				MulticastCrash(Hit.ImpactPoint, 0.6f);
				UE_LOG(LogRatucho, Display, TEXT("[Veh] %s atropelou %s"), S.Name, *Rat->GetDisplayName());
				Speed *= 0.82f;
			}
			else
			{
				Speed *= 0.5f; // devagar: só empurra
			}
			Delta *= (1.f - Hit.Time);
			Box->IgnoreActorWhenMoving(Rat, true); // atravessa o rato arremessado neste quadro
			AddActorWorldOffset(Delta, true, &Hit);
			Box->IgnoreActorWhenMoving(Rat, false);
			break;
		}
		if (Hit.Normal.Z > 0.6f)
		{
			// raspou no chão (emenda de piso, rampa): sobe um pouquinho e continua
			AddActorWorldOffset(FVector(0.f, 0.f, 4.f), false);
			Delta = FVector(Delta.X, Delta.Y, FMath::Max(0.f, Delta.Z)) * (1.f - Hit.Time);
			continue;
		}

		const FVector N = Hit.Normal.GetSafeNormal2D();
		if (N.IsNearlyZero())
		{
			// bateu no teto/embaixo de algo: zera a vertical e segue
			VelZ = FMath::Min(VelZ, 0.f);
			Delta = FVector(Delta.X, Delta.Y, 0.f) * (1.f - Hit.Time);
			continue;
		}
		const FVector HVel = F * Speed + LateralVel;
		const float Impact = -FVector::DotProduct(HVel, N);
		if (Impact > 900.f)
		{
			// batida forte: o carro se machuca um pouco
			TakeDamage((Impact - 900.f) * 0.02f, FDamageEvent(), nullptr, nullptr);
			MulticastCrash(Hit.ImpactPoint, FMath::Clamp(Impact / 1500.f, 0.3f, 1.f));
		}
		const FVector NewVel = HVel + N * FMath::Max(0.f, Impact) * 1.25f; // perde a velocidade contra a parede e quica de leve
		Speed = FVector::DotProduct(NewVel, F) * 0.9f;
		LateralVel = NewVel - F * FVector::DotProduct(NewVel, F);
		Delta = FVector::VectorPlaneProject(Delta * (1.f - Hit.Time), N);
	}
}

void ARatVehicle::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Min(DeltaSeconds, 0.05f);
	if (HasAuthority())
	{
		if (bBroken)
		{
			if (GetWorld()->GetTimeSeconds() >= RespawnAt)
			{
				ResetToHome();
			}
		}
		else
		{
			if (Driver && !IsValid(Driver))
			{
				Driver = nullptr; // o rato foi destruído (nova rodada)
			}
			if (Driver && Driver->IsDead())
			{
				ServerExit(false);
			}
			Simulate(Dt);
		}
	}

	// som em todas as máquinas: motorzinho "putt-putt" mais rápido e agudo com a velocidade; chiado na derrapagem
	if (Driver && !bBroken)
	{
		const float SpeedFrac = FMath::Clamp(FMath::Abs(Speed) / FMath::Max(1.f, GetSpec().MaxSpeed), 0.f, 1.4f);
		EngineTimer -= Dt;
		if (EngineTimer <= 0.f)
		{
			EngineTimer = FMath::Lerp(0.2f, 0.06f, FMath::Min(1.f, SpeedFrac));
			const FVector L = GetActorLocation();
			const float TypePitch = Type == ERatVehicleType::CanCar ? 0.75f : (Type == ERatVehicleType::YogurtCart ? 0.85f : 1.1f);
			RatSfx::PlayCue(this, ERatSfx::VehicleEngine, &L, TypePitch * (0.8f + 0.8f * SpeedFrac), 0.8f + 0.4f * SpeedFrac);
		}
		SkidTimer -= Dt;
		if (bDrifting && SkidTimer <= 0.f)
		{
			SkidTimer = 0.22f;
			const FVector L = GetActorLocation();
			RatSfx::PlayCue(this, ERatSfx::VehicleSkid, &L, FMath::FRandRange(0.95f, 1.08f));
		}
	}
	// visual em todas as máquinas: inclina na curva, chacoalha em batidas e no pulo
	const float YawRate = Dt > 0.f ? FRotator::NormalizeAxis(GetActorRotation().Yaw - LastLoc.Z) / Dt : 0.f; // LastLoc.Z guarda o yaw anterior
	LastLoc.Z = GetActorRotation().Yaw;
	const float Lean = FMath::Clamp(-YawRate * Speed / 1800.f * 0.12f, -12.f, 12.f) * (Type == ERatVehicleType::YogurtCart || Type == ERatVehicleType::CanCar ? 0.5f : 1.f);
	VisualRoll = FMath::FInterpTo(VisualRoll, Lean, Dt, 8.f);
	VisualBump = FMath::Max(0.f, VisualBump - Dt * 3.f);
	const float Shake = VisualBump * FMath::Sin(GetWorld()->GetTimeSeconds() * 40.f) * 3.f;
	const float Rumble = FMath::Abs(Speed) > 50.f ? FMath::Sin(GetWorld()->GetTimeSeconds() * 30.f) * 0.6f * FMath::Clamp(FMath::Abs(Speed) / 1200.f, 0.f, 1.f) : 0.f;
	const FRatVehicleSpec& S = GetSpec();
	Body->SetRelativeLocation(FVector(0.f, 0.f, -S.BoxExtent.Z + Rumble + VisualBump * 4.f));
	Body->SetRelativeRotation(FRotator(-Speed / FMath::Max(1.f, S.MaxSpeed) * 1.5f + Shake * 0.5f, S.MeshYaw, VisualRoll + Shake));
}

#undef LOCTEXT_NAMESPACE
