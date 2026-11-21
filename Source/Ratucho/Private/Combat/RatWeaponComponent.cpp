#include "Combat/RatWeaponComponent.h"

#include "Camera/CameraComponent.h"
#include "Characters/RatCharacter.h"
#include "Combat/RatProjectile.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/RatuchoGameMode.h"
#include "Game/RatuchoGameState.h"
#include "Gameplay/RatVehicle.h"
#include "Net/UnrealNetwork.h"
#include "RatuchoLog.h"
#include "TimerManager.h"
#include "UI/RatSfx.h"

URatWeaponComponent::URatWeaponComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
	for (int32 i = 0; i < RatuchoDefaults::NumWeapons; ++i)
	{
		WeaponStats.Add(RatuchoDefaults::MakeWeaponStats(static_cast<ERatWeaponType>(i)));
	}
	ProjectileClass = ARatProjectile::StaticClass();
}

void URatWeaponComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(URatWeaponComponent, WeaponType);
	DOREPLIFETIME(URatWeaponComponent, Ammo);
	DOREPLIFETIME(URatWeaponComponent, bReloading);
	DOREPLIFETIME(URatWeaponComponent, ReloadStartServerTime);
}

const FRatWeaponStats& URatWeaponComponent::GetStats() const
{
	return GetStatsFor(WeaponType);
}

const FRatWeaponStats& URatWeaponComponent::GetStatsFor(ERatWeaponType Type) const
{
	const int32 I = static_cast<int32>(Type);
	if (WeaponStats.IsValidIndex(I))
	{
		return WeaponStats[I];
	}
	static const FRatWeaponStats Fallback = RatuchoDefaults::MakeWeaponStats(ERatWeaponType::CheesePistol);
	return WeaponStats.Num() > 0 ? WeaponStats[0] : Fallback;
}

ARatCharacter* URatWeaponComponent::GetRat() const
{
	return Cast<ARatCharacter>(GetOwner());
}

float URatWeaponComponent::GetReloadProgress() const
{
	if (!bReloading)
	{
		return 1.f;
	}
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	const double Now = GS ? GS->GetServerWorldTimeSeconds() : 0.0;
	return FMath::Clamp(static_cast<float>((Now - ReloadStartServerTime) / FMath::Max(0.01f, GetStats().ReloadTime)), 0.f, 1.f);
}

void URatWeaponComponent::ServerSetWeapon(ERatWeaponType NewType)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	WeaponType = NewType;
	ServerResetState();
	Ammo = GetStats().MagazineSize;
	OnRep_WeaponType();
}

void URatWeaponComponent::OnRep_WeaponType()
{
	if (ARatCharacter* Rat = GetRat())
	{
		Rat->UpdateWeaponVisual(WeaponType);
		if (Rat->IsLocallyControlled() && !Rat->IsBotControlled() && Rat->HasActorBegunPlay())
		{
			RatSfx::PlayCue(Rat, ERatSfx::WeaponSwitch);
		}
	}
}

void URatWeaponComponent::ServerResetState()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(BurstTimer);
		World->GetTimerManager().ClearTimer(ReloadTimer);
	}
	PendingBurstShots = 0;
	bReloading = false;
	bTriggerHeld = false;
}

void URatWeaponComponent::SetTriggerHeld(bool bHeld)
{
	bTriggerHeld = bHeld;
	if (!bHeld)
	{
		bDryClicked = false;
	}
}

void URatWeaponComponent::RequestReload()
{
	if (Ammo < GetStats().MagazineSize && !bReloading)
	{
		ServerReload();
	}
}

void URatWeaponComponent::ServerReload_Implementation()
{
	if (!bReloading && Ammo < GetStats().MagazineSize)
	{
		StartReload();
	}
}

FVector URatWeaponComponent::GetMuzzleLocation() const
{
	const ARatCharacter* Rat = GetRat();
	if (!Rat)
	{
		return FVector::ZeroVector;
	}
	// Saída na frente/direita do rato, à altura do peito, alinhada à mira (yaw de controle).
	const FRotator Yaw(0.f, Rat->GetBaseAimRotation().Yaw, 0.f);
	const FVector Fixed = Rat->GetActorLocation() + Yaw.RotateVector(FVector(45.f, 22.f, 18.f));
	// Se a arma está na mão (perto da posição esperada), o tiro sai dela — fica coerente com o que se vê.
	if (const UStaticMeshComponent* W = Rat->WeaponMesh)
	{
		if (W->IsVisible() && W->GetStaticMesh())
		{
			// boca do cano da arma na mão (ponto medido na malha da arma)
			const FVector FromGun = W->GetComponentTransform().TransformPosition(RatuchoDefaults::WeaponArt(WeaponType).Muzzle);
			if (FVector::DistSquared(FromGun, Fixed) < FMath::Square(70.f))
			{
				return FromGun;
			}
		}
	}
	return Fixed;
}

FVector URatWeaponComponent::ComputeLocalAimTarget() const
{
	const ARatCharacter* Rat = GetRat();
	if (!Rat || !Rat->FollowCamera)
	{
		return GetMuzzleLocation() + Rat->GetActorForwardVector() * 1000.f;
	}
	// Mira onde a câmera aponta: traça do centro da tela e mira o ponto atingido.
	const FVector CamLoc = Rat->FollowCamera->GetComponentLocation();
	const FVector CamDir = Rat->FollowCamera->GetForwardVector();
	// Começa o traço na altura do rato (nem antes — acertaria o que está atrás — nem depois, se a câmera encolheu).
	const float AlongToRat = FMath::Max(0.f, FVector::DotProduct(Rat->GetActorLocation() - CamLoc, CamDir));
	const FVector TraceStart = CamLoc + CamDir * (AlongToRat + 10.f);
	const FVector TraceEnd = CamLoc + CamDir * GetStats().MaxRange;
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RatAim), false, Rat);
	FVector Target = TraceEnd;
	if (GetWorld()->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_Visibility, Params))
	{
		Target = Hit.ImpactPoint;
	}

	// Ajuda de mira: um rato inimigo visível a poucos graus da mira puxa o tiro para o corpo dele, já
	// adiantando o movimento (o rato é pequeno e rápido; sem isto quase ninguém acertava).
	const float AssistDeg = Rat->IsAiming() ? 3.f : 5.f;
	const float CosLimit = FMath::Cos(FMath::DegreesToRadians(AssistDeg));
	const ARatCharacter* Best = nullptr;
	float BestCos = CosLimit;
	FVector BestPoint = FVector::ZeroVector;
	for (TActorIterator<ARatCharacter> It(GetWorld()); It; ++It)
	{
		const ARatCharacter* Other = *It;
		if (Other == Rat || Other->IsDead())
		{
			continue;
		}
		const FVector Center = Other->GetActorLocation() + FVector(0.f, 0.f, 10.f);
		const FVector To = Center - CamLoc;
		const float Dist = To.Size();
		if (Dist > GetStats().MaxRange || FVector::DotProduct(To, CamDir) < AlongToRat)
		{
			continue;
		}
		const float C = FVector::DotProduct(To / Dist, CamDir);
		if (C <= BestCos)
		{
			continue;
		}
		FHitResult Block;
		FCollisionQueryParams VisParams(SCENE_QUERY_STAT(RatAimAssist), false, Rat);
		VisParams.AddIgnoredActor(Other);
		if (GetWorld()->LineTraceSingleByChannel(Block, TraceStart, Center, ECC_Visibility, VisParams))
		{
			continue;                              // atrás de um móvel: não ajuda
		}
		BestCos = C; Best = Other; BestPoint = Center;
	}
	if (Best)
	{
		const bool bInstant = WeaponType == ERatWeaponType::CheesePistol || WeaponType == ERatWeaponType::Rifle;
		const float FlightTime = bInstant ? 0.f : FVector::Dist(GetMuzzleLocation(), BestPoint) / FMath::Max(1.f, GetStats().ProjectileSpeed);
		Target = BestPoint + Best->GetVelocity() * FlightTime * 0.85f;
	}
	return Target;
}

FVector URatWeaponComponent::BallisticDirection(const FVector& From, const FVector& Target) const
{
	const FRatWeaponStats& S = GetStats();
	const FVector D = Target - From;
	const float G = 980.f * S.ProjectileGravityScale;
	const float V = FMath::Max(1.f, S.ProjectileSpeed);
	const float X = D.Size2D();
	if (G < 1.f || X < 1.f)
	{
		return D.GetSafeNormal();
	}
	// arco baixo que passa exatamente pelo alvo: tan(a) = (v² - sqrt(v⁴ - g(gx² + 2yv²))) / (gx)
	const float Y = D.Z;
	const float V2 = V * V;
	const float Disc = V2 * V2 - G * (G * X * X + 2.f * Y * V2);
	const float Ang = Disc >= 0.f ? FMath::Atan((V2 - FMath::Sqrt(Disc)) / (G * X)) : FMath::DegreesToRadians(45.f);
	const FVector H = FVector(D.X, D.Y, 0.f).GetSafeNormal();
	return (H * FMath::Cos(Ang) + FVector::UpVector * FMath::Sin(Ang)).GetSafeNormal();
}

bool URatWeaponComponent::CanFireNow(double Now) const
{
	const ARatCharacter* Rat = GetRat();
	if (!Rat || Rat->IsDead() || bReloading || Ammo <= 0 || PendingBurstShots > 0)
	{
		return false;
	}
	// Mãos ocupadas segurando o queijo: não atira (pode jogar o queijo com G).
	if (Rat->IsCarryingCheese())
	{
		return false;
	}
	if (const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>())
	{
		if (GS->Phase != ERatMatchPhase::InProgress)
		{
			return false;
		}
	}
	// Tolerância de 15% para jitter de rede.
	return Now - LastServerFireTime >= GetStats().FireInterval * 0.85f;
}

void URatWeaponComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	ARatCharacter* Rat = GetRat();
	if (!Rat || !Rat->IsLocallyControlled() || Rat->IsBotControlled())
	{
		return;
	}
	if (!bTriggerHeld || Rat->IsDead() || Rat->IsCarryingCheese())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - LastLocalFireTime < GetStats().FireInterval)
	{
		return;
	}
	if (Ammo <= 0)
	{
		// gatilho no vazio: um clique por aperto (avisa que acabou a munição)
		if (!bDryClicked)
		{
			bDryClicked = true;
			RatSfx::PlayCue(Rat, ERatSfx::DryFire);
		}
		if (!bReloading)
		{
			RequestReload();
		}
		return;
	}
	if (bReloading)
	{
		return;
	}
	LastLocalFireTime = Now;
	Rat->NotifyLocalFired();
	ServerFire(ComputeLocalAimTarget());
}

void URatWeaponComponent::ServerFire_Implementation(FVector_NetQuantize10 AimTarget)
{
	ARatCharacter* Rat = GetRat();
	if (!Rat)
	{
		return;
	}
	// Alvo plausível: à frente de onde o rato está olhando (visto do servidor) e dentro do alcance.
	const FVector Eye = Rat->GetActorLocation() + FVector(0.f, 0.f, 40.f);
	const FVector ControlDir = Rat->GetBaseAimRotation().Vector();
	FVector Target = AimTarget;
	const FVector ToT = Target - Eye;
	const bool bBad = ToT.Size() > GetStats().MaxRange * 1.3f
		|| (ToT.Size() > 150.f && FVector::DotProduct(ToT.GetSafeNormal(), ControlDir) < FMath::Cos(FMath::DegreesToRadians(MaxAimDeviationDegrees + 15.f)));
	if (bBad)
	{
		Target = Eye + ControlDir * GetStats().MaxRange; // rejeita o pedido suspeito e mira para onde o servidor vê
	}
	FireAtTarget(Target);
}

bool URatWeaponComponent::FireFromServer(const FVector& AimDirection)
{
	// bots: mira numa direção -> vira um ponto à frente
	return FireAtTarget(GetMuzzleLocation() + AimDirection.GetSafeNormal() * GetStats().MaxRange);
}

bool URatWeaponComponent::FireAtTarget(const FVector& AimTarget)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return false;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (!CanFireNow(Now))
	{
		return false;
	}
	LastServerFireTime = Now;
	PendingBurstTarget = AimTarget;
	PendingBurstShots = GetStats().ShotsPerTrigger;
	FireBurstShot();
	return true;
}

void URatWeaponComponent::FireBurstShot()
{
	ARatCharacter* Rat = GetRat();
	if (!Rat || Rat->IsDead() || Ammo <= 0 || PendingBurstShots <= 0)
	{
		PendingBurstShots = 0;
		if (Ammo <= 0 && Rat && !Rat->IsDead())
		{
			StartReload();
		}
		return;
	}

	// todos os tiros da rajada vão para o mesmo ponto da mira
	SpawnProjectile(PendingBurstTarget);
	--Ammo;
	--PendingBurstShots;

	if (PendingBurstShots > 0 && Ammo > 0)
	{
		GetWorld()->GetTimerManager().SetTimer(BurstTimer, this, &URatWeaponComponent::FireBurstShot, FMath::Max(0.01f, GetStats().BurstShotInterval), false);
	}
	else
	{
		PendingBurstShots = 0;
		if (Ammo <= 0)
		{
			StartReload();
		}
	}
}

void URatWeaponComponent::SpawnProjectile(const FVector& AimTarget)
{
	ARatCharacter* Rat = GetRat();
	if (!Rat || !ProjectileClass)
	{
		return;
	}
	const FRatWeaponStats& S = GetStats();
	const FVector Muzzle = GetMuzzleLocation();
	// mirando (botão direito): espalha bem menos; o rifle mirando é perfeito
	const float SpreadMul = Rat->IsAiming() ? (WeaponType == ERatWeaponType::Rifle ? 0.f : 0.5f) : 1.f;
	const FVector Dir = FMath::VRandCone(BallisticDirection(Muzzle, AimTarget), FMath::DegreesToRadians(S.SpreadDegrees * SpreadMul));
	UE_LOG(LogRatucho, Verbose, TEXT("[Fire] %s rat=%s muzzle=%s dir=%s aimYaw=%.0f"), *Rat->GetName(),
		*Rat->GetActorLocation().ToCompactString(), *Muzzle.ToCompactString(), *Dir.ToCompactString(), Rat->GetBaseAimRotation().Yaw);

	// Pistola e rifle: tiro instantâneo como num FPS (acerta onde a mira está na hora do disparo).
	// O projétil vira só o traçante visual. Ketchup e gosma continuam projéteis com arco.
	const bool bHitscan = WeaponType == ERatWeaponType::CheesePistol || WeaponType == ERatWeaponType::Rifle;
	if (bHitscan)
	{
		const FVector Straight = (AimTarget - Muzzle).GetSafeNormal();
		const FVector HDir = FMath::VRandCone(Straight.IsNearlyZero() ? Dir : Straight, FMath::DegreesToRadians(S.SpreadDegrees * SpreadMul));
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RatHitscan), false, Rat);
		if (ARatVehicle* V = Rat->GetDrivenVehicle())
		{
			Q.AddIgnoredActor(V);
		}
		FCollisionObjectQueryParams O;
		O.AddObjectTypesToQuery(ECC_WorldStatic);
		O.AddObjectTypesToQuery(ECC_WorldDynamic);
		O.AddObjectTypesToQuery(ECC_Pawn);
		O.AddObjectTypesToQuery(ECC_PhysicsBody);
		O.AddObjectTypesToQuery(ECC_Vehicle);
		FHitResult Hit;
		const FVector End = Muzzle + HDir * S.MaxRange;
		// raio pequeno de tolerância (rato é alvo pequeno); paredes contam do mesmo jeito
		const bool bHit = GetWorld()->SweepSingleByObjectType(Hit, Muzzle, End, FQuat::Identity, O, FCollisionShape::MakeSphere(HitscanRadius), Q);
		if (bHit)
		{
			ARatProjectile::ApplyDirectHit(Hit, S.Damage, HDir, WeaponType, Rat->GetController(), Rat);
		}
		ARatProjectile* T = GetWorld()->SpawnActorDeferred<ARatProjectile>(ProjectileClass, FTransform(HDir.Rotation(), Muzzle), Rat, Rat, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (T)
		{
			FRatWeaponStats TS = S;
			TS.ProjectileGravityScale = 0.f;
			TS.ProjectileSpeed = FMath::Max(S.ProjectileSpeed, 30000.f);
			TS.MaxRange = bHit ? FMath::Max(50.f, Hit.Distance + 60.f) : S.MaxRange;
			T->InitProjectile(TS, WeaponType, HDir, Rat->GetController());
			T->MakeCosmetic();
			T->FinishSpawning(FTransform(HDir.Rotation(), Muzzle));
		}
		return;
	}

	ARatProjectile* P = GetWorld()->SpawnActorDeferred<ARatProjectile>(ProjectileClass, FTransform(Dir.Rotation(), Muzzle), Rat, Rat, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (P)
	{
		P->InitProjectile(S, WeaponType, Dir, Rat->GetController());
		P->FinishSpawning(FTransform(Dir.Rotation(), Muzzle));
	}
}

void URatWeaponComponent::StartReload()
{
	if (bReloading)
	{
		return;
	}
	bReloading = true;
	PlayReloadSound(true);   // servidor/host (os clientes tocam no OnRep)
	const AGameStateBase* GS = GetWorld()->GetGameState();
	ReloadStartServerTime = GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : 0.f;
	GetWorld()->GetTimerManager().SetTimer(ReloadTimer, this, &URatWeaponComponent::FinishReload, FMath::Max(0.05f, GetStats().ReloadTime), false);
}

void URatWeaponComponent::FinishReload()
{
	bReloading = false;
	Ammo = GetStats().MagazineSize;
	PlayReloadSound(false);
}

void URatWeaponComponent::OnRep_Reloading()
{
	PlayReloadSound(bReloading);
}

void URatWeaponComponent::PlayReloadSound(bool bStart) const
{
	const ARatCharacter* Rat = GetRat();
	if (!Rat || Rat->IsDead() || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const ERatSfx Cue = bStart ? ERatSfx::Reload : ERatSfx::ReloadDone;
	if (Rat->IsLocallyControlled() && !Rat->IsBotControlled())
	{
		RatSfx::PlayCue(Rat, Cue);
	}
	else
	{
		const FVector L = Rat->GetActorLocation();
		RatSfx::PlayCue(Rat, Cue, &L, 1.f, 0.7f);
	}
}
