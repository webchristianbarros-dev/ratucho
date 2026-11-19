#include "Combat/RatProjectile.h"

#include "Characters/RatCharacter.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/RatPlayerController.h"
#include "RatuchoLog.h"
#include "UI/RatSfx.h"
#include "UObject/ConstructorHelpers.h"

ARatProjectile::ARatProjectile()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(60.f);

	Collision = CreateDefaultSubobject<USphereComponent>(TEXT("Collision"));
	Collision->InitSphereRadius(9.f);
	Collision->SetCollisionObjectType(ECC_WorldDynamic);
	Collision->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Collision->SetCollisionResponseToAllChannels(ECR_Ignore);
	Collision->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	Collision->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	Collision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Collision->SetCanEverAffectNavigation(false);
	RootComponent = Collision;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Collision);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Cyl.Succeeded())
	{
		Mesh->SetStaticMesh(Cyl.Object);
	}
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SolidMat(TEXT("/Game/Ratucho/Materials/Master/M_RatSolid.M_RatSolid"));
	if (SolidMat.Succeeded())
	{
		Mesh->SetMaterial(0, SolidMat.Object);
	}

	Trail = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Trail"));
	Trail->SetupAttachment(Collision);
	Trail->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Trail->SetCastShadow(false);
	Trail->SetRelativeRotation(FRotator(90.f, 0.f, 0.f)); // eixo do cilindro (Z) alinhado ao voo (X)
	Trail->SetRelativeScale3D(FVector(0.01f));
	if (Cyl.Succeeded())
	{
		Trail->SetStaticMesh(Cyl.Object);
	}
	if (SolidMat.Succeeded())
	{
		Trail->SetMaterial(0, SolidMat.Object);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CorkArt(TEXT("/Game/Ratucho/Assets/Weapons/SM_Cork.SM_Cork"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CapArt(TEXT("/Game/Ratucho/Assets/Weapons/SM_BottleCap.SM_BottleCap"));
	CorkMeshAsset = CorkArt.Object;
	CapMeshAsset = CapArt.Object;

	Movement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Movement"));
	Movement->SetUpdatedComponent(Collision);
	Movement->bRotationFollowsVelocity = true;
	Movement->bShouldBounce = false;
	// A velocidade inicial é dada em espaço de MUNDO (InitProjectile). Sem isso o componente aplica a rotação
	// de spawn de novo e o tiro sai com o dobro do ângulo (só acertava mirando no eixo X).
	Movement->bInitialVelocityInLocalSpace = false;
	Movement->InitialSpeed = 3600.f;
	Movement->MaxSpeed = 8000.f;
	Movement->ProjectileGravityScale = 0.35f;

	InitialLifeSpan = 2.f;
}

void ARatProjectile::InitProjectile(const FRatWeaponStats& Stats, ERatWeaponType Weapon, const FVector& Direction, AController* Shooter)
{
	ShooterController = Shooter;
	Damage = Stats.Damage;
	Collision->SetSphereRadius(Stats.ProjectileRadius);
	Movement->InitialSpeed = Stats.ProjectileSpeed;
	Movement->MaxSpeed = Stats.ProjectileSpeed * 1.5f;
	Movement->ProjectileGravityScale = Stats.ProjectileGravityScale;
	Movement->Velocity = Direction.GetSafeNormal() * Stats.ProjectileSpeed;
	InitialLifeSpan = Stats.MaxRange / FMath::Max(1.f, Stats.ProjectileSpeed);

	Visual.Weapon = Weapon;
	Visual.GravityScale = Stats.ProjectileGravityScale;
	Visual.Scale = Stats.ProjectileScale;
	Visual.Color = Stats.ProjectileColor;
}

void ARatProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(ARatProjectile, Visual, COND_InitialOnly);
}

void ARatProjectile::BeginPlay()
{
	Super::BeginPlay();

	if (APawn* Inst = GetInstigator())
	{
		Collision->IgnoreActorWhenMoving(Inst, true);
		// e o atirador também ignora o próprio projétil (senão a cápsula "trava" no tiro recém-saído)
		Inst->MoveIgnoreActorAdd(this);
	}
	if (HasAuthority())
	{
		Movement->OnProjectileStop.AddDynamic(this, &ARatProjectile::HandleStop);
	}
	else
	{
		// No cliente, o projétil só "anda"; quem decide o impacto é o servidor.
		Collision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	}
	ApplyVisual();
	if (ARatCharacter* Shooter = Cast<ARatCharacter>(GetInstigator()))
	{
		Shooter->NotifyFiredVisual(); // recuo da arma em todas as máquinas
	}

	const FVector Loc = GetActorLocation();
	RatSfx::PlayCue(this, Visual.Weapon == ERatWeaponType::CapBlaster ? ERatSfx::FireCaps : ERatSfx::FireSlingshot, &Loc);
	if (GetNetMode() != NM_DedicatedServer)
	{
		// clarão na saída da arma
		const FVector Dir = GetVelocity().GetSafeNormal();
		ARatImpactFX::SpawnBurst(GetWorld(), Loc, Dir, FLinearColor(1.f, 0.85f, 0.55f), 0.22f, 3, 260.f);
	}
}

void ARatProjectile::OnRep_Visual()
{
	ApplyVisual();
}

void ARatProjectile::ApplyVisual()
{
	Movement->ProjectileGravityScale = Visual.GravityScale;
	const bool bCaps = Visual.Weapon == ERatWeaponType::CapBlaster;
	if (UMaterialInstanceDynamic* TMID = Trail->CreateAndSetMaterialInstanceDynamic(0))
	{
		// rolha: rastro creme-dourado; tampinha: rastro laranja vivo
		TMID->SetVectorParameterValue(TEXT("Color"), bCaps ? FLinearColor(1.f, 0.4f, 0.08f) : FLinearColor(1.f, 0.7f, 0.22f));
		TMID->SetScalarParameterValue(TEXT("Emissive"), 6.f);
	}
	UStaticMesh* Art = bCaps ? CapMeshAsset : CorkMeshAsset;
	if (Art)
	{
		// Modelos do Blender (rolha / tampinha), tamanho ampliado para leitura em jogo.
		Mesh->SetStaticMesh(Art);
		Mesh->SetRelativeScale3D(FVector(bCaps ? 1.4f : 1.6f));
		Mesh->SetRelativeRotation(bCaps ? FRotator(90.f, 0.f, 0.f) : FRotator(-90.f, 0.f, 0.f));
		return;
	}
	Mesh->SetRelativeScale3D(Visual.Scale);
	Mesh->SetRelativeRotation(bCaps ? FRotator(0.f, 0.f, 0.f) : FRotator(90.f, 0.f, 0.f));
	if (UMaterialInstanceDynamic* MID = Mesh->CreateAndSetMaterialInstanceDynamic(0))
	{
		MID->SetVectorParameterValue(TEXT("Color"), Visual.Color);
	}
}

void ARatProjectile::PostNetReceiveVelocity(const FVector& NewVelocity)
{
	if (Movement)
	{
		Movement->Velocity = NewVelocity;
	}
}

void ARatProjectile::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Visual.Weapon == ERatWeaponType::CapBlaster && Mesh)
	{
		Mesh->AddLocalRotation(FRotator(0.f, 1440.f * DeltaSeconds, 0.f));
	}
	if (Trail && !bImpacted)
	{
		// Rastro cresce até ~140 cm nos primeiros instantes (não aparece "atrás" da arma) e segue o voo.
		TrailAge += DeltaSeconds;
		const float Len = FMath::Min(140.f, TrailAge * GetVelocity().Size() * 0.9f);
		const float Thick = Visual.Weapon == ERatWeaponType::CapBlaster ? 0.075f : 0.065f;
		Trail->SetRelativeScale3D(FVector(Thick, Thick, FMath::Max(0.01f, Len / 100.f)));
		Trail->SetRelativeLocation(FVector(-Len * 0.5f - 6.f, 0.f, 0.f));
	}
}

void ARatProjectile::HandleStop(const FHitResult& Hit)
{
	if (bImpacted)
	{
		return;
	}
	bImpacted = true;

	bool bHitRat = false;
	if (ARatCharacter* Rat = Cast<ARatCharacter>(Hit.GetActor()))
	{
		AController* InstController = ShooterController.Get();
		FPointDamageEvent Event(Damage, Hit, GetVelocity().GetSafeNormal(), nullptr);
		const float Applied = Rat->TakeDamage(Damage, Event, InstController, this);
		bHitRat = Applied > 0.f;
		if (bHitRat)
		{
			if (ARatPlayerController* PC = Cast<ARatPlayerController>(InstController))
			{
				PC->ClientHitConfirmed(Rat->IsDead());
			}
		}
	}

	MulticastImpact(Hit.ImpactPoint, Hit.ImpactNormal, bHitRat);
	SetActorHiddenInGame(true);
	Collision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetLifeSpan(0.1f);
}

void ARatProjectile::MulticastImpact_Implementation(FVector_NetQuantize Location, FVector_NetQuantizeNormal Normal, bool bHitRat)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	bImpacted = true;
	SetActorHiddenInGame(true);
	const FVector Loc = Location;
	RatSfx::PlayCue(this, bHitRat ? ERatSfx::HitRat : ERatSfx::HitWorld, &Loc);
	if (bHitRat)
	{
		ARatImpactFX::SpawnBurst(GetWorld(), Loc, Normal, FLinearColor(1.f, 0.3f, 0.15f), 0.9f, 9, 420.f);
	}
	else
	{
		const bool bCaps = Visual.Weapon == ERatWeaponType::CapBlaster;
		ARatImpactFX::SpawnBurst(GetWorld(), Loc, Normal, bCaps ? FLinearColor(1.f, 0.6f, 0.2f) : FLinearColor(1.f, 0.92f, 0.7f), 0.45f, 6, 320.f);
	}
}

// ============================================================================

ARatImpactFX::ARatImpactFX()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	RootComponent = Mesh;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (Sphere.Succeeded())
	{
		Mesh->SetStaticMesh(Sphere.Object);
	}
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SolidMat(TEXT("/Game/Ratucho/Materials/Master/M_RatSolid.M_RatSolid"));
	if (SolidMat.Succeeded())
	{
		Mesh->SetMaterial(0, SolidMat.Object);
	}
	InitialLifeSpan = 0.4f;
}

void ARatImpactFX::Init(const FLinearColor& Color, float Size)
{
	MaxSize = Size;
	if (UMaterialInstanceDynamic* MID = Mesh->CreateAndSetMaterialInstanceDynamic(0))
	{
		MID->SetVectorParameterValue(TEXT("Color"), Color);
		MID->SetScalarParameterValue(TEXT("Emissive"), 2.f);
	}
	SetActorScale3D(FVector(0.05f));
}

void ARatImpactFX::MakeSpark(const FVector& InVelocity, float InLifetime, float InGravity)
{
	bSpark = true;
	Gravity = InGravity;
	Velocity = InVelocity;
	Lifetime = InLifetime;
	SetLifeSpan(InLifetime + 0.1f);
	SetActorScale3D(FVector(MaxSize));
}

void ARatImpactFX::SpawnBurst(UWorld* World, const FVector& Location, const FVector& Normal, const FLinearColor& Color, float FlashSize, int32 NumSparks, float SparkSpeed)
{
	if (!World)
	{
		return;
	}
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	const FVector N = Normal.IsNearlyZero() ? FVector::UpVector : Normal.GetSafeNormal();
	const FVector At = Location + N * 4.f;
	if (ARatImpactFX* Flash = World->SpawnActor<ARatImpactFX>(At, FRotator::ZeroRotator, P))
	{
		Flash->Init(Color, FlashSize);
	}
	for (int32 i = 0; i < NumSparks; ++i)
	{
		if (ARatImpactFX* S = World->SpawnActor<ARatImpactFX>(At, FRotator::ZeroRotator, P))
		{
			S->Init(Color, FMath::FRandRange(0.05f, 0.09f));
			const FVector Dir = FMath::VRandCone(N, FMath::DegreesToRadians(65.f));
			S->MakeSpark(Dir * SparkSpeed * FMath::FRandRange(0.5f, 1.2f), FMath::FRandRange(0.25f, 0.45f));
		}
	}
}

void ARatImpactFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	if (bSpark)
	{
		Velocity.Z -= Gravity * DeltaSeconds;
		AddActorWorldOffset(Velocity * DeltaSeconds);
		const float A = FMath::Clamp(Age / Lifetime, 0.f, 1.f);
		SetActorScale3D(FVector(FMath::Max(0.005f, MaxSize * (1.f - A))));
		if (A >= 1.f)
		{
			Destroy();
		}
		return;
	}
	const float A = FMath::Clamp(Age / Lifetime, 0.f, 1.f);
	const float S = FMath::Lerp(0.05f, MaxSize, FMath::Sqrt(A)) * (1.f - A * 0.6f);
	SetActorScale3D(FVector(FMath::Max(0.01f, S)));
	if (A >= 1.f)
	{
		Destroy();
	}
}
