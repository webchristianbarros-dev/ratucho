#include "AI/RatBotController.h"

#include "AI/RatCat.h"
#include "Gameplay/RatVehicle.h"
#include "NavigationPath.h"
#include "Characters/RatCharacter.h"
#include "Characters/RatMovementComponent.h"
#include "Combat/RatWeaponComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/RatuchoGameState.h"
#include "Gameplay/Cheese.h"
#include "Navigation/PathFollowingComponent.h"
#include "NavigationSystem.h"
#include "RatuchoLog.h"
#include "World/RatSpawnPoints.h"

ARatBotController::ARatBotController()
{
	bWantsPlayerState = true;
	PrimaryActorTick.bCanEverTick = true;
	bSetControlRotationFromPawnOrientation = false;
}

ARatCharacter* ARatBotController::GetRat() const
{
	return Cast<ARatCharacter>(GetPawn());
}

void ARatBotController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	Memory.Reset();
	CurrentTarget.Reset();
	Goal = ERatBotGoal::Idle;
	CurrentMoveDest = FVector(MAX_flt);
	LastProgressLocation = InPawn ? InPawn->GetActorLocation() : FVector::ZeroVector;
	LastProgressTime = GetWorld()->GetTimeSeconds();
	FlankSign = FMath::RandBool() ? 1.f : -1.f;
	NextThinkTime = GetWorld()->GetTimeSeconds() + FMath::FRandRange(0.f, ThinkInterval);
}

void ARatBotController::OnUnPossess()
{
	ClearFocus(EAIFocusPriority::Gameplay);
	Super::OnUnPossess();
}

void ARatBotController::NotifyDamagedBy(AController* Attacker)
{
	ARatCharacter* AttackerRat = Attacker ? Cast<ARatCharacter>(Attacker->GetPawn()) : nullptr;
	if (!AttackerRat || AttackerRat == GetRat())
	{
		return;
	}
	FEnemyMemory* M = FindMemory(AttackerRat);
	if (!M)
	{
		Memory.AddDefaulted();
		M = &Memory.Last();
		M->Rat = AttackerRat;
		M->FirstSeen = GetWorld()->GetTimeSeconds();
	}
	M->LastKnown = AttackerRat->GetActorLocation(); // sabe de onde veio o tiro
	M->LastSeen = GetWorld()->GetTimeSeconds();
}

ARatBotController::FEnemyMemory* ARatBotController::FindMemory(const ARatCharacter* Rat)
{
	return Memory.FindByPredicate([Rat](const FEnemyMemory& M) { return M.Rat.Get() == Rat; });
}

void ARatBotController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	ARatCharacter* Rat = GetRat();
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	if (!Rat || Rat->IsDead() || !GS || GS->Phase == ERatMatchPhase::Ended)
	{
		if (Rat)
		{
			Rat->SetCombatFacing(false);
		}
		StopMovement();
		ClearFocus(EAIFocusPriority::Gameplay);
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if (Now >= NextThinkTime)
	{
		NextThinkTime = Now + ThinkInterval;
		Think();
	}
	HandleCombat(CurrentTarget.Get(), DeltaSeconds);
	UpdateStuck(Rat, Now);
}

void ARatBotController::UpdateStuck(ARatCharacter* Self, double Now)
{
	if (!Self || Self->GetDrivenVehicle())
	{
		StuckCheckTime = Now;
		StuckCheckPos = Self ? Self->GetActorLocation() : FVector::ZeroVector;
		return;
	}
	if (Now < UnstickUntil)
	{
		Self->AddMovementInput(UnstickDir, 1.f);
		return;
	}
	if (Now < DirectSteerUntil)
	{
		const FVector To = (DirectSteerTarget - Self->GetActorLocation()).GetSafeNormal2D();
		if (!To.IsNearlyZero()) { Self->AddMovementInput(To, 1.f); }
	}
	if (Now - StuckCheckTime < 2.5)
	{
		return;
	}
	const FVector Pos = Self->GetActorLocation();
	const bool bWantsToMove = CurrentMoveDest.X < MAX_flt * 0.5f && FVector::Dist2D(Pos, CurrentMoveDest) > 200.f;
	const bool bStuck = bWantsToMove && FVector::Dist2D(Pos, StuckCheckPos) < 40.f;
	StuckCheckTime = Now;
	StuckCheckPos = Pos;
	if (!bStuck)
	{
		return;
	}
	// sai do canto: vai para o ponto de navegação mais próximo (nasceu fora da malha ou encalhou num móvel);
	// se já está na malha, anda direto para o destino com um desvio para o lado
	FVector Toward = CurrentMoveDest;
	if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		FNavLocation OnNav;
		if (Nav->ProjectPointToNavigation(Pos, OnNav, FVector(600.f, 600.f, 300.f)) && FVector::Dist2D(OnNav.Location, Pos) > 30.f)
		{
			Toward = OnNav.Location;
		}
	}
	FVector Dir = (Toward - Pos).GetSafeNormal2D();
	const FVector Side = FVector::CrossProduct(Dir, FVector::UpVector) * (FMath::RandBool() ? 1.f : -1.f);
	UnstickDir = (Dir + Side * FMath::FRandRange(0.3f, 0.8f)).GetSafeNormal2D();
	UnstickUntil = Now + 1.0;
	WanderUntil = 0.0;                         // escolhe outro passeio
	CurrentMoveDest = FVector(MAX_flt);         // força pedir um caminho novo
	StopMovement();
	UE_LOG(LogRatucho, Verbose, TEXT("[Bot] %s preso em %s: desencalhando"), *Self->GetName(), *Pos.ToCompactString());
}

void ARatBotController::Think()
{
	UpdatePerception();
	ARatCharacter* Target = PickTarget();
	CurrentTarget = Target;
	ChooseGoal(Target);
	ExecuteGoal(Target);

	// Preso? (sem progresso por 1,2 s enquanto tenta andar) -> pula e muda o rumo.
	ARatCharacter* Rat = GetRat();
	const double Now = GetWorld()->GetTimeSeconds();
	if (FVector::DistSquared(Rat->GetActorLocation(), LastProgressLocation) > FMath::Square(60.f))
	{
		LastProgressLocation = Rat->GetActorLocation();
		LastProgressTime = Now;
	}
	else if (Now - LastProgressTime > 1.2 && GetMoveStatus() == EPathFollowingStatus::Moving)
	{
		Rat->Jump();
		LastProgressTime = Now;
		WanderUntil = 0.0;
		CurrentMoveDest = FVector(MAX_flt);
		if (Goal == ERatBotGoal::Wander)
		{
			WanderDest = PickWanderPoint();
		}
	}
}

void ARatBotController::UpdatePerception()
{
	ARatCharacter* Self = GetRat();
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector Eye = Self->GetPawnViewLocation();
	const FVector Fwd = Self->GetActorForwardVector();
	const float CosFov = FMath::Cos(FMath::DegreesToRadians(SightHalfAngle));

	for (FEnemyMemory& M : Memory)
	{
		M.bVisibleNow = false;
	}

	for (ARatCharacter* Other : TActorRange<ARatCharacter>(GetWorld()))
	{
		if (!Other || Other == Self || Other->IsDead())
		{
			continue;
		}
		const FVector ToOther = Other->GetActorLocation() - Self->GetActorLocation();
		const float Dist = ToOther.Size();
		bool bPerceived = false;
		if (Dist <= HearingRange)
		{
			bPerceived = true; // muito perto: ouve/sente
		}
		else if (Dist <= SightRange && FVector::DotProduct(ToOther.GetSafeNormal(), Fwd) >= CosFov)
		{
			bPerceived = LineOfSightTo(Other, Eye);
		}
		if (!bPerceived)
		{
			continue;
		}
		FEnemyMemory* M = FindMemory(Other);
		if (!M)
		{
			Memory.AddDefaulted();
			M = &Memory.Last();
			M->Rat = Other;
			M->FirstSeen = Now;
		}
		else if (Now - M->LastSeen > 1.0)
		{
			M->FirstSeen = Now; // reapareceu: novo tempo de reação
		}
		M->bVisibleNow = true;
		M->LastSeen = Now;
		M->LastKnown = Other->GetActorLocation();
	}

	Memory.RemoveAll([this, Now](const FEnemyMemory& M)
	{
		return !M.Rat.IsValid() || M.Rat->IsDead() || Now - M.LastSeen > MemorySeconds;
	});
}

ARatCharacter* ARatBotController::PickTarget() const
{
	const ARatCharacter* Self = GetRat();
	ARatCharacter* Best = nullptr;
	float BestScore = -MAX_flt;
	for (const FEnemyMemory& M : Memory)
	{
		ARatCharacter* R = M.Rat.Get();
		if (!R || !M.bVisibleNow)
		{
			continue;
		}
		const float Dist = FVector::Dist(R->GetActorLocation(), Self->GetActorLocation());
		float Score = -Dist / 100.f;
		Score += (1.f - R->GetHealth() / R->GetMaxHealth()) * 40.f * Profile.Opportunism; // alvo fraco
		if (R->IsCarryingCheese())
		{
			Score += 30.f + 30.f * Profile.CheesePriority; // portador é alvo prioritário
		}
		if (R == CurrentTarget.Get())
		{
			Score += 8.f; // evita trocar de alvo a toda hora
		}
		if (Score > BestScore)
		{
			BestScore = Score;
			Best = R;
		}
	}
	return Best;
}

void ARatBotController::ChooseGoal(ARatCharacter* Target)
{
	ARatCharacter* Self = GetRat();
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	const ACheese* Cheese = GS ? GS->Cheese.Get() : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	const float HealthFrac = Self->GetHealth() / Self->GetMaxHealth();

	if (Self->IsCarryingCheese())
	{
		Goal = ERatBotGoal::HoldCheese;
		return;
	}
	if (Target && HealthFrac <= Profile.CautionHealth)
	{
		Goal = ERatBotGoal::Flee;
		return;
	}

	// "Parafuso": às vezes muda de ideia sem motivo.
	if (Now >= NextRandomSwitch)
	{
		NextRandomSwitch = Now + FMath::FRandRange(2.f, 5.f);
		if (FMath::FRand() < Profile.Unpredictability)
		{
			Goal = FMath::RandBool() ? ERatBotGoal::Fight : ERatBotGoal::GetCheese;
			return;
		}
	}

	if (Cheese && Cheese->IsFree())
	{
		const float DistCheese = FVector::Dist(Cheese->GetActorLocation(), Self->GetActorLocation());
		// Inimigo visível e bot agressivo: briga antes, a menos que o queijo esteja muito perto.
		if (Target && Profile.Aggression > Profile.CheesePriority + 0.25f && DistCheese > 800.f)
		{
			Goal = ERatBotGoal::Fight;
		}
		else
		{
			Goal = ERatBotGoal::GetCheese;
		}
		return;
	}
	if (Cheese && Cheese->GetCarrier() && Cheese->GetCarrier() != Self)
	{
		Goal = (Target && Target != Cheese->GetCarrier() && Profile.Aggression > 0.8f) ? ERatBotGoal::Fight : ERatBotGoal::ChaseCarrier;
		return;
	}
	Goal = Target ? ERatBotGoal::Fight : ERatBotGoal::Wander;
}

void ARatBotController::ExecuteGoal(ARatCharacter* Target)
{
	ARatCharacter* Self = GetRat();
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	const ACheese* Cheese = GS ? GS->Cheese.Get() : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();

	// Gato caçando por perto (ou atrás deste bot): larga tudo e foge dele.
	for (const ARatCat* Cat : TActorRange<ARatCat>(GetWorld()))
	{
		const float D = FVector::Dist2D(Cat->GetActorLocation(), Self->GetActorLocation());
		// calmo (andando/sentado/dormindo) só assusta bem de perto: senão ninguém chegava perto do queijo
		if ((Cat->IsHunting() && (Cat->GetPrey() == Self ? D < 2400.f : D < 900.f)) || D < 350.f)
		{
			if (Now > CatFleeUntil)
			{
				WanderDest = PickFleePoint(Cat->GetActorLocation());
				CatFleeUntil = Now + 1.5;
			}
			MoveTowards(WanderDest, 100.f);
			return;
		}
	}

	switch (Goal)
	{
	case ERatBotGoal::GetCheese:
		if (Cheese)
		{
			MoveTowards(Cheese->GetActorLocation(), 40.f);
		}
		break;

	case ERatBotGoal::ChaseCarrier:
		if (Cheese && Cheese->GetCarrier())
		{
			const ARatCharacter* Carrier = Cheese->GetCarrier();
			// Intercepta: mira à frente do portador; flanqueadores abrem pelo lado.
			FVector Dest = Carrier->GetActorLocation() + Carrier->GetVelocity() * 0.6f;
			if (Profile.FlankBias > 0.2f)
			{
				const FVector ToCarrier = (Dest - Self->GetActorLocation()).GetSafeNormal2D();
				const FVector Side = FVector::CrossProduct(ToCarrier, FVector::UpVector) * FlankSign;
				const float Dist = FVector::Dist2D(Dest, Self->GetActorLocation());
				Dest += Side * FMath::Min(600.f, Dist * 0.5f) * Profile.FlankBias;
			}
			MoveTowards(Dest, 120.f);
		}
		break;

	case ERatBotGoal::HoldCheese:
		// Portador: continua se movendo para longe das ameaças conhecidas.
		if (Now > WanderUntil || FVector::Dist2D(Self->GetActorLocation(), WanderDest) < 150.f)
		{
			WanderDest = PickCarrierHidePoint();
			WanderUntil = Now + FMath::FRandRange(3.f, 6.f);
		}
		MoveTowards(WanderDest, 100.f);
		break;

	case ERatBotGoal::Fight:
		if (Target)
		{
			const FVector ToTarget = Target->GetActorLocation() - Self->GetActorLocation();
			const float Dist = ToTarget.Size();
			const float Ideal = Self->GetWeapon()->GetStats().BotEngageRange * 0.55f;
			FVector Dest = Target->GetActorLocation();
			if (Dist < Ideal)
			{
				// Já está perto: anda de lado (strafe) para não ser alvo fácil.
				if (Now > StrafeUntil)
				{
					StrafeSign = FMath::RandBool() ? 1.f : -1.f;
					StrafeUntil = Now + FMath::FRandRange(0.8f, 1.6f);
				}
				const FVector Side = FVector::CrossProduct(ToTarget.GetSafeNormal2D(), FVector::UpVector) * StrafeSign;
				Dest = Self->GetActorLocation() + Side * 300.f - ToTarget.GetSafeNormal2D() * 80.f;
			}
			else if (Profile.FlankBias > 0.2f)
			{
				const FVector Side = FVector::CrossProduct(ToTarget.GetSafeNormal2D(), FVector::UpVector) * FlankSign;
				Dest += Side * 500.f * Profile.FlankBias;
			}
			MoveTowards(Dest, 80.f);
		}
		else
		{
			// Sem alvo visível: vai até a última posição lembrada.
			const FEnemyMemory* Latest = nullptr;
			for (const FEnemyMemory& M : Memory)
			{
				if (!Latest || M.LastSeen > Latest->LastSeen)
				{
					Latest = &M;
				}
			}
			if (Latest)
			{
				MoveTowards(Latest->LastKnown, 100.f);
			}
			else
			{
				Goal = ERatBotGoal::Wander;
			}
		}
		break;

	case ERatBotGoal::Flee:
		if (Target)
		{
			if (Now > WanderUntil)
			{
				WanderDest = PickFleePoint(Target->GetActorLocation());
				WanderUntil = Now + 2.5f;
			}
			MoveTowards(WanderDest, 100.f);
		}
		break;

	case ERatBotGoal::Wander:
	default:
		if (Now > WanderUntil || FVector::Dist2D(Self->GetActorLocation(), WanderDest) < 150.f)
		{
			WanderDest = PickWanderPoint();
			WanderUntil = Now + FMath::FRandRange(4.f, 8.f);
		}
		MoveTowards(WanderDest, 100.f);
		break;
	}

	// Corre quando está longe do destino ou fugindo/carregando o queijo.
	if (URatMovementComponent* Move = Self->GetRatMovement())
	{
		const bool bUrgent = Goal == ERatBotGoal::GetCheese || Goal == ERatBotGoal::ChaseCarrier || Goal == ERatBotGoal::Flee || Goal == ERatBotGoal::HoldCheese;
		Move->SetSprinting(bUrgent && FVector::Dist(Self->GetActorLocation(), CurrentMoveDest) > 400.f);
	}
}

void ARatBotController::MoveTowards(const FVector& Dest, float Acceptance)
{
	const double Now = GetWorld()->GetTimeSeconds();
	ARatCharacter* Self = GetRat();
	// Dirigindo: o veículo vai até o destino (e sai perto dele ou se ficar preso)
	if (Self && Self->GetDrivenVehicle())
	{
		DriveTowards(Self->GetDrivenVehicle(), Dest, Acceptance);
		return;
	}
	// Longe do destino e com um veículo livre por perto: vai pegar o veículo
	if (Self && Now >= NextVehicleCheck)
	{
		NextVehicleCheck = Now + 1.0;
		WantedVehicle.Reset();
		const float DistDest = FVector::Dist2D(Self->GetActorLocation(), Dest);
		if (DistDest > 2200.f && Now - LastVehicleExit > 8.0 && FMath::FRand() < Profile.VehicleLove)
		{
			float Best = 1100.f;
			for (ARatVehicle* V : TActorRange<ARatVehicle>(GetWorld()))
			{
				const float D = FVector::Dist2D(V->GetActorLocation(), Self->GetActorLocation());
				if (!V->GetDriver() && !V->IsBroken() && D < Best && FVector::Dist2D(V->GetActorLocation(), Dest) < DistDest)
				{
					Best = D; WantedVehicle = V;
				}
			}
		}
	}
	if (ARatVehicle* V = WantedVehicle.Get())
	{
		if (V->GetDriver() || V->IsBroken())
		{
			WantedVehicle.Reset();
		}
		else if (V->CanEnter(Self))
		{
			StopMovement();
			V->ServerEnter(Self);
			WantedVehicle.Reset();
			DriveStuckSince = -1.0;
			return;
		}
		else
		{
			MoveToLocation(V->GetActorLocation(), 60.f, true, true, true, true, nullptr, true);
			CurrentMoveDest = V->GetActorLocation();
			LastMoveRequest = Now;
			return;
		}
	}
	// Perto do alvo (queijo encostado num móvel, fora da malha de navegação): vai reto até ele
	if (Self && FVector::Dist2D(Self->GetActorLocation(), Dest) < 400.f && FMath::Abs(Self->GetActorLocation().Z - Dest.Z) < 120.f)
	{
		DirectSteerTarget = Dest;
		DirectSteerUntil = Now + 0.3;
		CurrentMoveDest = Dest;
		return;
	}
	const bool bFarFromLast = FVector::DistSquared(Dest, CurrentMoveDest) > FMath::Square(150.f);
	if (bFarFromLast || Now - LastMoveRequest > 1.5 || GetMoveStatus() == EPathFollowingStatus::Idle)
	{
		CurrentMoveDest = Dest;
		LastMoveRequest = Now;
		if (MoveToLocation(Dest, Acceptance, true, true, true, true, nullptr, true) == EPathFollowingRequestResult::Failed)
		{
			// destino fora da malha: tenta o ponto andável mais perto dele; sem isso, vai reto
			FVector Alt = Dest;
			if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
			{
				FNavLocation OnNav;
				if (Nav->ProjectPointToNavigation(Dest, OnNav, FVector(500.f, 500.f, 300.f))) { Alt = OnNav.Location; }
			}
			if (MoveToLocation(Alt, Acceptance + 60.f, true, true, false, true, nullptr, true) == EPathFollowingRequestResult::Failed)
			{
				DirectSteerTarget = Dest;
				DirectSteerUntil = Now + 1.0;
			}
		}
	}
}

void ARatBotController::DriveTowards(ARatVehicle* V, const FVector& Dest, float Acceptance)
{
	ARatCharacter* Self = GetRat();
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector Loc = V->GetActorLocation();
	const float Dist = FVector::Dist2D(Loc, Dest);
	// chegou (ou vai brigar de perto): desce do veículo
	if (Dist < FMath::Max(Acceptance, 420.f) || (Goal == ERatBotGoal::Fight && Dist < 900.f))
	{
		V->ServerExit(false);
		LastVehicleExit = Now;
		return;
	}
	// caminho pelo navmesh (feito para o rato, serve para o carrinho pequeno): segue o próximo ponto
	if (Now >= NextDrivePath || DrivePath.Num() == 0)
	{
		NextDrivePath = Now + 0.5;
		DrivePath.Reset();
		if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
		{
			if (UNavigationPath* P = Nav->FindPathToLocationSynchronously(GetWorld(), Loc, Dest, Self))
			{
				for (int32 i = 1; i < P->PathPoints.Num(); ++i) { DrivePath.Add(P->PathPoints[i]); }
			}
		}
		if (DrivePath.Num() == 0) { DrivePath.Add(Dest); }
	}
	while (DrivePath.Num() > 1 && FVector::Dist2D(DrivePath[0], Loc) < 260.f)
	{
		DrivePath.RemoveAt(0);
	}
	const FVector To = (DrivePath[0] - Loc).GetSafeNormal2D();
	const float Ang = FMath::RadiansToDegrees(FMath::Atan2(FVector::CrossProduct(V->GetActorForwardVector(), To).Z, FVector::DotProduct(V->GetActorForwardVector(), To)));
	float Steer = FMath::Clamp(Ang / 40.f, -1.f, 1.f);
	float Throttle = FMath::Abs(Ang) < 70.f ? 1.f : 0.35f;
	// preso (parede/móvel): dá ré virando ao contrário por 1 s; preso de novo: desce
	if (FMath::Abs(V->GetSpeed()) < 60.f)
	{
		if (DriveStuckSince < 0.0) { DriveStuckSince = Now; }
	}
	else if (Now > ReverseUntil)
	{
		DriveStuckSince = -1.0;
	}
	if (DriveStuckSince >= 0.0 && Now - DriveStuckSince > 1.2 && Now > ReverseUntil)
	{
		if (++DriveStuckCount >= 3)
		{
			V->ServerExit(false);
			LastVehicleExit = Now;
			DriveStuckCount = 0;
			return;
		}
		ReverseUntil = Now + 1.0;
		DriveStuckSince = -1.0;
	}
	if (Now < ReverseUntil)
	{
		Throttle = -1.f;
		Steer = -Steer;
	}
	V->SetDriveInput(FVector2D(Steer, Throttle));
	V->SetDrift(FMath::Abs(Ang) > 75.f && V->GetSpeed() > 600.f);   // curva fechada em alta: derrapa
	V->SetBoost(FMath::Abs(Ang) < 15.f && Dist > 1500.f);
}

void ARatBotController::HandleCombat(ARatCharacter* Target, float DeltaSeconds)
{
	ARatCharacter* Self = GetRat();
	if (!Self)
	{
		return;
	}
	const ARatuchoGameState* GS = GetWorld()->GetGameState<ARatuchoGameState>();
	if (!Target || Target->IsDead() || !GS || GS->Phase != ERatMatchPhase::InProgress)
	{
		ClearFocus(EAIFocusPriority::Gameplay);
		Self->SetCombatFacing(false);
		return;
	}
	const FEnemyMemory* M = FindMemory(Target);
	if (!M || !M->bVisibleNow)
	{
		ClearFocus(EAIFocusPriority::Gameplay);
		Self->SetCombatFacing(false);
		return;
	}

	SetFocus(Target, EAIFocusPriority::Gameplay);
	Self->SetCombatFacing(true);

	const double Now = GetWorld()->GetTimeSeconds();
	URatWeaponComponent* Weapon = Self->GetWeapon();
	const FRatWeaponStats& Stats = Weapon->GetStats();
	const FVector Muzzle = Weapon->GetMuzzleLocation();
	const float Dist = FVector::Dist(Muzzle, Target->GetActorLocation());
	if (Dist > Stats.BotEngageRange || Now - M->FirstSeen < ReactionTime)
	{
		return;
	}

	// Mira com antecipação + compensação de gravidade + erro humano (varia a cada 0,4 s).
	if (Now >= NextAimAdjust)
	{
		NextAimAdjust = Now + 0.4;
		const float ErrDeg = Profile.AimErrorDegrees * 1.4f * (0.6f + Dist / 3000.f) * (Target->GetVelocity().Size2D() > 300.f ? 1.4f : 1.f);
		AimOffset = FMath::VRand() * FMath::Tan(FMath::DegreesToRadians(ErrDeg)) * Dist;
	}
	const float Time = Dist / FMath::Max(1.f, Stats.ProjectileSpeed);
	FVector AimPoint = Target->GetActorLocation() + Target->GetVelocity() * Time * 0.8f + AimOffset;
	AimPoint.Z += 0.5f * 980.f * Stats.ProjectileGravityScale * Time * Time;
	const FVector Dir = (AimPoint - Muzzle).GetSafeNormal();

	// Só atira se a linha até o alvo estiver livre (não desperdiça munição na parede).
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BotFire), false, Self);
	Q.AddIgnoredActor(Target);
	if (GetWorld()->LineTraceTestByChannel(Muzzle, Target->GetActorLocation(), ECC_Visibility, Q))
	{
		return;
	}
	Weapon->FireFromServer(Dir);

	// Ocasionalmente pula durante o combate (comportamento de jogador).
	if (FMath::FRand() < 0.01f * Profile.Aggression)
	{
		Self->Jump();
	}
}

FVector ARatBotController::PickWanderPoint() const
{
	TArray<FVector> Candidates;
	for (const ARatSpawnPoint* P : TActorRange<ARatSpawnPoint>(GetWorld()))
	{
		Candidates.Add(P->GetActorLocation());
	}
	for (const ACheeseSpawnPoint* P : TActorRange<ACheeseSpawnPoint>(GetWorld()))
	{
		Candidates.Add(P->GetActorLocation());
	}
	if (Candidates.Num() == 0)
	{
		return GetRat()->GetActorLocation();
	}
	return Candidates[FMath::RandRange(0, Candidates.Num() - 1)];
}

FVector ARatBotController::PickFleePoint(const FVector& Threat) const
{
	FVector Best = GetRat()->GetActorLocation();
	float BestScore = -MAX_flt;
	for (const ARatSpawnPoint* P : TActorRange<ARatSpawnPoint>(GetWorld()))
	{
		const FVector L = P->GetActorLocation();
		const float Score = FVector::Dist(L, Threat) - FVector::Dist(L, GetRat()->GetActorLocation()) * 0.5f + FMath::FRandRange(0.f, 300.f);
		if (Score > BestScore)
		{
			BestScore = Score;
			Best = L;
		}
	}
	return Best;
}

FVector ARatBotController::PickCarrierHidePoint() const
{
	// Ponto longe dos inimigos lembrados (portador quer sobreviver até o fim).
	FVector Threat = GetRat()->GetActorLocation();
	if (Memory.Num() > 0)
	{
		FVector Sum = FVector::ZeroVector;
		for (const FEnemyMemory& M : Memory)
		{
			Sum += M.LastKnown;
		}
		Threat = Sum / Memory.Num();
		return PickFleePoint(Threat);
	}
	return PickWanderPoint();
}
