#include "Combat/RatProjectile.h"

#include "AI/RatCat.h"
#include "Gameplay/RatVehicle.h"
#include "Characters/RatCharacter.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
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

	// RATAZANA: projétil próprio de cada arma (bala de queijo, bala metálica, bola azul, gosma)
	static ConstructorHelpers::FObjectFinder<UStaticMesh> P0(RatuchoDefaults::WeaponArt(ERatWeaponType::CheesePistol).ProjectilePath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> P1(RatuchoDefaults::WeaponArt(ERatWeaponType::Rifle).ProjectilePath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> P2(RatuchoDefaults::WeaponArt(ERatWeaponType::KetchupCannon).ProjectilePath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> P3(RatuchoDefaults::WeaponArt(ERatWeaponType::GooGun).ProjectilePath);
	ProjectileMeshes = { P0.Object, P1.Object, P2.Object, P3.Object };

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
	SplashRadius = Stats.SplashRadius;
	SplashDamage = Stats.SplashDamage;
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
		if (const ARatCharacter* RC = Cast<ARatCharacter>(Inst))
		{
			if (ARatVehicle* V = RC->GetDrivenVehicle())
			{
				Collision->IgnoreActorWhenMoving(V, true); // atirando de cima do veículo: não acerta o próprio carro
			}
		}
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
	// som de tiro por arma; quem atirou ouve em 2D (sempre claro), os outros ouvem no lugar do tiro
	ERatSfx Cue = ERatSfx::FirePistol;
	switch (Visual.Weapon)
	{
	case ERatWeaponType::Rifle:         Cue = ERatSfx::FireRifle; break;
	case ERatWeaponType::KetchupCannon: Cue = ERatSfx::FireKetchup; break;
	case ERatWeaponType::GooGun:        Cue = ERatSfx::FireGoo; break;
	default: break;
	}
	const APawn* ShooterPawn = Cast<APawn>(GetInstigator());
	const float PitchJitter = FMath::FRandRange(0.94f, 1.06f);
	if (ShooterPawn && ShooterPawn->IsLocallyControlled())
	{
		RatSfx::PlayCue(this, Cue, nullptr, PitchJitter, 0.8f);
	}
	else
	{
		RatSfx::PlayCue(this, Cue, &Loc, PitchJitter, 1.f);
	}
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
	const FRatWeaponArt& Art = RatuchoDefaults::WeaponArt(Visual.Weapon);
	if (UMaterialInstanceDynamic* TMID = Trail->CreateAndSetMaterialInstanceDynamic(0))
	{
		TMID->SetVectorParameterValue(TEXT("Color"), Art.Trail);
		TMID->SetScalarParameterValue(TEXT("Emissive"), 6.f);
	}
	const int32 I = static_cast<int32>(Visual.Weapon);
	if (ProjectileMeshes.IsValidIndex(I) && ProjectileMeshes[I])
	{
		// malha com a ponta em +X (direção do voo), origem no centro
		Mesh->SetStaticMesh(ProjectileMeshes[I]);
		Mesh->SetRelativeScale3D(FVector(Art.ProjectileScale));
		Mesh->SetRelativeRotation(FRotator::ZeroRotator);
		return;
	}
	Mesh->SetRelativeScale3D(Visual.Scale);
	Mesh->SetRelativeRotation(FRotator(90.f, 0.f, 0.f));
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
	if (Visual.Weapon == ERatWeaponType::KetchupCannon && Mesh)
	{
		Mesh->AddLocalRotation(FRotator(0.f, 0.f, 720.f * DeltaSeconds)); // bola gira no voo
	}
	if (Trail && !bImpacted)
	{
		// Rastro cresce até ~140 cm nos primeiros instantes (não aparece "atrás" da arma) e segue o voo.
		TrailAge += DeltaSeconds;
		// rastro (traçante) proporcional à velocidade: as balas rápidas deixam um risco comprido
		const float MaxLen = FMath::Clamp(GetVelocity().Size() * 0.03f, 140.f, 650.f);
		const float Len = FMath::Min(MaxLen, TrailAge * GetVelocity().Size() * 0.9f);
		const float Thick = Visual.Weapon == ERatWeaponType::Rifle ? 0.035f : (Visual.Weapon == ERatWeaponType::KetchupCannon ? 0.09f : 0.065f);
		Trail->SetRelativeScale3D(FVector(Thick, Thick, FMath::Max(0.01f, Len / 100.f)));
		Trail->SetRelativeLocation(FVector(-Len * 0.5f - 6.f, 0.f, 0.f));
	}
}

bool ARatProjectile::ApplyDirectHit(const FHitResult& Hit, float Damage, const FVector& Dir, ERatWeaponType Weapon, AController* Shooter, AActor* Causer)
{
	AActor* A = Hit.GetActor();
	if (!A || Damage <= 0.f)
	{
		return false;
	}
	if (ARatVehicle* Veh = Cast<ARatVehicle>(A))
	{
		FPointDamageEvent Event(Damage, Hit, Dir, nullptr);
		Veh->TakeDamage(Damage, Event, Shooter, Causer);
	}
	if (ARatCat* Cat = Cast<ARatCat>(A))
	{
		// tiro no gato: não fere, mas assusta (muitos tiros = ele foge)
		FPointDamageEvent Event(Damage, Hit, Dir, nullptr);
		Cat->TakeDamage(Damage, Event, Shooter, Causer);
	}
	ARatCharacter* Rat = Cast<ARatCharacter>(A);
	if (!Rat)
	{
		return false;
	}
	// tiro na cabeça: o rato tem a cabeça grande (do pescoço para cima ~ 40% da altura)
	const float HH = Rat->GetCapsuleComponent() ? Rat->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 40.f;
	const bool bHead = Hit.ImpactPoint.Z > Rat->GetActorLocation().Z + HH * 0.18f;
	const float Mul = bHead ? (Weapon == ERatWeaponType::Rifle ? 2.f : (Weapon == ERatWeaponType::CheesePistol ? 1.6f : 1.3f)) : 1.f;
	const float Amount = Damage * Mul;
	FPointDamageEvent Event(Amount, Hit, Dir, nullptr);
	Rat->SetPendingHitInfo(Weapon, bHead);
	const float Applied = Rat->TakeDamage(Amount, Event, Shooter, Causer);
	if (Applied > 0.f)
	{
		if (ARatPlayerController* PC = Cast<ARatPlayerController>(Shooter))
		{
			PC->ClientHitConfirmed(Rat->IsDead(), Applied, bHead, Hit.ImpactPoint);
		}
		return true;
	}
	return false;
}

void ARatProjectile::HandleStop(const FHitResult& Hit)
{
	if (bImpacted)
	{
		return;
	}
	bImpacted = true;

	AController* InstController = ShooterController.Get();
	ARatCharacter* Direct = Cast<ARatCharacter>(Hit.GetActor());
	if (bCosmetic)
	{
		// traçante do tiro instantâneo: só o efeito no ponto de impacto
		MulticastImpact(Hit.ImpactPoint, Hit.ImpactNormal, Direct != nullptr);
		SetActorHiddenInGame(true);
		Collision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SetLifeSpan(0.1f);
		return;
	}
	bool bHitRat = ApplyDirectHit(Hit, Damage, GetVelocity().GetSafeNormal(), Visual.Weapon, InstController, this);
	// estouro em área (canhão de ketchup): atinge quem está perto e sem parede no meio; o atirador não se fere
	if (SplashRadius > 0.f && SplashDamage > 0.f)
	{
		const FVector C = Hit.ImpactPoint + Hit.ImpactNormal * 10.f;
		for (ARatCharacter* R : TActorRange<ARatCharacter>(GetWorld()))
		{
			if (!R || R == Direct || R == GetInstigator() || R->IsDead())
			{
				continue;
			}
			const float D = FVector::Dist(R->GetActorLocation(), C);
			if (D > SplashRadius)
			{
				continue;
			}
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RatSplash), false, this);
			Q.AddIgnoredActor(R);
			if (GetWorld()->LineTraceTestByChannel(C, R->GetActorLocation(), ECC_Visibility, Q))
			{
				continue;
			}
			const float Amount = SplashDamage * FMath::Lerp(1.f, 0.3f, D / SplashRadius);
			FPointDamageEvent Event(Amount, Hit, (R->GetActorLocation() - C).GetSafeNormal(), nullptr);
			R->SetPendingHitInfo(Visual.Weapon, false);
			if (R->TakeDamage(Amount, Event, InstController, this) > 0.f)
			{
				bHitRat = true;
				if (ARatPlayerController* PC = Cast<ARatPlayerController>(InstController))
				{
					PC->ClientHitConfirmed(R->IsDead(), Amount, false, R->GetActorLocation() + FVector(0.f, 0.f, 40.f));
				}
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
	const FRatWeaponArt& Art = RatuchoDefaults::WeaponArt(Visual.Weapon);
	if (Visual.Weapon == ERatWeaponType::KetchupCannon)
	{
		RatSfx::PlayCue(this, ERatSfx::Explosion, &Loc);
		// estouro grande (mostra a área de dano)
		ARatImpactFX::SpawnBurst(GetWorld(), Loc, Normal, FLinearColor(0.35f, 0.6f, 1.f), 2.6f, 14, 520.f);
	}
	if (bHitRat)
	{
		ARatImpactFX::SpawnBurst(GetWorld(), Loc, Normal, FLinearColor(1.f, 0.3f, 0.15f), 0.9f, 9, 420.f);
	}
	else
	{
		ARatImpactFX::SpawnBurst(GetWorld(), Loc, Normal, Art.Trail, 0.45f, 6, 320.f);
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
	// clarão aditivo de borda suave (Tools/Unreal/make_fx_glow.py); sem ele cai na esfera sólida antiga
	GlowMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Ratucho/Materials/Master/M_RatFXGlow.M_RatFXGlow"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Mesh->SetTranslucentSortPriority(10);
	InitialLifeSpan = 0.4f;
}

void ARatImpactFX::Init(const FLinearColor& Color, float Size)
{
	MaxSize = Size;
	if (GlowMat)
	{
		Mesh->SetMaterial(0, GlowMat);
	}
	FxMID = Mesh->CreateAndSetMaterialInstanceDynamic(0);
	if (FxMID)
	{
		FxMID->SetVectorParameterValue(TEXT("Color"), Color);
		FxMID->SetScalarParameterValue(TEXT("Emissive"), GlowMat ? 4.f : 2.f);
		FxMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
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
	// com o brilho aditivo o clarão cresce e APAGA (antes encolhia uma bola sólida que tapava a tela)
	const float S = GlowMat ? FMath::Lerp(0.05f, MaxSize, FMath::Sqrt(A)) : FMath::Lerp(0.05f, MaxSize, FMath::Sqrt(A)) * (1.f - A * 0.6f);
	SetActorScale3D(FVector(FMath::Max(0.01f, S)));
	if (FxMID && GlowMat)
	{
		FxMID->SetScalarParameterValue(TEXT("Fade"), FMath::Square(1.f - A));
	}
	if (A >= 1.f)
	{
		Destroy();
	}
}
