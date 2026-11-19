#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RatVehicle.generated.h"

class ARatCharacter;
class UBoxComponent;
class UStaticMeshComponent;

UENUM()
enum class ERatVehicleType : uint8
{
	Skate,       // o mais rápido; derrapa fácil
	Scooter,     // patinete: ágil; Shift = turbo
	YogurtCart,  // carrinho de iogurte: lento, resistente, atropela forte
	CanCar,      // lata: tanque, a maior batida
	Count
};

/** Números de cada veículo (ver docs/BALANCE.md). */
struct FRatVehicleSpec
{
	const TCHAR* Mesh;
	const TCHAR* Name;
	float MaxSpeed;
	float Accel;
	float TurnRate;      // graus/s na velocidade máxima de curva
	float Grip;          // 0..1: quanto a velocidade lateral some por segundo (baixo = derrapa)
	float MaxHealth;
	float RamDamage;     // dano no rato atropelado a toda velocidade
	FVector BoxExtent;   // meia-caixa de colisão (cm)
	float SeatZ;         // altura dos pés do rato acima da base (cm)
	float SeatX;
	bool bCanJump;
	bool bHasBoost;
	float MeshScale;     // a malha exportada é reduzida para o tamanho do rato
	float MeshYaw;       // giro da malha (o carrinho de iogurte anda com o pote na frente)
};

/**
 * Veículo de brinquedo dirigível (skate, patinete, carrinho de iogurte, lata). Tudo no servidor:
 * o rato entra/sai com E (ARatCharacter::ServerInteract), fica preso no assento (continua sendo ele mesmo:
 * leva tiro, segura o queijo, pode ser pego pelo gato) e manda só o "acelerador/volante" por RPC.
 * O carro anda no chão com física de arcade (varredura da caixa), atropela ratos e quebra com tiros.
 */
UCLASS()
class RATUCHO_API ARatVehicle : public AActor
{
	GENERATED_BODY()

public:
	ARatVehicle();

	static const FRatVehicleSpec& Spec(ERatVehicleType Type);

	/** Servidor: define o tipo e a "casa" (para onde volta depois de quebrar ou numa nova rodada). */
	void InitVehicle(ERatVehicleType InType, const FTransform& Home);
	void ResetToHome();

	bool CanEnter(const ARatCharacter* Rat) const;
	void ServerEnter(ARatCharacter* Rat);
	void ServerExit(bool bEjected);
	void SetDriveInput(const FVector2D& In) { DriveInput = In.ClampAxes(-1.f, 1.f); }
	void ServerJump();
	void SetBoost(bool bOn) { bBoostHeld = bOn; }
	/** Espaço segurado: freio de mão / derrapagem (com A ou D para o lado). */
	void SetDrift(bool bOn) { bDriftHeld = bOn; }

	ARatCharacter* GetDriver() const { return Driver; }
	ERatVehicleType GetType() const { return Type; }
	const FRatVehicleSpec& GetSpec() const { return Spec(Type); }
	float GetHealthFrac() const { return Health / FMath::Max(1.f, GetSpec().MaxHealth); }
	float GetSpeed() const { return Speed; }
	float GetBoostFrac() const;
	bool IsBroken() const { return bBroken; }
	FText GetDisplayName() const;

	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float DamageAmount, const struct FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> Box;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Seat;

	UPROPERTY(ReplicatedUsing = OnRep_Type) ERatVehicleType Type = ERatVehicleType::Skate;
	UPROPERTY(ReplicatedUsing = OnRep_Driver) TObjectPtr<ARatCharacter> Driver;
	UPROPERTY(Replicated) float Health = 100.f;
	UPROPERTY(Replicated) float Speed = 0.f;
	UPROPERTY(ReplicatedUsing = OnRep_Broken) bool bBroken = false;
	UPROPERTY(Replicated) double BoostUntil = 0.0;
	UPROPERTY(Replicated) double BoostReadyAt = 0.0;
	UPROPERTY(Replicated) bool bDrifting = false;

	UFUNCTION() void OnRep_Type();
	UFUNCTION() void OnRep_Driver();
	UFUNCTION() void OnRep_Broken();
	UFUNCTION(NetMulticast, Unreliable) void MulticastCrash(FVector_NetQuantize At, float Strength);

private:
	void Simulate(float Dt);
	void Break();
	void ApplyTypeVisual();
	void AttachDriverLocal();

	FTransform HomeTransform = FTransform::Identity;
	FVector2D DriveInput = FVector2D::ZeroVector;
	bool bBoostHeld = false;
	bool bDriftHeld = false;
	float VelZ = 0.f;
	FVector LateralVel = FVector::ZeroVector;
	bool bGrounded = true;
	double RespawnAt = 0.0;
	double LastRamTime = -10.0;
	double LastHitLog = 0.0;
	TWeakObjectPtr<ARatCharacter> LastDriver;
	// visual (todas as máquinas)
	float VisualBump = 0.f;
	float VisualRoll = 0.f;
	FVector LastLoc = FVector::ZeroVector;
	float EngineTimer = 0.f;
	float SkidTimer = 0.f;
};
