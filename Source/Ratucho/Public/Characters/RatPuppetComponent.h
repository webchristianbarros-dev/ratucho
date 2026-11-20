#pragma once

#include "Components/PoseableMeshComponent.h"
#include "CoreMinimal.h"
#include "RatPuppetComponent.generated.h"

/** Entrada da animação (tudo derivado de estado replicado: funciona em proxies simulados). */
struct FRatPoseInput
{
	float Speed2D = 0.f;
	float WalkSpeed = 440.f;
	bool bSprintGait = false;   // corrida de quatro patas
	bool bFalling = false;
	float VerticalSpeed = 0.f;
	bool bClimbing = false;
	float ClimbSpeed = 0.f;
	bool bDead = false;
	float RecoilAlpha = 0.f;    // 0..1 logo após atirar
	float AimPitch = 0.f;       // graus (+ = olhando para cima)
	bool bCarryingCheese = false; // queijo nas mãos à frente (andando) / nas costas (correndo ou escalando)
	bool bAiming = false;       // mirando (ou acabou de atirar): braços esticados, arma na altura do rosto
	bool bUnarmed = false;      // sem arma (menu): braços soltos e relaxados
	float GunLength = 20.f;     // cm da empunhadura até a boca do cano (posição da mão de apoio)
};

/**
 * Malha do rato com animação procedural (sem Animation Blueprint).
 *
 * Os deltas são aplicados em espaço do componente da malha (frente = +Y,
 * cima = +Z, direita = -X, conforme o FBX do Blender) e compostos na hierarquia:
 *   C[i] = RefLocal[i] * C[pai];  C[i].Rot = Delta[i] * C[i].Rot;  Local[i] = C[i] relativo a C[pai]
 *
 * Marcha: bípede (andando, segurando a arma) <-> quadrúpede (correndo com Shift),
 * misturadas suavemente; mais pulo, escalada, respiração e recuo do tiro.
 */
UCLASS(ClassGroup = (Ratucho), meta = (BlueprintSpawnableComponent))
class RATUCHO_API URatPuppetComponent : public UPoseableMeshComponent
{
	GENERATED_BODY()

public:
	URatPuppetComponent(const FObjectInitializer& ObjectInitializer);

	/** Avança a animação e aplica a pose. */
	void UpdatePuppet(const FRatPoseInput& In, float DeltaSeconds);

	/** Transform (espaço da malha) para a arma: nas mãos (andando) ou nas costas (correndo). */
	FTransform GetWeaponTransform() const { return WeaponXf; }

	/** Ponto (espaço da malha) acima das costas para carregar o queijo. */
	FTransform GetCheeseTransform() const { return CheeseXf; }

	/** 0 = bípede, 1 = quatro patas (suavizado). */
	float GetQuadAlpha() const { return Quad; }

	// Passada casada com a velocidade (sem "patinar"): ~2πx cm por ciclo completo.
	UPROPERTY(EditAnywhere, Category = "Ratucho|Anim") float WalkCycleLength = 13.f;  // cm por radiano de fase (bípede: passinhos rápidos)
	UPROPERTY(EditAnywhere, Category = "Ratucho|Anim") float RunCycleLength = 26.f;   // cm por radiano de fase (galope ~5 saltos/s)
	UPROPERTY(EditAnywhere, Category = "Ratucho|Anim") float GaitBlendSpeed = 7.f;
	/** Altura do esqueleto na corrida de quatro patas (cm). Ratos RATAZANA: 0 (o antigo descia 17 e afundava no chão). */
	UPROPERTY(EditAnywhere, Category = "Ratucho|Anim") float RunRootOffset = 0.f;

private:
	bool EnsureInit();
	int32 B(FName Name) const;

	bool bInit = false;
	TArray<FTransform> RefLocal;
	TArray<int32> Parent;
	TMap<FName, int32> BoneIdx;

	// estado
	float Phase = 0.f;
	float Time = 0.f;
	float Quad = 0.f;
	float Air = 0.f;
	float Climb = 0.f;
	float Move = 0.f;
	float Dead = 0.f;
	float ClimbPhase = 0.f;
	float Hold = 0.f;   // segurando o queijo à frente
	float AimW = 0.f;   // mirando
	float SprintW = 0.f; // corrida em pé (a de quatro patas deformava a malha)
	float Relax = 0.f;  // sem arma
	FTransform WeaponXf;
	FTransform CheeseXf;
};
