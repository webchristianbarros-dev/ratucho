#include "World/RatTunnel.h"

#include "Components/ArrowComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

ARatTunnel::ARatTunnel()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = false; // estático no mapa; a viagem é um teleporte do pawn (replicado pelo movimento)

	Trigger = CreateDefaultSubobject<UBoxComponent>(TEXT("Trigger"));
	Trigger->SetBoxExtent(FVector(70.f, 70.f, 60.f));
	Trigger->SetCollisionProfileName(TEXT("Trigger"));
	Trigger->SetCanEverAffectNavigation(false);
	RootComponent = Trigger;

	// "Boca" do buraco: meia-elipse escura, de pé, virada para +X (a frente do ator).
	Hole = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Hole"));
	Hole->SetupAttachment(Trigger);
	Hole->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Hole->SetCanEverAffectNavigation(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Cyl.Succeeded())
	{
		Hole->SetStaticMesh(Cyl.Object);
	}
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Dark(TEXT("/Game/Ratucho/Materials/Instances/MI_TunnelHole.MI_TunnelHole"));
	if (Dark.Succeeded())
	{
		Hole->SetMaterial(0, Dark.Object);
	}
	// cilindro deitado (eixo -> +X) com centro no chão: só a metade de cima aparece = arco de "toca de rato"
	Hole->SetRelativeLocation(FVector(-45.f, 0.f, -60.f));
	Hole->SetRelativeRotation(FRotator(90.f, 0.f, 0.f));
	Hole->SetRelativeScale3D(FVector(1.3f, 0.85f, 0.03f));

	ExitArrow = CreateDefaultSubobject<UArrowComponent>(TEXT("ExitArrow"));
	ExitArrow->SetupAttachment(Trigger);
	ExitArrow->SetRelativeLocation(FVector(40.f, 0.f, -20.f));
}

ARatTunnel* ARatTunnel::GetDestination() const
{
	TArray<ARatTunnel*> Net;
	for (ARatTunnel* T : TActorRange<ARatTunnel>(GetWorld()))
	{
		if (T && T->Network == Network)
		{
			Net.Add(T);
		}
	}
	if (Net.Num() < 2)
	{
		return nullptr;
	}
	Net.Sort([](const ARatTunnel& A, const ARatTunnel& B) { return A.Order < B.Order; });
	const int32 Me = Net.IndexOfByKey(this);
	return Net[(Me + 1) % Net.Num()];
}

FTransform ARatTunnel::GetExitTransform() const
{
	return FTransform(GetActorRotation(), ExitArrow->GetComponentLocation());
}

bool ARatTunnel::TravelServer(APawn* Rat)
{
	if (!HasAuthority() || !Rat || !Trigger->IsOverlappingActor(Rat))
	{
		return false;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (const double* Last = LastUse.Find(Rat); Last && Now - *Last < 1.2)
	{
		return false;
	}
	ARatTunnel* Dest = GetDestination();
	if (!Dest)
	{
		return false;
	}
	LastUse.Add(Rat, Now);
	Dest->LastUse.Add(Rat, Now);
	const FTransform Exit = Dest->GetExitTransform();
	FVector Loc = Exit.GetLocation();
	if (const ACharacter* C = Cast<ACharacter>(Rat))
	{
		Loc.Z += C->GetDefaultHalfHeight();
	}
	if (Rat->TeleportTo(Loc, Exit.Rotator(), false, false))
	{
		if (ACharacter* C = Cast<ACharacter>(Rat))
		{
			C->GetCharacterMovement()->StopMovementImmediately();
		}
		if (AController* PC = Rat->GetController())
		{
			PC->SetControlRotation(Exit.Rotator());
		}
		return true;
	}
	return false;
}
