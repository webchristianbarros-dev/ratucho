#include "Characters/RatMovementComponent.h"
#include "Engine/OverlapResult.h"

#include "Components/CapsuleComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "World/ClimbVolume.h"

// ============================================================================
// Saved move / prediction data
// ============================================================================

class FSavedMove_Rat : public FSavedMove_Character
{
public:
	typedef FSavedMove_Character Super;

	uint8 bSavedWantsToSprint : 1 = 0;

	virtual void Clear() override
	{
		Super::Clear();
		bSavedWantsToSprint = 0;
	}

	virtual uint8 GetCompressedFlags() const override
	{
		uint8 Result = Super::GetCompressedFlags();
		if (bSavedWantsToSprint)
		{
			Result |= FLAG_Custom_0;
		}
		return Result;
	}

	virtual bool CanCombineWith(const FSavedMovePtr& NewMove, ACharacter* InCharacter, float MaxDelta) const override
	{
		const FSavedMove_Rat* Other = static_cast<const FSavedMove_Rat*>(NewMove.Get());
		if (bSavedWantsToSprint != Other->bSavedWantsToSprint)
		{
			return false;
		}
		return Super::CanCombineWith(NewMove, InCharacter, MaxDelta);
	}

	virtual void SetMoveFor(ACharacter* C, float InDeltaTime, FVector const& NewAccel, FNetworkPredictionData_Client_Character& ClientData) override
	{
		Super::SetMoveFor(C, InDeltaTime, NewAccel, ClientData);
		if (const URatMovementComponent* Move = Cast<URatMovementComponent>(C->GetCharacterMovement()))
		{
			bSavedWantsToSprint = Move->bWantsToSprint;
		}
	}

	virtual void PrepMoveFor(ACharacter* C) override
	{
		Super::PrepMoveFor(C);
		if (URatMovementComponent* Move = Cast<URatMovementComponent>(C->GetCharacterMovement()))
		{
			Move->bWantsToSprint = bSavedWantsToSprint;
		}
	}
};

class FNetworkPredictionData_Client_Rat : public FNetworkPredictionData_Client_Character
{
public:
	explicit FNetworkPredictionData_Client_Rat(const UCharacterMovementComponent& ClientMovement)
		: FNetworkPredictionData_Client_Character(ClientMovement)
	{
	}

	virtual FSavedMovePtr AllocateNewMove() override
	{
		return FSavedMovePtr(new FSavedMove_Rat());
	}
};

// ============================================================================
// URatMovementComponent
// ============================================================================

URatMovementComponent::URatMovementComponent()
{
	bWantsToSprint = false;

	// Valores iniciais de protótipo (ver docs/BALANCE.md). Tudo editável no Blueprint.
	MaxWalkSpeed = 440.f;
	MaxAcceleration = 2600.f;
	BrakingDecelerationWalking = 2600.f;
	GroundFriction = 8.f;
	BrakingFrictionFactor = 1.f;
	JumpZVelocity = 640.f;
	AirControl = 0.45f;
	GravityScale = 1.6f;
	MaxStepHeight = 40.f;
	SetWalkableFloorAngle(50.f);
	RotationRate = FRotator(0.f, 720.f, 0.f);
	bOrientRotationToMovement = true;
	bUseControllerDesiredRotation = false;
	NavAgentProps.bCanJump = true;
	NavAgentProps.bCanCrouch = false;
	SetIsReplicatedByDefault(true);
}

bool URatMovementComponent::IsSprinting() const
{
	if (!bWantsToSprint || !IsMovingOnGround() || !CharacterOwner)
	{
		return false;
	}
	const FVector Dir = GetInputDirection2D();
	return !Dir.IsNearlyZero() && FVector::DotProduct(Dir, CharacterOwner->GetActorForwardVector()) >= SprintMinForwardDot;
}

bool URatMovementComponent::IsClimbing() const
{
	return MovementMode == MOVE_Custom && (CustomMovementMode == static_cast<uint8>(ERatCustomMovement::Climb)
		|| CustomMovementMode == static_cast<uint8>(ERatCustomMovement::Mantle));
}

float URatMovementComponent::GetMaxSpeed() const
{
	if (IsClimbing())
	{
		return ClimbSpeed;
	}
	if (IsSprinting())
	{
		return SprintSpeed;
	}
	return Super::GetMaxSpeed();
}

float URatMovementComponent::GetMaxAcceleration() const
{
	return IsSprinting() ? SprintAcceleration : Super::GetMaxAcceleration();
}

bool URatMovementComponent::CanAttemptJump() const
{
	return Super::CanAttemptJump() || (IsJumpAllowed() && IsClimbing());
}

bool URatMovementComponent::DoJump(bool bReplayingMoves, float DeltaTime)
{
	if (IsClimbing() && CharacterOwner)
	{
		// Pulo de parede: afasta da superfície e sobe.
		Velocity = LastClimbNormal * WallJumpOutSpeed + FVector::UpVector * WallJumpUpSpeed;
		ClimbCooldown = 0.4f;
		SetMovementMode(MOVE_Falling);
		return true;
	}
	return Super::DoJump(bReplayingMoves, DeltaTime);
}

void URatMovementComponent::UpdateFromCompressedFlags(uint8 Flags)
{
	Super::UpdateFromCompressedFlags(Flags);
	bWantsToSprint = (Flags & FSavedMove_Character::FLAG_Custom_0) != 0;
}

FNetworkPredictionData_Client* URatMovementComponent::GetPredictionData_Client() const
{
	check(PawnOwner != nullptr);
	if (ClientPredictionData == nullptr)
	{
		URatMovementComponent* MutableThis = const_cast<URatMovementComponent*>(this);
		MutableThis->ClientPredictionData = new FNetworkPredictionData_Client_Rat(*this);
		MutableThis->ClientPredictionData->MaxSmoothNetUpdateDist = 92.f;
		MutableThis->ClientPredictionData->NoSmoothNetUpdateDist = 140.f;
	}
	return ClientPredictionData;
}

FVector URatMovementComponent::GetInputDirection2D() const
{
	const float MaxAccel = FMath::Max(Super::GetMaxAcceleration(), 1.f);
	FVector Dir = Acceleration / MaxAccel;
	Dir.Z = 0.f;
	return Dir.GetClampedToMaxSize(1.f);
}

bool URatMovementComponent::IsClimbableHit(const FHitResult& Hit) const
{
	if (!Hit.bBlockingHit)
	{
		return false;
	}
	// Parede quase vertical (não chão nem teto).
	if (FMath::Abs(Hit.ImpactNormal.Z) > ClimbMaxNormalZ)
	{
		return false;
	}
	const AActor* A = Hit.GetActor();
	if (A && (A->IsA<APawn>() || A->ActorHasTag(TEXT("NoClimb"))))
	{
		return false;
	}
	if (const UPrimitiveComponent* C = Hit.GetComponent())
	{
		if (C->ComponentHasTag(TEXT("NoClimb")))
		{
			return false;
		}
	}
	return true;
}

bool URatMovementComponent::IsBroadSurface(const FHitResult& Hit) const
{
	FVector N = Hit.ImpactNormal;
	N.Z = 0.f;
	if (!CharacterOwner || !N.Normalize())
	{
		return false;
	}
	const float HH = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Side = FVector::CrossProduct(N, FVector::UpVector);
	const float Half = ClimbMinSurfaceWidth * 0.5f;
	// sondas um pouco à frente da face, numa grade (5 na largura, 2 alturas): todas têm que achar a mesma parede,
	// na mesma profundidade. Pernas de banqueta/cadeira deixam vãos entre elas e falham aqui.
	const FVector Base = Hit.ImpactPoint + N * (ClimbProbeRadius + 25.f);
	const float Dist = ClimbProbeRadius + 25.f + 35.f;   // aceita porta/gaveta um pouco recuada
	const float RefDepth = FVector::DotProduct(Hit.ImpactPoint, N);
	for (const float Up : { HH * 0.6f, HH * 1.4f })
	{
		for (const float S : { -1.f, -0.5f, 0.f, 0.5f, 1.f })
		{
			FHitResult H;
			if (!TraceWall(Base + Side * (S * Half) + FVector(0.f, 0.f, Up), -N, Dist, H) || !IsClimbableHit(H))
			{
				return false;
			}
			FVector HN = H.ImpactNormal;
			HN.Z = 0.f;
			if (!HN.Normalize() || FVector::DotProduct(HN, N) < 0.6f || FMath::Abs(FVector::DotProduct(H.ImpactPoint, N) - RefDepth) > 30.f)
			{
				return false;
			}
		}
	}
	return true;
}

bool URatMovementComponent::TraceWall(const FVector& From, const FVector& Dir, float Dist, FHitResult& OutHit) const
{
	if (!CharacterOwner || !GetWorld())
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RatClimb), false, CharacterOwner);
	for (AActor* Child : CharacterOwner->Children)
	{
		Params.AddIgnoredActor(Child);
	}
	TArray<AActor*> Attached;
	CharacterOwner->GetAttachedActors(Attached);
	for (AActor* A : Attached)
	{
		Params.AddIgnoredActor(A);   // queijo carregado, etc.
	}
	const FCollisionShape Probe = FCollisionShape::MakeSphere(ClimbProbeRadius);
	return GetWorld()->SweepSingleByChannel(OutHit, From, From + Dir * Dist, FQuat::Identity, ECC_Pawn, Probe, Params);
}

bool URatMovementComponent::FindClimbableWall(FHitResult& OutHit) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const float R = Capsule->GetScaledCapsuleRadius();
	const float HH = Capsule->GetScaledCapsuleHalfHeight();
	const FVector Loc = UpdatedComponent->GetComponentLocation();
	FVector Dir = GetInputDirection2D();
	if (Dir.SizeSquared() < 0.25f)
	{
		return false;
	}
	Dir = Dir.GetSafeNormal();
	// Parede na altura do peito E acima (não é só um degrau/rodapé).
	FHitResult Mid, High;
	const bool bMid = TraceWall(Loc + FVector(0.f, 0.f, HH * 0.15f), Dir, R + ClimbReach, Mid);
	const bool bHigh = TraceWall(Loc + FVector(0.f, 0.f, HH * 0.85f), Dir, R + ClimbReach + 10.f, High);
	static const bool bDebug = FParse::Param(FCommandLine::Get(), TEXT("RatClimbDebug"));
	if (bDebug && GFrameCounter % 15 == 0)
	{
		UE_LOG(LogTemp, Display, TEXT("[ClimbDbg] mid=%d(%s n=%s start=%d) high=%d(%s n=%s) R=%.0f HH=%.0f"),
			bMid, *GetNameSafe(Mid.GetActor()), *Mid.ImpactNormal.ToCompactString(), Mid.bStartPenetrating,
			bHigh, *GetNameSafe(High.GetActor()), *High.ImpactNormal.ToCompactString(), R, HH);
	}
	// A parede na altura da cabeça é o que importa (descarta rodapés e degraus). Embaixo pode haver vão:
	// geladeira e fogão ficam em pezinhos, com a base arredondada.
	if (!bHigh || !IsClimbableHit(High) || !IsBroadSurface(High))
	{
		return false;   // sem parede, ou só uma perna/travessa: passa por baixo sem subir
	}
	if (!bMid || !IsClimbableHit(Mid))
	{
		Mid = High;
	}
	FVector N = Mid.ImpactNormal; N.Z = 0.f;
	if (!N.Normalize() || FVector::DotProduct(Dir, -N) < ClimbEnterInputDot)
	{
		return false;
	}
	OutHit = Mid;
	OutHit.ImpactNormal = N;
	return true;
}

AClimbVolume* URatMovementComponent::FindClimbVolume() const
{
	if (!CharacterOwner || !GetWorld())
	{
		return nullptr;
	}
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FVector Loc = UpdatedComponent->GetComponentLocation();
	const float R = Capsule->GetScaledCapsuleRadius();
	const float HH = Capsule->GetScaledCapsuleHalfHeight();

	for (AClimbVolume* Volume : TActorRange<AClimbVolume>(GetWorld()))
	{
		if (Volume && Volume->ContainsCapsule(Loc, R, HH))
		{
			return Volume;
		}
	}
	return nullptr;
}

bool URatMovementComponent::ShouldEnterClimb(const AClimbVolume* Volume) const
{
	if (!Volume || !(IsMovingOnGround() || IsFalling()))
	{
		return false;
	}
	if (IsFalling() && Velocity.Z > ClimbEnterMaxUpSpeed)
	{
		return false;
	}
	const FVector Dir = GetInputDirection2D();
	if (Dir.SizeSquared() < 0.25f)
	{
		return false;
	}
	// Input empurrando contra a parede (oposto à normal).
	return FVector::DotProduct(Dir.GetSafeNormal(), -Volume->GetSurfaceNormal()) >= ClimbEnterInputDot;
}

void URatMovementComponent::UpdateCharacterStateBeforeMovement(float DeltaSeconds)
{
	Super::UpdateCharacterStateBeforeMovement(DeltaSeconds);

	if (!IsClimbing() && CharacterOwner && CharacterOwner->GetLocalRole() > ROLE_SimulatedProxy)
	{
		ClimbCooldown = FMath::Max(0.f, ClimbCooldown - DeltaSeconds);
		const bool bCanStart = (IsMovingOnGround() || (IsFalling() && Velocity.Z <= ClimbEnterMaxUpSpeed)) && ClimbCooldown <= 0.f;
		static const bool bDebugState = FParse::Param(FCommandLine::Get(), TEXT("RatClimbDebug"));
		if (bDebugState && GFrameCounter % 15 == 0)
		{
			UE_LOG(LogTemp, Display, TEXT("[ClimbDbg] estado modo=%d chao=%d accel=%s cd=%.2f podeComecar=%d dir=%s"), (int32)MovementMode.GetValue(),
				IsMovingOnGround(), *Acceleration.ToCompactString(), ClimbCooldown, bCanStart, *GetInputDirection2D().ToCompactString());
		}
		if (bCanStart)
		{
			// Escalada livre: qualquer superfície vertical não lisa à frente (móveis, pernas, prateleiras, paredes).
			FHitResult Wall;
			if (FindClimbableWall(Wall))
			{
				// No chão, só agarra depois de empurrar a parede por um instante (não "gruda" ao esbarrar).
				PushIntoWallTime = IsMovingOnGround() ? PushIntoWallTime + DeltaSeconds : ClimbGrabDelay;
				if (PushIntoWallTime >= ClimbGrabDelay)
				{
					LastClimbNormal = Wall.ImpactNormal;
					if (!LastClimbActor.IsValid())
					{
						LastClimbActor = Wall.GetActor();   // o primeiro móvel agarrado desde a última limpeza
					}
					Velocity = FVector::ZeroVector;
					PushIntoWallTime = 0.f;
					SetMovementMode(MOVE_Custom, static_cast<uint8>(ERatCustomMovement::Climb));
				}
			}
			else if (AClimbVolume* Volume = FindClimbVolume())
			{
				if (ShouldEnterClimb(Volume))
				{
					LastClimbNormal = Volume->GetSurfaceNormal();
					Velocity = FVector::ZeroVector;
					SetMovementMode(MOVE_Custom, static_cast<uint8>(ERatCustomMovement::Climb));
				}
			}
			else
			{
				PushIntoWallTime = 0.f;
				// Base arredondada (geladeira, barril): empurrando parado e com parede escalável logo acima da
				// cabeça, dá um pulinho sozinho e agarra no ar
				const FVector Dir = GetInputDirection2D();
				if (IsMovingOnGround() && Dir.SizeSquared() > 0.5f && Velocity.Size2D() < 60.f)
				{
					BulgePushTime += DeltaSeconds;
					if (BulgePushTime > 0.3f)
					{
						BulgePushTime = 0.f;
						const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
						const float R = Capsule->GetScaledCapsuleRadius(), HH = Capsule->GetScaledCapsuleHalfHeight();
						const FVector Loc = UpdatedComponent->GetComponentLocation();
						FHitResult Above;
						if (TraceWall(Loc + FVector(0.f, 0.f, HH * 2.2f), Dir.GetSafeNormal(), R + ClimbReach + 60.f, Above) && IsClimbableHit(Above) && IsBroadSurface(Above))
						{
							Velocity = Dir.GetSafeNormal() * 80.f + FVector::UpVector * 560.f;
							SetMovementMode(MOVE_Falling);
						}
					}
				}
				else
				{
					BulgePushTime = 0.f;
				}
			}
		}
	}
}

void URatMovementComponent::PhysCustom(float DeltaTime, int32 Iterations)
{
	if (CustomMovementMode == static_cast<uint8>(ERatCustomMovement::Climb))
	{
		PhysClimb(DeltaTime, Iterations);
		return;
	}
	if (CustomMovementMode == static_cast<uint8>(ERatCustomMovement::Mantle))
	{
		PhysMantle(DeltaTime, Iterations);
		return;
	}
	Super::PhysCustom(DeltaTime, Iterations);
}

bool URatMovementComponent::TryOverhangMantle(const FVector& Loc, float R, float HH, const FVector& Facing, float CeilZ)
{
	// Embaixo de um tampo/assento (mesa, banquinho, balcão): acha em volta o ponto mais perto com céu livre (a borda),
	// sai por ali, sobe por fora da borda e se puxa para cima do tampo, voltando na direção de onde veio.
	// (Antes procurava o topo só "para a frente" do rato e, nas pernas inclinadas, não achava; e teleportava.)
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RatOverhang), false, CharacterOwner);
	const FCollisionShape Cap = FCollisionShape::MakeCapsule(R, HH);
	const FCollisionShape Ball = FCollisionShape::MakeSphere(R * 0.8f);
	static const bool bDbg = FParse::Param(FCommandLine::Get(), TEXT("RatClimbDebug"));
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Facing).GetSafeNormal();
	const float SkyZ = CeilZ + 2.f * HH + 70.f;
	// 1) saída: começa pelas direções para trás (a borda costuma estar atrás do rato agarrado na perna)
	const FVector Dirs[8] = { -Facing, (-Facing + Right).GetSafeNormal(), (-Facing - Right).GetSafeNormal(), Right, -Right,
		(Facing + Right).GetSafeNormal(), (Facing - Right).GetSafeNormal(), Facing };
	FVector Out = FVector::ZeroVector;
	bool bOut = false;
	for (const float D : { 15.f, 30.f, 50.f, 75.f, 100.f, 130.f, 165.f })
	{
		for (const FVector& Dir : Dirs)
		{
			const FVector P = Loc + Dir * D;
			FHitResult H;
			if (GetWorld()->SweepSingleByChannel(H, Loc, P, FQuat::Identity, ECC_Pawn, Ball, Params))
			{
				continue;                                     // algo no caminho para fora
			}
			if (GetWorld()->SweepSingleByChannel(H, P, FVector(P.X, P.Y, SkyZ), FQuat::Identity, ECC_Pawn, Ball, Params))
			{
				continue;                                     // ainda tem tampo em cima
			}
			Out = P + Dir * 4.f; bOut = true;
			break;
		}
		if (bOut)
		{
			break;
		}
	}
	if (!bOut)
	{
		if (bDbg) { UE_LOG(LogTemp, Display, TEXT("[ClimbDbg] beiral z=%.0f: sem saída em volta"), CeilZ); }
		return false;
	}
	// 2) topo: da saída, volta na direção do rato procurando a superfície do tampo
	FVector In = Loc - Out; In.Z = 0.f;
	if (!In.Normalize())
	{
		In = Facing;
	}
	// procura num leque (para dentro e para os lados): encosto de cadeira, espaldar etc. podem estar bem na frente
	// 1ª passada: reto para dentro, descendo do alto (tampos grossos, caixas); 2ª: leque para os lados, descendo de
	// logo acima de onde o rato caberia (encosto de cadeira na frente bloqueava a descida do alto)
	for (int32 Pass = 0; Pass < 6; ++Pass)
	for (const float K : { 25.f, 45.f, 70.f, 100.f, 140.f })
	{
		static const float Angs[6] = { 0.f, 0.f, 35.f, -35.f, 70.f, -70.f };
		const bool bHigh = Pass == 0;
		const FVector Dir = In.RotateAngleAxis(Angs[Pass], FVector::UpVector);
		const FVector Q = Out + Dir * (R + K);
		FHitResult Top;
		if (!GetWorld()->SweepSingleByChannel(Top, FVector(Q.X, Q.Y, CeilZ + 2.f * HH + (bHigh ? 150.f : 30.f)), FVector(Q.X, Q.Y, CeilZ - 5.f), FQuat::Identity, ECC_Pawn,
			FCollisionShape::MakeSphere(R * 0.5f), Params)
			|| Top.bStartPenetrating || Top.ImpactNormal.Z < 0.7f || Top.ImpactPoint.Z < CeilZ - 2.f || Top.ImpactPoint.Z > CeilZ + (bHigh ? 220.f : 150.f))
		{
			if (bDbg) { UE_LOG(LogTemp, Display, TEXT("[ClimbDbg]   topo k=%.0f hit=%d pen=%d nz=%.2f z=%.0f (%s)"), K, Top.bBlockingHit, Top.bStartPenetrating, Top.ImpactNormal.Z, Top.ImpactPoint.Z, *GetNameSafe(Top.GetActor())); }
			continue;
		}
		// um pouco acima (assento abaulado / tampo com borda) e cápsula um pouco mais fina no teste de espaço
		const FVector Stand = Top.ImpactPoint + FVector(0.f, 0.f, HH + 12.f);
		if (GetWorld()->OverlapBlockingTestByChannel(Stand, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R * 0.8f, HH), Params))
		{
			if (bDbg)
			{
				TArray<FOverlapResult> Ov;
				GetWorld()->OverlapMultiByChannel(Ov, Stand, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R * 0.8f, HH), Params);
				UE_LOG(LogTemp, Display, TEXT("[ClimbDbg]   topo k=%.0f sem espaço (z=%.0f, bate em %s/%s)"), K, Stand.Z,
					Ov.Num() ? *GetNameSafe(Ov[0].GetActor()) : TEXT("?"), Ov.Num() ? *GetNameSafe(Ov[0].GetComponent()) : TEXT("?"));
			}
			continue;
		}
		if (bDbg) { UE_LOG(LogTemp, Display, TEXT("[ClimbDbg] beiral z=%.0f: sai em %s, sobe para z=%.0f"), CeilZ, *Out.ToCompactString(), Stand.Z); }
		const FVector Up(Out.X, Out.Y, Stand.Z + 8.f);
		StartMantle(Loc, Out, Up, Stand, Dir);
		return true;
	}
	if (bDbg) { UE_LOG(LogTemp, Display, TEXT("[ClimbDbg] beiral z=%.0f: saída achada mas sem topo"), CeilZ); }
	return false;
}
bool URatMovementComponent::TryStepOutUnderLip(const FVector& Loc, float R, float HH, const FVector& Facing)
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RatLip), false, CharacterOwner);
	const FCollisionShape Cap = FCollisionShape::MakeCapsule(R, HH);
	const FVector Out = -Facing;
	for (const float D : { 15.f, 30.f, 50.f, 80.f, 120.f })
	{
		const FVector P = Loc + Out * D;
		FHitResult H;
		// caminho para fora livre, espaço livre acima e uma parede escalável na frente, na altura da cabeça
		if (GetWorld()->SweepSingleByChannel(H, Loc, P, FQuat::Identity, ECC_Pawn, Cap, Params))
		{
			return false;                                   // bateu em algo saindo: não tem como contornar
		}
		if (GetWorld()->SweepSingleByChannel(H, P, P + FVector(0.f, 0.f, HH + 20.f), FQuat::Identity, ECC_Pawn,
			FCollisionShape::MakeSphere(R * 0.8f), Params))
		{
			continue;                                       // ainda debaixo do beiral
		}
		FHitResult Wall;
		if (TraceWall(P + FVector(0.f, 0.f, HH * 0.9f), Facing, R + ClimbReach + 20.f, Wall) && IsClimbableHit(Wall))
		{
			UpdatedComponent->SetWorldLocation(P, false, nullptr, ETeleportType::TeleportPhysics);
			FVector N = Wall.ImpactNormal; N.Z = 0.f;
			if (N.Normalize()) { LastClimbNormal = N; }
			ClimbStallTime = 0.f;
			return true;
		}
	}
	return false;
}

void URatMovementComponent::PhysClimb(float DeltaTime, int32 Iterations)
{
	if (DeltaTime < MIN_TICK_TIME)
	{
		return;
	}

	const FVector Dir = GetInputDirection2D();
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const float R = Capsule->GetScaledCapsuleRadius();
	const float HH = Capsule->GetScaledCapsuleHalfHeight();
	const FVector Loc = UpdatedComponent->GetComponentLocation();

	// Procura a parede à frente (peito) e logo acima da cabeça (para saber se chegou na borda).
	FHitResult Chest, Head, Feet;
	bool bChest = TraceWall(Loc, -LastClimbNormal, R + ClimbReach + 20.f, Chest) && IsClimbableHit(Chest);
	const bool bHead = TraceWall(Loc + FVector(0.f, 0.f, HH * 0.9f), -LastClimbNormal, R + ClimbReach + 20.f, Head) && IsClimbableHit(Head);
	if (!bChest && bHead && Loc.Z - GetActorFeetLocation().Z < HH * 1.5f)
	{
		// vão embaixo (pezinhos da geladeira) logo no começo: segura pela parede da cabeça
		FHitResult Floor;
		FCollisionQueryParams P(SCENE_QUERY_STAT(RatClimbGap), false, CharacterOwner);
		if (GetWorld()->LineTraceSingleByChannel(Floor, Loc, Loc - FVector(0.f, 0.f, HH + 60.f), ECC_Pawn, P))
		{
			Chest = Head; bChest = true;
		}
	}
	const float UpIn = FVector::DotProduct(Dir, -LastClimbNormal);

	if (!bChest || !bHead)
	{
		// Topo: ainda há parede na altura dos pés -> passa por cima da borda (mantle).
		const bool bFeet = TraceWall(Loc - FVector(0.f, 0.f, HH * 0.9f), -LastClimbNormal, R + ClimbReach + 30.f, Feet);
		if (bFeet && UpIn > -0.2f)
		{
			Velocity = -LastClimbNormal * MantleForwardSpeed + FVector::UpVector * MantleUpSpeed;
			ClimbCooldown = 0.35f;
			SetMovementMode(MOVE_Falling);
			StartNewPhysics(DeltaTime, Iterations);
			return;
		}
		if (!bChest)
		{
			// Acabou a parede (lateral/quina): solta.
			Velocity = LastClimbNormal * 120.f;
			ClimbCooldown = 0.35f;
			SetMovementMode(MOVE_Falling);
			StartNewPhysics(DeltaTime, Iterations);
			return;
		}
	}

	FVector N = Chest.ImpactNormal; N.Z = 0.f;
	if (!N.Normalize())
	{
		N = LastClimbNormal;
	}
	// Normal suavizada: contorna quinas arredondadas sem tremer.
	LastClimbNormal = FMath::VInterpNormalRotationTo(LastClimbNormal, N, DeltaTime, 360.f).GetSafeNormal2D();
	const FVector Facing = -LastClimbNormal;
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Facing).GetSafeNormal();

	const float UpInput = FVector::DotProduct(Dir, Facing);
	const float SideInput = FVector::DotProduct(Dir, Right);

	// Descendo e chegou ao chão: volta a andar.
	if (UpInput < -0.1f)
	{
		FFindFloorResult Floor;
		FindFloor(UpdatedComponent->GetComponentLocation(), Floor, false);
		if (Floor.IsWalkableFloor() && Floor.FloorDist <= MAX_FLOOR_DIST + 2.f)
		{
			SetMovementMode(MOVE_Walking);
			StartNewPhysics(DeltaTime, Iterations);
			return;
		}
	}

	const float Speed = ClimbSpeed;
	Velocity = FVector::UpVector * (UpInput * Speed) + Right * (SideInput * Speed * ClimbLateralFactor);

	// Teto/beiral logo acima da cabeça (ex.: fundo do armário de parede): para de subir e fica pendurado.
	if (Velocity.Z > 0.f)
	{
		FHitResult Ceil;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(RatClimbCeil), false, CharacterOwner);
		if (GetWorld()->SweepSingleByChannel(Ceil, Loc, Loc + FVector(0.f, 0.f, HH + 14.f), FQuat::Identity, ECC_Pawn,
			FCollisionShape::MakeSphere(R * 0.8f), Params))
		{
			Velocity.Z = 0.f;
			// Beiral (tampo de balcão/mesa que sai da parede): segurando "subir", passa por cima dele
			if (UpInput > 0.3f && TryOverhangMantle(Loc, R, HH, Facing, Ceil.ImpactPoint.Z))
			{
				return;   // agora no modo Mantle (caminho animado até o tampo)
			}
			// Beiral com parede na frente dele (frente do armário sobre o rodapé, tampo grosso): sai de baixo
			// e continua escalando pela face de fora
			if (UpInput > 0.3f && TryStepOutUnderLip(Loc, R, HH, Facing))
			{
				return;
			}
		}
	}

	// Mantém a distância certa da parede (encosta sem atravessar).
	const float WallDist = (Chest.ImpactPoint - Loc).Dot(Facing);
	const float Want = R + 2.f;
	const FVector Stick = Facing * FMath::Clamp(WallDist - Want, -20.f, 20.f) * FMath::Min(1.f, DeltaTime * 12.f);
	const FVector Delta = Velocity * DeltaTime + Stick;
	const FQuat TargetRot = Facing.ToOrientationQuat();

	FHitResult Hit(1.f);
	SafeMoveUpdatedComponent(Delta, TargetRot, true, Hit);
	if (Hit.IsValidBlockingHit())
	{
		SlideAlongSurface(Delta, 1.f - Hit.Time, Hit.Normal, Hit, true);
	}

	// Empurrando e sem sair do lugar por muito tempo (preso num canto/beiral sem saída): solta da parede
	const float Moved = (UpdatedComponent->GetComponentLocation() - Loc).Size();
	const bool bPushing = FMath::Abs(UpInput) > 0.3f || FMath::Abs(SideInput) > 0.3f;
	ClimbStallTime = (bPushing && Moved < 15.f * DeltaTime) ? ClimbStallTime + DeltaTime : 0.f;
	if (ClimbStallTime > 1.5f)
	{
		ClimbStallTime = 0.f;
		Velocity = LastClimbNormal * 160.f;
		ClimbCooldown = 1.2f;
		SetMovementMode(MOVE_Falling);
	}
}

void URatMovementComponent::PhysicsRotation(float DeltaTime)
{
	if (IsClimbing())
	{
		return; // rotação definida em PhysClimb (de frente para a parede)
	}
	Super::PhysicsRotation(DeltaTime);
}

void URatMovementComponent::StartMantle(const FVector& From, const FVector& Out, const FVector& Up, const FVector& Stand, const FVector& Facing)
{
	MantlePts[0] = From; MantlePts[1] = Out; MantlePts[2] = Up; MantlePts[3] = Stand;
	MantleFacing = Facing;
	MantleT = 0.f;
	const float Len = FVector::Dist(From, Out) + FVector::Dist(Out, Up) + FVector::Dist(Up, Stand);
	MantleDur = FMath::Clamp(Len / 420.f, 0.35f, 0.9f);       // ~4 m/s de subida, entre 0,35 e 0,9 s
	Velocity = FVector::ZeroVector;
	SetMovementMode(MOVE_Custom, static_cast<uint8>(ERatCustomMovement::Mantle));
}

void URatMovementComponent::PhysMantle(float DeltaTime, int32 Iterations)
{
	if (DeltaTime < MIN_TICK_TIME)
	{
		return;
	}
	const FVector Prev = UpdatedComponent->GetComponentLocation();
	MantleT = FMath::Min(MantleT + DeltaTime / FMath::Max(0.05f, MantleDur), 1.f);
	// trechos com pesos pelo comprimento; suaviza o começo e o fim
	const float L0 = FVector::Dist(MantlePts[0], MantlePts[1]), L1 = FVector::Dist(MantlePts[1], MantlePts[2]), L2 = FVector::Dist(MantlePts[2], MantlePts[3]);
	const float Total = FMath::Max(1.f, L0 + L1 + L2);
	const float S = FMath::InterpEaseInOut(0.f, 1.f, MantleT, 1.6f) * Total;
	FVector P;
	if (S <= L0) { P = FMath::Lerp(MantlePts[0], MantlePts[1], L0 > 0.f ? S / L0 : 1.f); }
	else if (S <= L0 + L1) { P = FMath::Lerp(MantlePts[1], MantlePts[2], L1 > 0.f ? (S - L0) / L1 : 1.f); }
	else { P = FMath::Lerp(MantlePts[2], MantlePts[3], L2 > 0.f ? (S - L0 - L1) / L2 : 1.f); }
	// caminho já testado (sem colisão no trajeto): move sem varrer, olhando para a borda
	UpdatedComponent->SetWorldLocationAndRotation(P, MantleFacing.ToOrientationQuat(), false, nullptr, ETeleportType::None);
	Velocity = (P - Prev) / DeltaTime;
	if (MantleT >= 1.f)
	{
		Velocity = MantleFacing * 140.f;
		ClimbCooldown = 0.35f;
		SetMovementMode(MOVE_Walking);
		StartNewPhysics(0.f, Iterations);
	}
}
