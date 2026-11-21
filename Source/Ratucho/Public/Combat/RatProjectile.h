#pragma once

#include "CoreMinimal.h"
#include "Game/RatuchoTypes.h"
#include "GameFramework/Actor.h"
#include "RatProjectile.generated.h"

class USphereComponent;
class UStaticMeshComponent;
class UProjectileMovementComponent;

/** Dados visuais replicados (os clientes montam a aparência a partir deles). */
USTRUCT()
struct FRatProjectileVisual
{
	GENERATED_BODY()

	UPROPERTY() ERatWeaponType Weapon = ERatWeaponType::CheesePistol;
	UPROPERTY() float GravityScale = 0.f;
	UPROPERTY() FVector_NetQuantize10 Scale = FVector(0.1f);
	UPROPERTY() FLinearColor Color = FLinearColor::White;
};

/**
 * Projétil replicado. Colisão e dano são decididos SOMENTE no servidor;
 * nos clientes é só apresentação (movimento + efeito de impacto).
 */
UCLASS()
class RATUCHO_API ARatProjectile : public AActor
{
	GENERATED_BODY()

public:
	ARatProjectile();

	/** Servidor, antes de FinishSpawning. */
	void InitProjectile(const FRatWeaponStats& Stats, ERatWeaponType Weapon, const FVector& Direction, AController* Shooter);

	/** Servidor: só traçante (o dano já foi aplicado no disparo instantâneo). */
	void MakeCosmetic() { bCosmetic = true; Damage = 0.f; SplashDamage = 0.f; SplashRadius = 0.f; }

	/** Servidor: dano de um acerto direto (rato, veículo, gato), com tiro na cabeça e aviso ao atirador. */
	static bool ApplyDirectHit(const FHitResult& Hit, float Damage, const FVector& Dir, ERatWeaponType Weapon, AController* Shooter, AActor* Causer);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Projectile")
	TObjectPtr<USphereComponent> Collision;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Projectile")
	TObjectPtr<UStaticMeshComponent> Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Projectile")
	TObjectPtr<UProjectileMovementComponent> Movement;

	UPROPERTY(EditAnywhere, Category = "Ratucho|Projectile") TArray<TObjectPtr<UStaticMesh>> ProjectileMeshes;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PostNetReceiveVelocity(const FVector& NewVelocity) override;
	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void BeginPlay() override;

	UFUNCTION()
	void OnRep_Visual();

	UFUNCTION()
	void HandleStop(const FHitResult& Hit);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastImpact(FVector_NetQuantize Location, FVector_NetQuantizeNormal Normal, bool bHitRat);

private:
	void ApplyVisual();

	/** Rastro luminoso atrás do projétil (cresce ao sair da arma). */
	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Trail;
	float TrailAge = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_Visual)
	FRatProjectileVisual Visual;

	float Damage = 0.f;
	float SplashRadius = 0.f;
	float SplashDamage = 0.f;
	bool bImpacted = false;
	bool bCosmetic = false;

	/** Quem disparou (para crédito da eliminação mesmo que o atirador morra antes do impacto). */
	TWeakObjectPtr<AController> ShooterController;
};

/** Efeito cosmético local de impacto (esfera que expande e some). Não replicado. */
UCLASS()
class RATUCHO_API ARatImpactFX : public AActor
{
	GENERATED_BODY()

public:
	ARatImpactFX();
	void Init(const FLinearColor& Color, float Size);
	/** Vira uma faísca: voa com velocidade, cai com gravidade e encolhe. */
	void MakeSpark(const FVector& InVelocity, float InLifetime, float InGravity = 980.f);
	virtual void Tick(float DeltaSeconds) override;

	/** Clarão + faíscas num ponto (só visual, local). */
	static void SpawnBurst(UWorld* World, const FVector& Location, const FVector& Normal, const FLinearColor& Color, float FlashSize, int32 NumSparks, float SparkSpeed);

private:
	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Mesh;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlowMat;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> FxMID;

	bool bSpark = false;
	float Gravity = 980.f;
	FVector Velocity = FVector::ZeroVector;
	float Age = 0.f;
	float Lifetime = 0.25f;
	float MaxSize = 0.6f;
};
