#include "AI/RatCat.h"

#include "Characters/RatCharacter.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/RatuchoGameState.h"
#include "Gameplay/Cheese.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "Net/UnrealNetwork.h"
#include "RatuchoLog.h"
#include "UI/RatSfx.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float CatRadius = 100.f;
	constexpr float CatHalfHeight = 150.f;
	constexpr float GridStep = 300.f;
}

ARatCat::ARatCat()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	AutoPossessAI = EAutoPossessAI::Disabled;
	AIControllerClass = nullptr;
	SetNetCullDistanceSquared(FMath::Square(20000.f));

	UCapsuleComponent* Cap = GetCapsuleComponent();
	Cap->InitCapsuleSize(CatRadius, CatHalfHeight);
	Cap->SetCollisionProfileName(TEXT("Pawn"));
	Cap->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);   // os ratos não "empurram" o gato nem ficam presos nele
	Cap->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Cap->SetCanEverAffectNavigation(false);

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Cap);
	Body->SetRelativeLocation(FVector(0.f, 0.f, -CatHalfHeight));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	if (USkeletalMeshComponent* SK = GetMesh())
	{
		SK->SetVisibility(false);
		SK->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MWalk(TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_Cat_Walk.SM_Cat_Walk"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MStand(TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_Cat_Stand.SM_Cat_Stand"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MPounce(TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_Cat_Pounce.SM_Cat_Pounce"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MSit(TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_Cat_Sit.SM_Cat_Sit"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MSleep(TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_Cat_Sleep.SM_Cat_Sleep"));
	PoseMeshes = { MWalk.Object, MStand.Object, MPounce.Object, MSit.Object, MSleep.Object };
	Body->SetStaticMesh(MWalk.Object);

	// Gato articulado: partes cortadas da pose em pé (cat_rig_ratazana.py), pivôs em cm (CatRig_pivots.json)
	RigRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RigRoot"));
	RigRoot->SetupAttachment(Cap);
	RigRoot->SetRelativeLocation(FVector(0.f, 0.f, -CatHalfHeight));
	auto MakePart = [this](const TCHAR* Name, const TCHAR* Path, const FVector& Pivot) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(RigRoot);
		C->SetRelativeLocation(Pivot);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		ConstructorHelpers::FObjectFinder<UStaticMesh> M(Path);
		C->SetStaticMesh(M.Object);
		return C;
	};
	RigBody = MakePart(TEXT("RigBody"), TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_CatRig_Body.SM_CatRig_Body"), FVector::ZeroVector);
	RigLegs = {
		MakePart(TEXT("RigLegFL"), TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_CatRig_LegFL.SM_CatRig_LegFL"), FVector(80.22f, -51.59f, 176.82f)),
		MakePart(TEXT("RigLegFR"), TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_CatRig_LegFR.SM_CatRig_LegFR"), FVector(80.22f, 75.36f, 176.82f)),
		MakePart(TEXT("RigLegBL"), TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_CatRig_LegBL.SM_CatRig_LegBL"), FVector(-13.57f, -26.2f, 164.36f)),
		MakePart(TEXT("RigLegBR"), TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_CatRig_LegBR.SM_CatRig_LegBR"), FVector(-13.57f, 49.97f, 164.36f)),
	};
	RigTail = MakePart(TEXT("RigTail"), TEXT("/Game/Ratucho/Characters/Ratazana/Cat/SM_CatRig_Tail.SM_CatRig_Tail"), FVector(-47.5f, 11.89f, 196.51f));

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bRunPhysicsWithNoController = true;
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0.f, 320.f, 0.f);
	Move->MaxWalkSpeed = PatrolSpeed;
	Move->MaxAcceleration = 1400.f;
	Move->BrakingDecelerationWalking = 1600.f;
	Move->MaxStepHeight = 30.f;      // não sobe em móveis
	Move->SetWalkableFloorAngle(30.f);
	Move->bCanWalkOffLedges = false;
	bUseControllerRotationYaw = false;
}

void ARatCat::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARatCat, Pose);
}

void ARatCat::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		BuildGraph();
		ResetForRound();
	}
	OnRep_Pose();
}

// ============================================================================ grafo do chão

void ARatCat::BuildGraph()
{
	UWorld* World = GetWorld();
	FBox Bounds(FVector(-3000.f, -2200.f, -100.f), FVector(3000.f, 2200.f, 2200.f));
	for (ANavMeshBoundsVolume* V : TActorRange<ANavMeshBoundsVolume>(World))
	{
		Bounds = V->GetComponentsBoundingBox(true);
		break;
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RatCatGraph), false, this);
	const int32 NX = FMath::FloorToInt(Bounds.GetSize().X / GridStep);
	const int32 NY = FMath::FloorToInt(Bounds.GetSize().Y / GridStep);
	// Em cada ponto da grade, desce atravessando todas as superfícies (teto, móveis, chão): guarda a mais baixa
	// (o chão ali) e a que fica logo acima dela (o que cobre o chão naquele ponto).
	TArray<float> LowZ, CoverZ;
	LowZ.Init(MAX_flt, (NX + 1) * (NY + 1));
	CoverZ.Init(MAX_flt, (NX + 1) * (NY + 1));
	FloorZ = MAX_flt;
	for (int32 i = 0; i <= NX; ++i)
	{
		for (int32 j = 0; j <= NY; ++j)
		{
			const float X = Bounds.Min.X + i * GridStep, Y = Bounds.Min.Y + j * GridStep;
			float Top = Bounds.Max.Z + 200.f;
			float Low = MAX_flt, Prev = MAX_flt;
			for (int32 k = 0; k < 48 && Top > Bounds.Min.Z - 300.f; ++k)
			{
				FHitResult Hit;
				if (!World->LineTraceSingleByChannel(Hit, FVector(X, Y, Top), FVector(X, Y, Bounds.Min.Z - 300.f), ECC_WorldStatic, Q))
				{
					break;
				}
				if (Hit.bStartPenetrating || Hit.ImpactNormal.Z < 0.7f)
				{
					Top = Hit.bStartPenetrating ? Top - 60.f : Hit.ImpactPoint.Z - 15.f; // dentro de algo sólido / parede: desce
					continue;
				}
				Prev = Low;
				Low = Hit.ImpactPoint.Z;
				Top = Low - 15.f; // continua por baixo dessa superfície
			}
			LowZ[i * (NY + 1) + j] = Low;
			CoverZ[i * (NY + 1) + j] = Prev;
			if (Low != MAX_flt)
			{
				FloorZ = FMath::Min(FloorZ, Low);
			}
		}
	}
	if (FloorZ == MAX_flt)
	{
		FloorZ = 0.f;
	}
	// ponto livre = chão de verdade, nada baixo por cima (mesa, balcão) e a cápsula do gato cabe ali
	TMap<int32, int32> GridToNode;
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(CatRadius + 20.f, CatHalfHeight);
	for (int32 i = 0; i <= NX; ++i)
	{
		for (int32 j = 0; j <= NY; ++j)
		{
			const float Z = LowZ[i * (NY + 1) + j];
			if (Z > FloorZ + 20.f || CoverZ[i * (NY + 1) + j] < FloorZ + 2.f * CatHalfHeight + 150.f)
			{
				continue;
			}
			const FVector P(Bounds.Min.X + i * GridStep, Bounds.Min.Y + j * GridStep, FloorZ + CatHalfHeight + 8.f);
			if (World->OverlapBlockingTestByChannel(P, FQuat::Identity, ECC_WorldStatic, Shape, Q))
			{
				continue;
			}
			GridToNode.Add(i * (NY + 1) + j, Nodes.Num());
			Nodes.Add({ P, {} });
		}
	}
	for (const TPair<int32, int32>& G : GridToNode)
	{
		const int32 i = G.Key / (NY + 1), j = G.Key % (NY + 1);
		for (int32 di = -1; di <= 1; ++di)
		{
			for (int32 dj = -1; dj <= 1; ++dj)
			{
				if ((di == 0 && dj == 0) || i + di < 0 || j + dj < 0 || i + di > NX || j + dj > NY)
				{
					continue;
				}
				if (const int32* Other = GridToNode.Find((i + di) * (NY + 1) + (j + dj)))
				{
					if (*Other > G.Value && ClearLine(Nodes[G.Value].P, Nodes[*Other].P))
					{
						Nodes[G.Value].Links.Add(*Other);
						Nodes[*Other].Links.Add(G.Value);
					}
				}
			}
		}
	}
	// fica só com a maior região conectada (ilhas pequenas = cantinhos onde o gato ficaria preso)
	TArray<int32> Comp;
	Comp.Init(-1, Nodes.Num());
	int32 Best = -1, BestSize = 0;
	for (int32 s = 0, C = 0; s < Nodes.Num(); ++s)
	{
		if (Comp[s] >= 0)
		{
			continue;
		}
		TArray<int32> Stack = { s };
		Comp[s] = C;
		int32 Size = 0;
		while (Stack.Num())
		{
			const int32 n = Stack.Pop();
			++Size;
			for (int32 l : Nodes[n].Links)
			{
				if (Comp[l] < 0) { Comp[l] = C; Stack.Add(l); }
			}
		}
		if (Size > BestSize) { BestSize = Size; Best = C; }
		++C;
	}
	TArray<FNode> Kept;
	TArray<int32> Remap;
	Remap.Init(-1, Nodes.Num());
	for (int32 n = 0; n < Nodes.Num(); ++n)
	{
		if (Comp[n] == Best) { Remap[n] = Kept.Num(); Kept.Add({ Nodes[n].P, {} }); }
	}
	for (int32 n = 0; n < Nodes.Num(); ++n)
	{
		if (Remap[n] >= 0)
		{
			for (int32 l : Nodes[n].Links) { Kept[Remap[n]].Links.Add(Remap[l]); }
		}
	}
	Nodes = MoveTemp(Kept);
	UE_LOG(LogRatucho, Display, TEXT("[Cat] grafo do chão: %d pontos livres (chão z=%.0f)"), Nodes.Num(), FloorZ);
}

bool ARatCat::ClearLine(const FVector& A, const FVector& B) const
{
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RatCatLine), false, this);
	const FVector Za(A.X, A.Y, FloorZ + CatHalfHeight + 12.f), Zb(B.X, B.Y, FloorZ + CatHalfHeight + 12.f);
	return !GetWorld()->SweepTestByChannel(Za, Zb, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeCapsule(CatRadius * 0.9f, CatHalfHeight * 0.85f), Q);
}

int32 ARatCat::NearestNode(const FVector& P) const
{
	int32 Best = INDEX_NONE;
	float BestD = MAX_flt;
	for (int32 n = 0; n < Nodes.Num(); ++n)
	{
		const float D = FVector::DistSquaredXY(Nodes[n].P, P);
		if (D < BestD) { BestD = D; Best = n; }
	}
	return Best;
}

bool ARatCat::FindPath(int32 From, int32 To, TArray<FVector>& Out) const
{
	Out.Reset();
	if (!Nodes.IsValidIndex(From) || !Nodes.IsValidIndex(To))
	{
		return false;
	}
	TArray<float> G; G.Init(MAX_flt, Nodes.Num());
	TArray<int32> Prev; Prev.Init(-1, Nodes.Num());
	TArray<bool> Closed; Closed.Init(false, Nodes.Num());
	TArray<int32> Open = { From };
	G[From] = 0.f;
	while (Open.Num())
	{
		int32 BestI = 0;
		float BestF = MAX_flt;
		for (int32 k = 0; k < Open.Num(); ++k)
		{
			const float F = G[Open[k]] + FVector::DistXY(Nodes[Open[k]].P, Nodes[To].P);
			if (F < BestF) { BestF = F; BestI = k; }
		}
		const int32 Cur = Open[BestI];
		Open.RemoveAtSwap(BestI);
		if (Cur == To)
		{
			for (int32 n = To; n != -1; n = Prev[n]) { Out.Insert(Nodes[n].P, 0); }
			return true;
		}
		Closed[Cur] = true;
		for (int32 L : Nodes[Cur].Links)
		{
			if (Closed[L]) { continue; }
			const float NG = G[Cur] + FVector::DistXY(Nodes[Cur].P, Nodes[L].P);
			if (NG < G[L])
			{
				G[L] = NG; Prev[L] = Cur;
				Open.AddUnique(L);
			}
		}
	}
	return false;
}

void ARatCat::SetGoal(const FVector& Dest)
{
	Goal = Dest;
	Path.Reset();
	const FVector Loc = GetActorLocation();
	if (ClearLine(Loc, Dest))
	{
		Path.Add(Dest);
		return;
	}
	if (FindPath(NearestNode(Loc), NearestNode(Dest), Path))
	{
		if (Path.Num() > 1 && ClearLine(Loc, Path[1]))
		{
			Path.RemoveAt(0); // pula o primeiro ponto se já dá para cortar caminho
		}
		if (ClearLine(Path.Last(), Dest))
		{
			Path.Add(Dest);
		}
	}
}

void ARatCat::MoveAlong(float Speed, float Dt)
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->MaxWalkSpeed = Speed;
	const FVector Loc = GetActorLocation();
	while (Path.Num() && FVector::DistXY(Path[0], Loc) < (Path.Num() == 1 ? 90.f : 170.f))
	{
		Path.RemoveAt(0);
	}
	if (Path.Num())
	{
		FVector Dir = Path[0] - Loc;
		Dir.Z = 0.f;
		AddMovementInput(Dir.GetSafeNormal());
	}
}

// ============================================================================ percepção

bool ARatCat::IsCatchable(const ARatCharacter* Rat) const
{
	if (!Rat || Rat->IsDead() || Rat->IsInvulnerable())
	{
		return false;
	}
	const float Feet = Rat->GetActorLocation().Z - Rat->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	return Feet - FloorZ < SafeHeight;
}

bool ARatCat::CanSee(const ARatCharacter* Rat, float Range) const
{
	const FVector Eye = GetActorLocation() + GetActorForwardVector() * (CatRadius + 80.f) + FVector(0.f, 0.f, CatHalfHeight * 0.6f);
	const FVector To = Rat->GetActorLocation() - Eye;
	const float Dist = To.Size();
	if (Dist > Range)
	{
		return false;
	}
	if (Dist > HearingRange)
	{
		const float Cos = FVector::DotProduct(GetActorForwardVector(), To.GetSafeNormal2D());
		if (Cos < FMath::Cos(FMath::DegreesToRadians(SightHalfAngle)))
		{
			return false;
		}
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RatCatSight), false, this);
	Q.AddIgnoredActor(Rat);
	return !GetWorld()->LineTraceTestByChannel(Eye, Rat->GetActorLocation(), ECC_Visibility, Q);
}

ARatCharacter* ARatCat::FindPrey() const
{
	const bool bAsleep = State == ERatCatState::Rest && Pose == ERatCatPose::Sleep;
	ARatCharacter* Best = nullptr;
	float BestScore = MAX_flt;
	for (ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (!IsCatchable(Rat))
		{
			continue;
		}
		// alcançável pelo chão (não está enfiado num vão onde o gato não cabe)
		const int32 N = NearestNode(Rat->GetActorLocation());
		if (N == INDEX_NONE || FVector::DistXY(Nodes[N].P, Rat->GetActorLocation()) > 420.f)
		{
			continue;
		}
		const float Dist = FVector::Dist(Rat->GetActorLocation(), GetActorLocation());
		const bool bCarrier = Rat->IsCarryingCheese();
		if (bAsleep)
		{
			if (Dist > 380.f) { continue; } // dormindo: só acorda com rato muito perto
		}
		else if (!CanSee(Rat, bCarrier ? CarrierSightRange : SightRange))
		{
			continue;
		}
		const float Score = Dist - (bCarrier ? 900.f : 0.f);
		if (Score < BestScore) { BestScore = Score; Best = Rat; }
	}
	return Best;
}

// ============================================================================ estados

void ARatCat::SetState(ERatCatState NewState, float Duration)
{
	State = NewState;
	StateUntil = GetWorld()->GetTimeSeconds() + Duration;
	LastProgressLoc = GetActorLocation();
	LastProgressTime = GetWorld()->GetTimeSeconds();
	switch (NewState)
	{
	case ERatCatState::Patrol:
	case ERatCatState::Chase:
	case ERatCatState::Scared: SetPose(ERatCatPose::Walk); break;
	case ERatCatState::Windup:
	case ERatCatState::Lunge:  SetPose(ERatCatPose::Pounce); break;
	case ERatCatState::Recover: SetPose(ERatCatPose::Stand); break;
	default: break;
	}
	if (NewState == ERatCatState::Chase)
	{
		ChaseStarted = GetWorld()->GetTimeSeconds();
		NextRepath = 0.0;
	}
	GetCharacterMovement()->MaxAcceleration = NewState == ERatCatState::Lunge ? 20000.f : 1400.f;
}

void ARatCat::SetPose(ERatCatPose NewPose)
{
	if (Pose != NewPose)
	{
		Pose = NewPose;
		OnRep_Pose();
	}
}

void ARatCat::OnRep_Pose()
{
	const int32 I = static_cast<int32>(Pose);
	if (Body && PoseMeshes.IsValidIndex(I) && PoseMeshes[I])
	{
		Body->SetStaticMesh(PoseMeshes[I]);
	}
	if (Pose == ERatCatPose::Pounce)
	{
		VisualPounce = 1.f;
	}
}

void ARatCat::MulticastPounce_Implementation()
{
	VisualPounce = 1.f;
	const FVector L = GetActorLocation();
	RatSfx::PlayCue(this, ERatSfx::CatGrowl, &L);
}

void ARatCat::MulticastCatSound_Implementation(uint8 Cue)
{
	const FVector L = GetActorLocation() + FVector(0.f, 0.f, CatHalfHeight);
	RatSfx::PlayCue(this, static_cast<ERatSfx>(Cue), &L, FMath::FRandRange(0.9f, 1.12f));
}

void ARatCat::ResetForRound()
{
	if (!HasAuthority())
	{
		return;
	}
	Prey.Reset();
	Path.Reset();
	DamageTaken = 0.f;
	// ponto livre longe de todos os ratos
	int32 BestN = INDEX_NONE;
	float BestD = -1.f;
	for (int32 Try = 0; Try < 40 && Nodes.Num(); ++Try)
	{
		const int32 N = FMath::RandRange(0, Nodes.Num() - 1);
		float Near = MAX_flt;
		for (const ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
		{
			Near = FMath::Min(Near, FVector::DistXY(Rat->GetActorLocation(), Nodes[N].P));
		}
		if (Near > BestD) { BestD = Near; BestN = N; }
	}
	if (BestN != INDEX_NONE)
	{
		SetActorLocation(Nodes[BestN].P + FVector(0.f, 0.f, 4.f), false, nullptr, ETeleportType::TeleportPhysics);
		SetActorRotation(FRotator(0.f, FMath::FRandRange(-180.f, 180.f), 0.f));
	}
	SetState(ERatCatState::Patrol);
}

float ARatCat::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	if (!HasAuthority() || DamageAmount <= 0.f)
	{
		return 0.f;
	}
	DamageTaken += DamageAmount;
	ARatCharacter* Shooter = EventInstigator ? Cast<ARatCharacter>(EventInstigator->GetPawn()) : nullptr;
	if (DamageTaken >= ScareDamage)
	{
		// assustado: foge para longe de quem atirou
		DamageTaken = 0.f;
		const FVector From = Shooter ? Shooter->GetActorLocation() : GetActorLocation() - GetActorForwardVector() * 500.f;
		int32 BestN = INDEX_NONE;
		float BestD = -1.f;
		for (int32 Try = 0; Try < 24 && Nodes.Num(); ++Try)
		{
			const int32 N = FMath::RandRange(0, Nodes.Num() - 1);
			const float D = FVector::DistXY(Nodes[N].P, From);
			if (D > BestD) { BestD = D; BestN = N; }
		}
		if (BestN != INDEX_NONE) { SetGoal(Nodes[BestN].P); }
		Prey.Reset();
		SetState(ERatCatState::Scared, 4.f);
		UE_LOG(LogRatucho, Display, TEXT("[Cat] assustado com os tiros, fugindo"));
		MulticastCatSound(static_cast<uint8>(ERatSfx::CatHiss));
	}
	else if (Shooter && State != ERatCatState::Scared && !IsHunting() && IsCatchable(Shooter) && GetWorld()->GetTimeSeconds() >= NextHuntAllowed)
	{
		// levou um tiro: vira e vai atrás de quem atirou
		Prey = Shooter;
		LastSeenPrey = Shooter->GetActorLocation();
		LastSawPrey = GetWorld()->GetTimeSeconds();
		SetState(ERatCatState::Chase);
	}
	return DamageAmount;
}

void ARatCat::CatchRats()
{
	const FVector Mouth = GetActorLocation() + GetActorForwardVector() * (CatRadius + 110.f) - FVector(0.f, 0.f, CatHalfHeight * 0.45f);
	for (ARatCharacter* Rat : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (IsCatchable(Rat) && FVector::Dist(Rat->GetActorLocation(), Mouth) < CatchRadius)
		{
			UE_LOG(LogRatucho, Display, TEXT("[Cat] pegou %s"), *Rat->GetDisplayName());
			Rat->KillByCat();
			MulticastCatSound(static_cast<uint8>(ERatSfx::CatMeow));   // miado satisfeito
			Prey.Reset();
			NextHuntAllowed = GetWorld()->GetTimeSeconds() + 11.0;   // comeu um: dá um tempo para os outros
			SetState(ERatCatState::Rest, FMath::FRandRange(6.f, 9.f)); // senta satisfeito por um tempo
			SetPose(ERatCatPose::Sit);
			return;
		}
	}
}

void ARatCat::Think(float Dt)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	const bool bLive = GS && GS->Phase == ERatMatchPhase::InProgress;

	// fim de rodada: senta e fica olhando
	if (GS && GS->Phase == ERatMatchPhase::Ended)
	{
		if (State != ERatCatState::Rest)
		{
			SetState(ERatCatState::Rest, 9999.f);
			SetPose(ERatCatPose::Sit);
		}
		return;
	}

	// rodada começou: 10 s de trégua (ninguém é pego logo ao nascer)
	if (bLive && !bWasLive)
	{
		NextHuntAllowed = FMath::Max(NextHuntAllowed, Now + 10.0);
	}
	bWasLive = bLive;

	// percepção (não interrompe o bote nem a fuga)
	if (bLive && Now >= NextHuntAllowed && (State == ERatCatState::Patrol || State == ERatCatState::Rest))
	{
		if (ARatCharacter* Found = FindPrey())
		{
			Prey = Found;
			LastSeenPrey = Found->GetActorLocation();
			LastSawPrey = Now;
			SetState(ERatCatState::Chase);
		}
	}

	switch (State)
	{
	case ERatCatState::Patrol:
	{
		if (Now >= NextMeow)
		{
			// de vez em quando mia andando pela cozinha (os ratos ouvem onde ele está)
			NextMeow = Now + FMath::FRandRange(7.f, 14.f);
			MulticastCatSound(static_cast<uint8>(ERatSfx::CatMeow));
		}
		// preso? escolhe outro destino
		if (FVector::DistXY(GetActorLocation(), LastProgressLoc) > 120.f)
		{
			LastProgressLoc = GetActorLocation();
			LastProgressTime = Now;
		}
		const bool bStuck = Now - LastProgressTime > 2.5;
		if (Path.Num() == 0 || bStuck)
		{
			if (!bStuck && Nodes.Num() && FMath::FRand() < 0.2f)
			{
				// chegou: às vezes senta para vigiar, às vezes tira um cochilo
				const bool bNap = FMath::FRand() < 0.12f;
				SetState(ERatCatState::Rest, bNap ? FMath::FRandRange(6.f, 9.f) : FMath::FRandRange(2.5f, 4.5f));
				SetPose(bNap ? ERatCatPose::Sleep : ERatCatPose::Sit);
				break;
			}
			for (int32 Try = 0; Try < 12 && Nodes.Num(); ++Try)
			{
				const FVector P = Nodes[FMath::RandRange(0, Nodes.Num() - 1)].P;
				// não fica rondando o queijo livre (senão ninguém consegue pegá-lo)
				const ACheese* FreeCheese = (GS && GS->Cheese && GS->Cheese->IsFree()) ? GS->Cheese.Get() : nullptr;
				if (FreeCheese && Try < 10 && FVector::DistXY(P, FreeCheese->GetActorLocation()) < 900.f)
				{
					continue;
				}
				if (FVector::DistXY(P, GetActorLocation()) > 1200.f)
				{
					SetGoal(P);
					break;
				}
			}
			LastProgressTime = Now;
		}
		MoveAlong(PatrolSpeed, Dt);
		break;
	}
	case ERatCatState::Rest:
		if (Now >= StateUntil)
		{
			SetState(ERatCatState::Patrol);
		}
		break;
	case ERatCatState::Chase:
	{
		ARatCharacter* Rat = Prey.Get();
		if (!bLive || !IsCatchable(Rat) || Now - ChaseStarted > 9.0)
		{
			// perdeu a presa (subiu num móvel, morreu, renasceu protegido) ou cansou
			Prey.Reset();
			Path.Reset();
			const bool bTired = Now - ChaseStarted > 9.0;
			NextHuntAllowed = Now + 4.0;
			SetState(bTired ? ERatCatState::Rest : ERatCatState::Patrol, bTired ? 4.f : 0.f);
			if (bTired) { SetPose(ERatCatPose::Sit); }
			break;
		}
		if (CanSee(Rat, CarrierSightRange + 400.f))
		{
			LastSeenPrey = Rat->GetActorLocation();
			LastSawPrey = Now;
		}
		else if (Now - LastSawPrey > 2.5)
		{
			Prey.Reset();
			NextHuntAllowed = Now + 3.0;
			SetState(ERatCatState::Patrol);
			break;
		}
		if (Now >= NextRepath)
		{
			NextRepath = Now + 0.4;
			SetGoal(LastSeenPrey);
		}
		MoveAlong(ChaseSpeed, Dt);
		// sem caminho até o rato (embaixo de mesa, vão estreito) ou sem sair do lugar: desiste e volta a andar
		if (FVector::DistXY(GetActorLocation(), LastProgressLoc) > 100.f)
		{
			LastProgressLoc = GetActorLocation();
			LastProgressTime = Now;
		}
		if ((Path.Num() == 0 && Now - ChaseStarted > 1.0) || Now - LastProgressTime > 2.0)
		{
			Prey.Reset();
			NextHuntAllowed = Now + 2.5;
			SetState(ERatCatState::Patrol);
			break;
		}
		CatchRats(); // encostou na boca: pega
		if (State == ERatCatState::Chase && FVector::DistXY(Rat->GetActorLocation(), GetActorLocation()) < PounceRange + CatRadius
			&& Now - LastSawPrey < 0.2 && ClearLine(GetActorLocation(), Rat->GetActorLocation()))
		{
			SetState(ERatCatState::Windup, WindupTime);
			MulticastPounce();
		}
		break;
	}
	case ERatCatState::Windup:
	{
		// agacha olhando para o rato (o aviso para quem estiver atento)
		if (const ARatCharacter* Rat = Prey.Get())
		{
			const FRotator Want = (Rat->GetActorLocation() - GetActorLocation()).GetSafeNormal2D().Rotation();
			SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0.f, Want.Yaw, 0.f), Dt, 10.f));
		}
		if (Now >= StateUntil)
		{
			FVector Aim = GetActorForwardVector();
			if (const ARatCharacter* Rat = Prey.Get())
			{
				const FVector Lead = Rat->GetActorLocation() + Rat->GetVelocity() * 0.2f;
				Aim = (Lead - GetActorLocation()).GetSafeNormal2D();
			}
			LungeDir = Aim.IsNearlyZero() ? GetActorForwardVector() : Aim;
			SetActorRotation(LungeDir.Rotation());
			SetState(ERatCatState::Lunge, LungeTime);
		}
		break;
	}
	case ERatCatState::Lunge:
		GetCharacterMovement()->MaxWalkSpeed = LungeSpeed;
		AddMovementInput(LungeDir);
		CatchRats();
		if (State == ERatCatState::Lunge && Now >= StateUntil)
		{
			// errou o bote: fica um instante parado e só volta a caçar depois
			NextHuntAllowed = Now + 3.0;
			Prey.Reset();
			SetState(ERatCatState::Recover, 1.5f);
		}
		break;
	case ERatCatState::Recover:
		if (Now >= StateUntil)
		{
			SetState(ERatCatState::Patrol);
		}
		break;
	case ERatCatState::Scared:
		MoveAlong(ChaseSpeed, Dt);
		if (Now >= StateUntil)
		{
			SetState(ERatCatState::Patrol);
		}
		break;
	}
}

// ============================================================================ visual

void ARatCat::UpdateVisual(float Dt)
{
	AnimTime += Dt;
	VisualPounce = FMath::Max(0.f, VisualPounce - Dt * 1.8f);
	// velocidade e giro suavizados (a animação não dá tranco quando o gato acelera, freia ou vira)
	SmoothSpeed = FMath::FInterpTo(SmoothSpeed, GetVelocity().Size2D(), Dt, 6.f);
	const float Speed = SmoothSpeed;
	const float Yaw = GetActorRotation().Yaw;
	const float YawRate = Dt > KINDA_SMALL_NUMBER ? FMath::FindDeltaAngleDegrees(LastYaw, Yaw) / Dt : 0.f;
	LastYaw = Yaw;
	SmoothYawRate = FMath::FInterpTo(SmoothYawRate, FMath::Clamp(YawRate, -400.f, 400.f), Dt, 8.f);
	// troca de pose (andar <-> sentar/dormir/bote): um amassadinho rápido esconde o "pulo" de uma malha para outra
	if (LastVisualPose != static_cast<uint8>(Pose))
	{
		if (LastVisualPose != 255)
		{
			PoseSquash = 1.f;
		}
		LastVisualPose = static_cast<uint8>(Pose);
	}
	PoseSquash = FMath::Max(0.f, PoseSquash - Dt * 4.f);
	const float Squash = FMath::Sin(PoseSquash * PI) * 0.08f;
	// andando, correndo ou parado em pé: gato articulado (patas de verdade); bote/sentado/dormindo: pose inteira
	const bool bRig = (Pose == ERatCatPose::Walk || Pose == ERatCatPose::Stand) && RigBody && RigBody->GetStaticMesh();
	Body->SetVisibility(!bRig);
	RigRoot->SetVisibility(bRig, true);
	if (bRig)
	{
		UpdateRig(Dt, Speed);
		return;
	}
	FVector Offset(0.f, 0.f, -CatHalfHeight);
	FRotator Rot = FRotator::ZeroRotator;
	FVector Scale(1.f);
	switch (Pose)
	{
	case ERatCatPose::Walk:
	{
		// passo: sobe e desce e balança um pouco, no ritmo da velocidade
		const float Freq = FMath::Clamp(Speed / 70.f, 1.5f, 11.f);
		const float S = FMath::Sin(AnimTime * Freq);
		const float Amt = FMath::Clamp(Speed / ChaseSpeed, 0.15f, 1.f);
		Offset.Z += FMath::Abs(S) * 10.f * Amt;
		Rot.Roll = S * 2.2f * Amt;
		Rot.Pitch = FMath::Cos(AnimTime * Freq * 2.f) * 1.2f * Amt;
		break;
	}
	case ERatCatPose::Sit:
		Scale.Z = 1.f + 0.012f * FMath::Sin(AnimTime * 2.f);
		break;
	case ERatCatPose::Sleep:
		Scale = FVector(1.f + 0.008f * FMath::Sin(AnimTime * 1.4f), 1.f + 0.02f * FMath::Sin(AnimTime * 1.4f), 1.f + 0.025f * FMath::Sin(AnimTime * 1.4f));
		break;
	case ERatCatPose::Pounce:
	{
		// agachado tremendo de vontade; no bote estica para a frente
		const bool bLunging = Speed > ChaseSpeed * 1.2f;
		if (bLunging)
		{
			Scale = FVector(1.12f, 0.95f, 0.92f);
		}
		else
		{
			Scale = FVector(0.98f, 1.02f, 0.9f + 0.02f * FMath::Sin(AnimTime * 40.f));
		}
		break;
	}
	default:
		break;
	}
	Scale *= FVector(1.f + Squash, 1.f + Squash, 1.f - Squash);
	Rot.Roll += FMath::Clamp(-SmoothYawRate * 0.025f, -8.f, 8.f);
	Body->SetRelativeLocation(Offset);
	Body->SetRelativeRotation(Rot);
	Body->SetRelativeScale3D(Scale);
}

void ARatCat::UpdateRig(float Dt, float Speed)
{
	// Passo: andando, patas em diagonal (FL+BR / FR+BL); correndo, galope (dianteiras juntas, traseiras juntas)
	const float WalkT = FMath::Clamp(Speed / 260.f, 0.f, 1.f);
	RunBlend = FMath::FInterpTo(RunBlend, Speed > PatrolSpeed * 1.35f ? 1.f : 0.f, Dt, 5.f);
	const float Stride = FMath::Lerp(240.f, 360.f, RunBlend);              // cm por ciclo
	GaitPhase = FMath::Fmod(GaitPhase + Speed / Stride * 2.f * PI * Dt, 2.f * PI);
	const float P = GaitPhase;
	const float Amp = FMath::Lerp(24.f, 38.f, RunBlend) * WalkT;
	//                          FL     FR     BL      BR
	const float WalkOff[4] = { 0.f,   PI,    PI,     0.f };
	const float RunOff[4] = { 0.f,   0.35f, PI,     PI + 0.35f };
	static const FVector Pivots[4] = { FVector(80.22f, -51.59f, 176.82f), FVector(80.22f, 75.36f, 176.82f), FVector(-13.57f, -26.2f, 164.36f), FVector(-13.57f, 49.97f, 164.36f) };
	float LowestFoot = TNumericLimits<float>::Max();   // pata mais baixa (0 = chão), para o corpo não flutuar
	for (int32 i = 0; i < 4 && i < RigLegs.Num(); ++i)
	{
		const float Ph = FMath::Fmod(P + FMath::Lerp(WalkOff[i], RunOff[i], RunBlend), 2.f * PI);
		// passo de verdade: a pata fica ~60% do ciclo no chão indo para trás devagar e volta rápida pelo ar
		const float T = Ph / (2.f * PI);
		const float Stance = 0.6f;
		float Swing, Air;
		if (T < Stance)
		{
			const float A = T / Stance;                                    // apoiada: da frente para trás
			Swing = FMath::Lerp(1.f, -1.f, A);
			Air = 0.f;
		}
		else
		{
			const float A = (T - Stance) / (1.f - Stance);                 // no ar: volta para a frente (suavizada)
			Swing = FMath::Lerp(-1.f, 1.f, FMath::SmoothStep(0.f, 1.f, A));
			Air = FMath::Sin(A * PI);
		}
		const float Lift = Air * FMath::Lerp(9.f, 18.f, RunBlend) * WalkT;
		// "joelho": a pata encolhe um pouco no ar e no meio do apoio (recebe o peso)
		const float Knee = (0.07f * Air + 0.035f * (T < Stance ? FMath::Sin(T / Stance * PI) : 0.f)) * WalkT;
		RigLegs[i]->SetRelativeLocation(Pivots[i] + FVector(0.f, 0.f, Lift));
		RigLegs[i]->SetRelativeRotation(FRotator(Swing * Amp, 0.f, 0.f));
		RigLegs[i]->SetRelativeScale3D(FVector(1.f, 1.f, 1.f - Knee));
		LowestFoot = FMath::Min(LowestFoot, Pivots[i].Z + Lift - Pivots[i].Z * (1.f - Knee) * FMath::Cos(FMath::DegreesToRadians(Swing * Amp)));
	}
	// corpo: sobe e desce a cada passo; andando a frente e a traseira se alternam; no galope estica e encolhe
	const float Bob = FMath::Abs(FMath::Sin(P)) * FMath::Lerp(0.f, 8.f, RunBlend) * WalkT   // saltinho só no galope
		- (RigLegs.Num() > 0 ? FMath::Clamp(LowestFoot, 0.f, 60.f) : 0.f);                                  // pata de apoio no chão
	const float Rock = FMath::Sin(P) * FMath::Lerp(1.8f, 6.f, RunBlend) * WalkT;
	const float Roll = FMath::Sin(P) * 2.f * (1.f - RunBlend) * WalkT;
	const float Lean = FMath::Clamp(-SmoothYawRate * 0.03f, -9.f, 9.f) * FMath::Max(0.3f, WalkT);   // inclina para dentro da curva
	// parado: transfere o peso devagar de um lado para o outro e respira
	const float Idle = 1.f - WalkT;
	const float Shift = FMath::Sin(AnimTime * 0.7f) * 1.6f * Idle;
	const float Breath = 0.012f * FMath::Sin(AnimTime * 2.2f) * Idle;
	const float Stretch = 0.05f * FMath::Sin(P) * RunBlend * WalkT;
	const float Squash = FMath::Sin(PoseSquash * PI) * 0.08f;
	RigRoot->SetRelativeLocation(FVector(0.f, 0.f, -CatHalfHeight + Bob));
	RigBody->SetRelativeRotation(FRotator(Rock, FMath::Clamp(SmoothYawRate * 0.02f, -6.f, 6.f), Roll + Lean + Shift));
	RigBody->SetRelativeScale3D(FVector(1.f + Stretch + Squash, 1.f + Squash, 1.f + Breath - Stretch * 0.6f - Squash));
	// rabo: chega atrasado nas curvas (vai para o lado de fora), balança andando, enrola devagar parado
	TailLag = FMath::FInterpTo(TailLag, FMath::Clamp(-SmoothYawRate * 0.12f, -35.f, 35.f), Dt, 3.f);
	const float Sway = FMath::Sin(AnimTime * FMath::Lerp(1.3f, 4.f, WalkT)) * FMath::Lerp(16.f, 7.f, RunBlend)
		+ FMath::Sin(AnimTime * 0.45f + 1.3f) * 6.f * Idle;
	const float Curl = FMath::Sin(AnimTime * 0.9f) * 7.f * Idle;
	RigTail->SetRelativeRotation(FRotator(-14.f * RunBlend + 5.f * FMath::Sin(P * 2.f) * WalkT + Curl, Sway + TailLag, Lean * 0.5f));
}

void ARatCat::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		Think(DeltaSeconds);
	}
	UpdateVisual(DeltaSeconds);
}
