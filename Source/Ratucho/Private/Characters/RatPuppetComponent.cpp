#include "Characters/RatPuppetComponent.h"

#include "Engine/SkeletalMesh.h"
#include "ReferenceSkeleton.h"

namespace RatAxes
{
	// Espaço da malha importada do Blender: frente +Y, cima +Z, direita -X.
	const FVector Right(-1.f, 0.f, 0.f);
	const FVector Fwd(0.f, 1.f, 0.f);
	const FVector Up(0.f, 0.f, 1.f);

	/** Rotação que leva o "topo" para frente (pitch para frente). Em ossos que apontam para baixo, + leva a ponta para trás. */
	FORCEINLINE FQuat Lean(float Deg) { return FQuat(Right, FMath::DegreesToRadians(Deg)); }
	FORCEINLINE FQuat Yaw(float Deg) { return FQuat(Up, FMath::DegreesToRadians(Deg)); }
	FORCEINLINE FQuat Roll(float Deg) { return FQuat(Fwd, FMath::DegreesToRadians(Deg)); }
}

URatPuppetComponent::URatPuppetComponent(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	// O tick do PoseableMesh é o que aplica BoneSpaceTransforms na malha (sem ele as patas não mexiam).
	PrimaryComponentTick.bCanEverTick = true;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	bReceivesDecals = false;
	SetCanEverAffectNavigation(false);
}

bool URatPuppetComponent::EnsureInit()
{
	if (bInit)
	{
		return true;
	}
	USkinnedAsset* Asset = GetSkinnedAsset();
	if (!Asset)
	{
		return false;
	}
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	const int32 Num = Ref.GetNum();
	if (Num == 0 || BoneSpaceTransforms.Num() != Num)
	{
		return false;
	}
	RefLocal = Ref.GetRefBonePose();
	Parent.SetNum(Num);
	for (int32 i = 0; i < Num; ++i)
	{
		Parent[i] = Ref.GetParentIndex(i);
		BoneIdx.Add(Ref.GetBoneName(i), i);
	}
	bInit = true;
	return true;
}

int32 URatPuppetComponent::B(FName Name) const
{
	const int32* I = BoneIdx.Find(Name);
	return I ? *I : INDEX_NONE;
}

void URatPuppetComponent::UpdatePuppet(const FRatPoseInput& In, float Dt)
{
	if (!EnsureInit())
	{
		return;
	}
	using namespace RatAxes;
	Dt = FMath::Clamp(Dt, 0.f, 0.1f);
	Time += Dt;

	// ---- Pesos suavizados -------------------------------------------------
	const float MoveT = FMath::Clamp(In.Speed2D / FMath::Max(1.f, In.WalkSpeed), 0.f, 1.5f);
	Move = FMath::FInterpTo(Move, MoveT, Dt, 10.f);
	// A corrida de quatro patas deformava muito a malha dos ratos: agora a corrida é em pé (SprintW).
	Quad = FMath::FInterpTo(Quad, 0.f, Dt, GaitBlendSpeed);
	SprintW = FMath::FInterpTo(SprintW, (In.bSprintGait && !In.bClimbing && !In.bDead) ? 1.f : 0.f, Dt, 6.f);
	AimW = FMath::FInterpTo(AimW, (In.bAiming && !In.bDead && !In.bClimbing && !In.bCarryingCheese) ? 1.f : 0.f, Dt, 12.f);
	Relax = FMath::FInterpTo(Relax, In.bUnarmed ? 1.f : 0.f, Dt, 6.f);
	Air = FMath::FInterpTo(Air, (In.bFalling && !In.bClimbing) ? 1.f : 0.f, Dt, 9.f);
	Climb = FMath::FInterpTo(Climb, In.bClimbing ? 1.f : 0.f, Dt, 10.f);
	Dead = FMath::FInterpTo(Dead, In.bDead ? 1.f : 0.f, Dt, 6.f);
	Hold = FMath::FInterpTo(Hold, (In.bCarryingCheese && !In.bDead) ? 1.f : 0.f, Dt, 8.f);

	const float CycleLen = FMath::Lerp(WalkCycleLength * (1.f + 0.4f * SprintW), RunCycleLength, Quad);
	Phase = FMath::Fmod(Phase + In.Speed2D / CycleLen * Dt * (1.f - Air * 0.8f), 2.f * PI);
	ClimbPhase = FMath::Fmod(ClimbPhase + FMath::Abs(In.ClimbSpeed) / 25.f * Dt, 2.f * PI);

	const float Walk = FMath::Min(Move, 1.2f) * (1.f - Quad) * (1.f - Air) * (1.f - Climb);
	const float Run = Quad * (1.f - Air);
	const float S = FMath::Sin(Phase);
	const float C = FMath::Cos(Phase);
	const float Breath = FMath::Sin(Time * 2.2f);

	const int32 Num = RefLocal.Num();
	TArray<FQuat> D;
	D.Init(FQuat::Identity, Num);
	TArray<FVector> T;
	T.Init(FVector::ZeroVector, Num);
	auto Rot = [&](FName Bone, const FQuat& Q) { const int32 i = B(Bone); if (i != INDEX_NONE) { D[i] = Q * D[i]; } };
	auto Move3 = [&](FName Bone, const FVector& V) { const int32 i = B(Bone); if (i != INDEX_NONE) { T[i] += V; } };

	// ---- Bípede: passos curtos e rápidos, corpo balançando -----------------
	// passos curtos de roedor: coxa avança, joelho dobra na volta, pé acompanha (sem patinar)
	// correndo: passada mais longa e tronco inclinado para frente
	const float LegA = 38.f * Walk * (1.f + 0.4f * SprintW);
	const float Knee = (62.f + 25.f * SprintW) * Walk;
	Rot("thigh_l", Lean(LegA * S));
	Rot("thigh_r", Lean(-LegA * S));
	Rot("calf_l", Lean(FMath::Max(0.f, -C) * Knee));
	Rot("calf_r", Lean(FMath::Max(0.f, C) * Knee));
	// pé: apoia chato no chão e "empurra" com a ponta ao sair (rolagem do passo)
	Rot("foot_l", Lean(-LegA * S * 0.55f - FMath::Max(0.f, -C) * 22.f * Walk));
	Rot("foot_r", Lean(LegA * S * 0.55f - FMath::Max(0.f, C) * 22.f * Walk));
	// bob vertical (2x por ciclo; correndo quica mais) e balanço de quadril pequeno
	Move3("pelvis", FVector(0.f, 0.f, (FMath::Abs(S) * (1.6f + 1.8f * SprintW) - 0.6f) * Walk));
	Rot("pelvis", Roll(3.f * S * Walk) * Lean(5.f * Walk));
	Rot("spine", Lean(4.f * Walk + 14.f * SprintW * Walk) * Yaw(-4.f * S * Walk));
	Rot("head", Lean(-8.f * SprintW * Walk));   // olha para frente mesmo inclinado
	Rot("chest", Yaw(3.f * S * Walk) * Lean(2.f * Breath * (1.f - Move)));
	Rot("head", Lean(-6.f * Walk + 1.5f * Breath) * Roll(-2.f * S * Walk));

	// braços: a arma é segurada por IK (mais abaixo, depois da composição); aqui só o queijo (abraçado à frente)
	const float Gun = (1.f - Hold) * (1.f - Quad) * (1.f - Climb) * (1.f - Relax) * (1.f - Dead);
	const float HoldW = Hold * (1.f - Quad) * (1.f - Climb);
	Rot("upperarm_l", Yaw(22.f * HoldW) * Lean(-50.f * HoldW));
	Rot("upperarm_r", Yaw(-22.f * HoldW) * Lean(-50.f * HoldW));
	Rot("lowerarm_l", Yaw(28.f * HoldW) * Lean(-22.f * HoldW));
	Rot("lowerarm_r", Yaw(-28.f * HoldW) * Lean(-22.f * HoldW));
	// mirando para cima/baixo, o tronco acompanha um pouco; o tiro dá um tranco no peito
	Rot("spine", Lean(-FMath::Clamp(In.AimPitch, -40.f, 40.f) * 0.15f * Gun));
	Rot("chest", Lean(-In.RecoilAlpha * 5.f - FMath::Clamp(In.AimPitch, -40.f, 40.f) * 0.15f * Gun));
	// sem arma: braços soltos ao lado do corpo, balançando ao andar e correr
	if (Relax > 0.001f)
	{
		const float Swing = (28.f + 22.f * SprintW) * S * Walk;
		Rot("upperarm_l", Roll(-12.f * Relax) * Lean((Swing + 4.f * Breath) * Relax));
		Rot("upperarm_r", Roll(12.f * Relax) * Lean((-Swing - 4.f * Breath) * Relax));
		Rot("lowerarm_l", Lean(-14.f * Relax));
		Rot("lowerarm_r", Lean(-14.f * Relax));
	}

	// ---- Quatro patas: corpo deita para frente e galopa -------------------
	if (Run > 0.001f)
	{
		const float Q = Quad;
		const float G = FMath::Sin(Phase);
		// corpo deitado na horizontal (galope de roedor), quadril mais baixo para as patas da frente tocarem o chão
		Rot("pelvis", Lean(84.f * Q));
		Move3("root", FVector(0.f, 0.f, RunRootOffset * Q + 3.f * FMath::Abs(G) * Run));   // ajustado aos ratos RATAZANA (não afunda no chão)
		Rot("spine", Lean((4.f + 9.f * G) * Run));
		Rot("chest", Lean(-6.f * Q));
		Rot("head", Lean(-74.f * Q + 6.f * G * Run));
		// patas traseiras: voltam a apontar para baixo + galope
		Rot("thigh_l", Lean(-84.f * Q + 42.f * G * Run));
		Rot("thigh_r", Lean(-84.f * Q + 42.f * FMath::Sin(Phase + 0.4f) * Run));
		Rot("calf_l", Lean(FMath::Max(0.f, -FMath::Cos(Phase)) * 50.f * Run));
		Rot("calf_r", Lean(FMath::Max(0.f, -FMath::Cos(Phase + 0.4f)) * 50.f * Run));
		// patas dianteiras (braços): com o corpo deitado, apontam para o CHÃO e galopam em contrafase
		// (o tronco deitado já joga o braço para trás: gira -65° para ele apontar para baixo/à frente)
		Rot("upperarm_l", Lean(-72.f * Q + 38.f * FMath::Sin(Phase + PI) * Run));
		Rot("upperarm_r", Lean(-72.f * Q + 38.f * FMath::Sin(Phase + PI + 0.4f) * Run));
		Rot("lowerarm_l", Lean(45.f * Q - FMath::Max(0.f, FMath::Cos(Phase + PI)) * 30.f * Run));
		Rot("lowerarm_r", Lean(45.f * Q - FMath::Max(0.f, FMath::Cos(Phase + PI + 0.4f)) * 30.f * Run));
		Rot("hand_l", Lean(-25.f * Q));
		Rot("hand_r", Lean(-25.f * Q));
		Rot("ear_l", Lean(-25.f * Q));
		Rot("ear_r", Lean(-25.f * Q));
	}

	// ---- Ar: pernas recolhidas, braços sobem -------------------------------
	if (Air > 0.001f)
	{
		const float Up01 = FMath::Clamp(In.VerticalSpeed / 600.f, -1.f, 1.f);
		Rot("thigh_l", Lean(-35.f * Air));
		Rot("thigh_r", Lean(-28.f * Air));
		Rot("calf_l", Lean(55.f * Air));
		Rot("calf_r", Lean(50.f * Air));
		Rot("upperarm_l", Lean(-15.f * Air * (1.f - Quad)));
		Rot("upperarm_r", Lean(-15.f * Air * (1.f - Quad)));
		Rot("head", Lean(8.f * Up01 * Air));
		Rot("ear_l", Lean(-20.f * Up01 * Air));
		Rot("ear_r", Lean(-20.f * Up01 * Air));
	}

	// ---- Escalada: braços se alternam acima da cabeça ----------------------
	if (Climb > 0.001f)
	{
		const float CS = FMath::Sin(ClimbPhase);
		Rot("upperarm_l", Lean((-150.f + 25.f * CS) * Climb));
		Rot("upperarm_r", Lean((-150.f - 25.f * CS) * Climb));
		Rot("lowerarm_l", Lean(20.f * Climb));
		Rot("lowerarm_r", Lean(20.f * Climb));
		Rot("thigh_l", Lean((-35.f - 25.f * CS) * Climb));
		Rot("thigh_r", Lean((-35.f + 25.f * CS) * Climb));
		Rot("calf_l", Lean(60.f * Climb));
		Rot("calf_r", Lean(60.f * Climb));
		Rot("head", Lean(-15.f * Climb));
	}

	// ---- Morto: membros soltos --------------------------------------------
	if (Dead > 0.001f)
	{
		Rot("upperarm_l", Roll(-60.f * Dead));
		Rot("upperarm_r", Roll(60.f * Dead));
		Rot("thigh_l", Roll(-25.f * Dead));
		Rot("thigh_r", Roll(25.f * Dead));
		Rot("head", Lean(25.f * Dead));
	}

	// ---- Cauda e orelhas (sempre vivas) ------------------------------------
	const float TailAmp = FMath::Lerp(10.f, 16.f, FMath::Min(1.f, Move)) * (1.f - Dead);
	const float TailRate = FMath::Lerp(1.6f, 6.f, FMath::Min(1.f, Move));
	static const FName Tails[] = { "tail_01", "tail_02", "tail_03", "tail_04", "tail_05" };
	for (int32 k = 0; k < 5; ++k)
	{
		Rot(Tails[k], Yaw(TailAmp * FMath::Sin(Time * TailRate - k * 0.7f)) * Lean(k == 0 ? (-35.f * Quad - 10.f * Air) : -4.f * (1.f - Quad)));
	}
	const float Flop = FMath::Sin(Time * 9.f) * 4.f * Walk + FMath::Max(0.f, FMath::Sin(Time * 0.7f) - 0.95f) * 200.f; // abano ocasional
	Rot("ear_l", Roll(Flop));
	Rot("ear_r", Roll(-Flop));

	// ---- Composição hierárquica -------------------------------------------
	TArray<FTransform> Comp;
	Comp.SetNum(Num);
	for (int32 i = 0; i < Num; ++i)
	{
		const int32 P = Parent[i];
		FTransform Cx = (P == INDEX_NONE) ? RefLocal[i] : RefLocal[i] * Comp[P];
		Cx.SetRotation((D[i] * Cx.GetRotation()).GetNormalized());
		Cx.AddToTranslation(T[i]);
		Comp[i] = Cx;
	}

	const int32 HL = B("hand_l"), HR = B("hand_r"), CH = B("chest");
	const int32 LL = B("lowerarm_l"), LR = B("lowerarm_r");
	const int32 UL = B("upperarm_l"), UR = B("upperarm_r");
	// palma: metade do comprimento do antebraço adiante do pulso, na direção do antebraço
	auto Palm = [&](int32 H, int32 L)
	{
		const FVector W = Comp[H].GetLocation();
		const FVector E = L != INDEX_NONE ? Comp[L].GetLocation() : W - Up;
		return W + (W - E).GetSafeNormal() * FMath::Clamp((W - E).Size() * 0.5f, 1.5f, 5.f);
	};

	// ---- Arma nas mãos (IK de dois ossos) --------------------------------
	// A arma é posicionada a partir dos ombros (proporcional ao braço de cada rato) e as mãos vão até ela:
	// direita na empunhadura, esquerda no apoio do cano. Cotovelos para baixo e para fora.
	FTransform Held(FQuat::Identity, FVector(0.f, 20.f, 34.f));
	if (HL != INDEX_NONE && HR != INDEX_NONE && LL != INDEX_NONE && LR != INDEX_NONE && UL != INDEX_NONE && UR != INDEX_NONE)
	{
		auto InSub = [&](int32 k, int32 Root) { for (int32 p = k; p != INDEX_NONE; p = Parent[p]) { if (p == Root) { return true; } } return false; };
		auto RotSub = [&](int32 Root, const FVector& Pivot, const FQuat& Q)
		{
			for (int32 k = 0; k < Num; ++k)
			{
				if (InSub(k, Root))
				{
					Comp[k].SetRotation((Q * Comp[k].GetRotation()).GetNormalized());
					Comp[k].SetLocation(Pivot + Q.RotateVector(Comp[k].GetLocation() - Pivot));
				}
			}
		};
		auto Reach = [&](int32 U, int32 L, int32 H) { return (Comp[L].GetLocation() - Comp[U].GetLocation()).Size() + (Palm(H, L) - Comp[L].GetLocation()).Size(); };
		auto SolveArm = [&](int32 U, int32 L, int32 H, const FVector& Target, const FVector& Pole, float W)
		{
			if (W <= 0.001f)
			{
				return;
			}
			const FVector Sh = Comp[U].GetLocation();
			const FVector E = Comp[L].GetLocation();
			const FVector P = Palm(H, L);
			const float A = (E - Sh).Size(), Bl = (P - E).Size();
			const FVector ToT = Target - Sh;
			float Dd = ToT.Size();
			if (Dd < 0.01f || A < 0.01f || Bl < 0.01f)
			{
				return;
			}
			const FVector Dir = ToT / Dd;
			Dd = FMath::Clamp(Dd, FMath::Abs(A - Bl) + 0.5f, A + Bl - 0.15f);
			const float CosA = FMath::Clamp((A * A + Dd * Dd - Bl * Bl) / (2.f * A * Dd), -1.f, 1.f);
			FVector Perp = Pole - Dir * FVector::DotProduct(Pole, Dir);
			Perp = Perp.IsNearlyZero() ? -Up : Perp.GetSafeNormal();
			const FVector E2 = Sh + Dir * (A * CosA) + Perp * (A * FMath::Sqrt(1.f - CosA * CosA));
			const FQuat Q1 = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals((E - Sh).GetSafeNormal(), (E2 - Sh).GetSafeNormal()), W);
			RotSub(U, Sh, Q1);
			const FVector E1 = Comp[L].GetLocation();
			const FVector P1 = Palm(H, L);
			const FVector T2 = Sh + Dir * Dd;
			const FQuat Q2 = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals((P1 - E1).GetSafeNormal(), (T2 - E1).GetSafeNormal()), W);
			RotSub(L, E1, Q2);
		};

		const FVector ShL = Comp[UL].GetLocation(), ShR = Comp[UR].GetLocation();
		const FVector ShMid = (ShL + ShR) * 0.5f;
		const float R = 0.5f * (Reach(UL, LL, HL) + Reach(UR, LR, HR));
		// tronco: segue a inclinação do corpo pela metade (a mira fica estável andando)
		const int32 PB = B("pelvis"), SB = B("spine");
		const FQuat TorsoQ = FQuat::Slerp(FQuat::Identity, (PB != INDEX_NONE ? D[PB] : FQuat::Identity) * (SB != INDEX_NONE ? D[SB] : FQuat::Identity) * (CH != INDEX_NONE ? D[CH] : FQuat::Identity), 0.5f);
		const float AimA = AimW;
		const float Pitch = FMath::Clamp(In.AimPitch, -45.f, 45.f) * (0.55f + 0.45f * AimA);
		const FQuat AimQ = TorsoQ * Lean(-Pitch - In.RecoilAlpha * 7.f);
		// pronto: arma na altura do peito, à direita; mirando: na altura do ombro, mais à frente e no centro
		const FVector GripLocal = Right * FMath::Lerp(0.16f, 0.08f, AimA) * R + Fwd * FMath::Lerp(0.5f, 0.62f, AimA) * R + Up * FMath::Lerp(-0.32f, -0.06f, AimA) * R
			- Fwd * In.RecoilAlpha * 0.12f * R + Up * FMath::Abs(S) * 0.03f * R * Walk;
		FVector Grip = ShMid + AimQ.RotateVector(GripLocal);
		// garante que a mão direita alcança a empunhadura
		const float MaxR = 0.95f * Reach(UR, LR, HR);
		if ((Grip - ShR).Size() > MaxR)
		{
			Grip = ShR + (Grip - ShR).GetSafeNormal() * MaxR;
		}
		const float Support = FMath::Min(In.GunLength * 0.42f, 0.42f * R);
		const FVector SupportPt = Grip + AimQ.RotateVector(Fwd * Support - Up * 0.04f * R - Right * 0.05f * R);
		SolveArm(UR, LR, HR, Grip, -Up + Right * 0.8f - Fwd * 0.2f, Gun);
		SolveArm(UL, LL, HL, SupportPt, -Up - Right * 0.8f - Fwd * 0.2f, Gun);
		Held = FTransform(AimQ, Grip);
	}

	for (int32 i = 0; i < Num; ++i)
	{
		const int32 P = Parent[i];
		BoneSpaceTransforms[i] = (P == INDEX_NONE) ? Comp[i] : Comp[i].GetRelativeTransform(Comp[P]);
	}
	MarkRefreshTransformDirty();

	FVector HandMid = FVector(0.f, 20.f, 34.f);
	if (HL != INDEX_NONE && HR != INDEX_NONE)
	{
		HandMid = (Palm(HL, LL) + Palm(HR, LR)) * 0.5f;
	}
	FTransform Back = Held;
	if (CH != INDEX_NONE)
	{
		// presa às costas, alinhada ao tronco
		const FQuat TorsoQ = D[B("pelvis")] * D[B("spine")];
		// atravessada nas costas (diagonal), abaixo dos ombros — não "chifres" na cabeça
		Back = FTransform(TorsoQ * FQuat(Fwd, FMath::DegreesToRadians(90.f)) * FQuat(Right, FMath::DegreesToRadians(35.f)),
			Comp[CH].GetLocation() + TorsoQ.RotateVector(FVector(0.f, -13.f, -9.f)));
	}
	// Arma nas costas ao correr de 4 patas, escalar ou segurar o queijo (mãos ocupadas).
	WeaponXf.Blend(Held, Back, FMath::Clamp(Quad + Climb + Hold, 0.f, 1.f));

	// Queijo: abraçado nas mãos à frente da barriga; vai para as costas ao correr/escalar.
	if (CH != INDEX_NONE)
	{
		const FQuat TorsoQ = D[B("pelvis")] * D[B("spine")];
		const FTransform OnBack(TorsoQ, Comp[CH].GetLocation() + TorsoQ.RotateVector(FVector(0.f, -16.f, 6.f)));
		const FTransform InHands(TorsoQ, HandMid + TorsoQ.RotateVector(FVector(0.f, 4.f, -2.f)));
		CheeseXf.Blend(InHands, OnBack, FMath::Clamp(Quad + Climb, 0.f, 1.f));
	}
}
