#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "RatCat.generated.h"

class ARatCharacter;
class UStaticMesh;
class UStaticMeshComponent;

/** Pose visível do gato (uma malha por pose, trocada conforme o estado). */
UENUM()
enum class ERatCatPose : uint8
{
	Walk,
	Stand,
	Pounce,
	Sit,
	Sleep
};

UENUM()
enum class ERatCatState : uint8
{
	Patrol,  // anda pelo chão livre da cozinha
	Rest,    // senta (vigiando) ou dorme (quase surdo)
	Chase,   // persegue um rato que viu no chão
	Windup,  // agacha antes do bote (aviso para o rato fugir)
	Lunge,   // bote: avança rápido; quem estiver na boca é pego
	Recover, // fica parado um instante depois do bote
	Scared   // levou muitos tiros: foge por alguns segundos
};

/**
 * Gato da cozinha — ameaça neutra controlada SOMENTE pelo servidor.
 * Anda só pelo chão (um grafo de pontos livres medido no início), descansa, persegue ratos que vê no chão
 * e dá o bote. Rato pego morre e reaparece num ponto de nascimento. Ratos em cima dos móveis ou longe
 * da vista estão a salvo. Tiros assustam o gato e fazem ele fugir.
 * Movimento por CharacterMovement sem controller (bRunPhysicsWithNoController); pose e posição replicadas.
 */
UCLASS()
class RATUCHO_API ARatCat : public ACharacter
{
	GENERATED_BODY()

public:
	ARatCat();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float DamageAmount, const struct FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Começo de rodada: volta para um ponto livre longe dos ratos e recomeça a patrulha. */
	void ResetForRound();

	ERatCatState GetState() const { return State; }
	ARatCharacter* GetPrey() const { return Prey.Get(); }
	/** Pontos livres do chão medidos no início (servidor); usados também para estacionar os veículos. */
	void GetFloorPoints(TArray<FVector>& Out) const { for (const FNode& N : Nodes) { Out.Add(N.P); } }
	float GetFloorZ() const { return FloorZ; }
	bool IsHunting() const { return State == ERatCatState::Chase || State == ERatCatState::Windup || State == ERatCatState::Lunge; }

	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float PatrolSpeed = 300.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float ChaseSpeed = 580.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float SightRange = 2200.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float CarrierSightRange = 3600.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float SightHalfAngle = 70.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float HearingRange = 700.f;
	/** Rato acima do chão do gato por mais que isso está a salvo (em cima de móveis). */
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float SafeHeight = 140.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float PounceRange = 430.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float WindupTime = 0.6f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float LungeTime = 0.38f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float LungeSpeed = 1900.f;
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float CatchRadius = 150.f;
	/** Dano de tiros acumulado que faz o gato fugir. */
	UPROPERTY(EditAnywhere, Category = "Ratucho|Cat") float ScareDamage = 120.f;

protected:
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> PoseMeshes;
	/** Gato articulado (andar/correr/parado): corpo, 4 patas (FL, FR, BL, BR) e rabo, com pivô no quadril. */
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> RigRoot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RigBody;
	UPROPERTY(VisibleAnywhere) TArray<TObjectPtr<UStaticMeshComponent>> RigLegs;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RigTail;

	UPROPERTY(ReplicatedUsing = OnRep_Pose) ERatCatPose Pose = ERatCatPose::Walk;
	UFUNCTION() void OnRep_Pose();

	UFUNCTION(NetMulticast, Unreliable) void MulticastPounce();
	/** Voz do gato em todas as máquinas (miado, chiado). */
	UFUNCTION(NetMulticast, Unreliable) void MulticastCatSound(uint8 Cue);

private:
	// grafo de pontos livres no chão (só no servidor)
	void BuildGraph();
	int32 NearestNode(const FVector& P) const;
	bool FindPath(int32 From, int32 To, TArray<FVector>& Out) const;
	bool ClearLine(const FVector& A, const FVector& B) const;

	void Think(float Dt);
	void SetState(ERatCatState NewState, float Duration = 0.f);
	void SetPose(ERatCatPose NewPose);
	ARatCharacter* FindPrey() const;
	bool CanSee(const ARatCharacter* Rat, float Range) const;
	bool IsCatchable(const ARatCharacter* Rat) const;
	void MoveAlong(float Speed, float Dt);
	void SetGoal(const FVector& Dest);
	void CatchRats();
	void UpdateVisual(float Dt);

	struct FNode
	{
		FVector P;
		TArray<int32> Links;
	};
	TArray<FNode> Nodes;
	float FloorZ = 0.f;

	ERatCatState State = ERatCatState::Patrol;
	double StateUntil = 0.0;
	TWeakObjectPtr<ARatCharacter> Prey;
	FVector LastSeenPrey = FVector::ZeroVector;
	double LastSawPrey = -100.0;
	double ChaseStarted = 0.0;
	/** Depois de uma caçada (pegando ou não) o gato espera um pouco antes de caçar de novo. */
	double NextHuntAllowed = 0.0;
	bool bWasLive = false;   // começo de rodada: o gato espera um pouco antes de caçar
	double NextRepath = 0.0;
	TArray<FVector> Path;
	FVector Goal = FVector::ZeroVector;
	FVector LungeDir = FVector::ForwardVector;
	float DamageTaken = 0.f;
	FVector LastProgressLoc = FVector::ZeroVector;
	double LastProgressTime = 0.0;
	float AnimTime = 0.f;
	float VisualPounce = 0.f;
	float GaitPhase = 0.f;
	double NextMeow = 0.0;
	float RunBlend = 0.f;
	// animação mais solta: velocidade e giro suavizados, rabo com atraso, "amassadinho" na troca de pose
	float SmoothSpeed = 0.f;
	float SmoothYawRate = 0.f;
	float LastYaw = 0.f;
	float TailLag = 0.f;
	float PoseSquash = 0.f;
	uint8 LastVisualPose = 255;
	void UpdateRig(float Dt, float Speed);
};
