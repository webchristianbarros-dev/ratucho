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
	Quad = FMath::FInterpTo(Quad, (In.bSprintGait && !In.bClimbing && !In.bDead) ? 1.f : 0.f, Dt, GaitBlendSpeed);
	Air = FMath::FInterpTo(Air, (In.bFalling && !In.bClimbing) ? 1.f : 0.f, Dt, 9.f);
	Climb = FMath::FInterpTo(Climb, In.bClimbing ? 1.f : 0.f, Dt, 10.f);
	Dead = FMath::FInterpTo(Dead, In.bDead ? 1.f : 0.f, Dt, 6.f);

	const float CycleLen = FMath::Lerp(WalkCycleLength, RunCycleLength, Quad);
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
	const float LegA = 32.f * Walk;
	Rot("thigh_l", Lean(LegA * S));
	Rot("thigh_r", Lean(-LegA * S));
	Rot("calf_l", Lean(FMath::Max(0.f, -C) * 45.f * Walk));
	Rot("calf_r", Lean(FMath::Max(0.f, C) * 45.f * Walk));
	Rot("foot_l", Lean(-LegA * S * 0.5f));
	Rot("foot_r", Lean(LegA * S * 0.5f));
	Move3("pelvis", FVector(0.f, 0.f, (FMath::Abs(S) * 2.8f - 1.f) * Walk));
	Rot("pelvis", Roll(5.f * S * Walk) * Lean(4.f * Walk));
	Rot("spine", Lean(6.f * Walk) * Yaw(-6.f * S * Walk));
	Rot("chest", Yaw(5.f * S * Walk) * Lean(2.f * Breath * (1.f - Move)));
	Rot("head", Lean(-8.f * Walk + 1.5f * Breath) * Roll(-3.f * S * Walk));
	// braços seguram a arma: leve balanço e mira acompanha o pitch da câmera
	const float AimLean = -FMath::Clamp(In.AimPitch, -40.f, 40.f) * 0.5f * (1.f - Quad);
	for (const TCHAR* Arm : { TEXT("upperarm_l"), TEXT("upperarm_r") })
	{
		Rot(Arm, Lean(AimLean + 3.f * FMath::Abs(S) * Walk - In.RecoilAlpha * 8.f));
	}
	Rot("chest", Lean(-In.RecoilAlpha * 5.f));

	// ---- Quatro patas: corpo deita para frente e galopa -------------------
	if (Run > 0.001f)
	{
		const float Q = Quad;
		const float G = FMath::Sin(Phase);
		Rot("pelvis", Lean(72.f * Q));
		Move3("root", FVector(0.f, 0.f, -12.f * Q + 3.f * FMath::Abs(G) * Run));
		Rot("spine", Lean(10.f * G * Run));
		Rot("head", Lean(-62.f * Q + 6.f * G * Run));
		// patas traseiras: voltam a apontar para baixo + galope
		Rot("thigh_l", Lean(-72.f * Q + 42.f * G * Run));
		Rot("thigh_r", Lean(-72.f * Q + 42.f * FMath::Sin(Phase + 0.4f) * Run));
		Rot("calf_l", Lean(FMath::Max(0.f, -FMath::Cos(Phase)) * 50.f * Run));
		Rot("calf_r", Lean(FMath::Max(0.f, -FMath::Cos(Phase + 0.4f)) * 50.f * Run));
		// patas dianteiras (braços) em contrafase
		Rot("upperarm_l", Lean(-10.f * Q - 45.f * FMath::Sin(Phase + PI) * Run));
		Rot("upperarm_r", Lean(-10.f * Q - 45.f * FMath::Sin(Phase + PI + 0.4f) * Run));
		Rot("lowerarm_l", Lean(-35.f * Q));
		Rot("lowerarm_r", Lean(-35.f * Q));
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
		BoneSpaceTransforms[i] = (P == INDEX_NONE) ? Cx : Cx.GetRelativeTransform(Comp[P]);
	}
	MarkRefreshTransformDirty();

	// ---- Arma: entre as mãos (bípede) ou nas costas (quatro patas) ----------
	const int32 HL = B("hand_l"), HR = B("hand_r"), CH = B("chest");
	FVector HandMid = FVector(0.f, 20.f, 34.f);
	if (HL != INDEX_NONE && HR != INDEX_NONE)
	{
		HandMid = (Comp[HL].GetLocation() + Comp[HR].GetLocation()) * 0.5f;
	}
	const FQuat AimQ = Lean(-FMath::Clamp(In.AimPitch, -40.f, 40.f) * 0.6f);
	const FTransform Held(AimQ, HandMid + FVector(-4.f, 2.f, 0.f));
	FTransform Back = Held;
	if (CH != INDEX_NONE)
	{
		// presa às costas, alinhada ao tronco
		const FQuat TorsoQ = D[B("pelvis")] * D[B("spine")];
		Back = FTransform(TorsoQ * FQuat(Fwd, FMath::DegreesToRadians(90.f)), Comp[CH].GetLocation() + TorsoQ.RotateVector(FVector(0.f, -14.f, 4.f)));
	}
	WeaponXf.Blend(Held, Back, FMath::Clamp(Quad + Climb, 0.f, 1.f));

	// Queijo: acima da mochila, acompanha o tronco.
	if (CH != INDEX_NONE)
	{
		const FQuat TorsoQ = D[B("pelvis")] * D[B("spine")];
		CheeseXf = FTransform(TorsoQ, Comp[CH].GetLocation() + TorsoQ.RotateVector(FVector(0.f, -12.f, 26.f)));
	}
}
