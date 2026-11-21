#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Game/RatuchoTypes.h"
#include "RatWeaponComponent.generated.h"

class ARatCharacter;
class ARatProjectile;

/**
 * Arma do rato. O cliente só pede o disparo (ServerFire com a direção da mira);
 * o servidor valida vida, fase da rodada, cadência, munição, recarga e
 * plausibilidade da direção, e então cria os projéteis replicados.
 * Bots chamam FireFromServer diretamente — mesmas regras.
 */
UCLASS(ClassGroup = (Ratucho), meta = (BlueprintSpawnableComponent))
class RATUCHO_API URatWeaponComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	URatWeaponComponent();

	/** Balanceamento das 4 armas, na ordem de ERatWeaponType (editável no Blueprint do personagem). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Weapon")
	TArray<FRatWeaponStats> WeaponStats;

	/** Stats de uma arma qualquer (HUD, bots). */
	const FRatWeaponStats& GetStatsFor(ERatWeaponType Type) const;

	/** Desvio máximo aceito entre a direção pedida e a rotação de controle (graus). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Weapon")
	float MaxAimDeviationDegrees = 30.f;

	/** Raio (cm) do tiro instantâneo da pistola/rifle: tolerância para acertar o rato pequeno. */
	UPROPERTY(EditAnywhere, Category = "Ratucho|Weapon")
	float HitscanRadius = 7.f;

	UFUNCTION(BlueprintPure, Category = "Ratucho|Weapon")
	const FRatWeaponStats& GetStats() const;

	UFUNCTION(BlueprintPure, Category = "Ratucho|Weapon")
	ERatWeaponType GetWeaponType() const { return WeaponType; }

	UFUNCTION(BlueprintPure, Category = "Ratucho|Weapon")
	int32 GetAmmo() const { return Ammo; }

	UFUNCTION(BlueprintPure, Category = "Ratucho|Weapon")
	bool IsReloading() const { return bReloading; }

	/** 0..1 do progresso da recarga (para o HUD). */
	float GetReloadProgress() const;

	/** Servidor: troca a arma e enche o pente. */
	void ServerSetWeapon(ERatWeaponType NewType);

	/** Local (jogador): gatilho pressionado/solto. */
	void SetTriggerHeld(bool bHeld);

	/** Local (jogador): pede recarga. */
	void RequestReload();

	/** Servidor: disparo de bot (ou chamado após validação de ServerFire). Retorna true se disparou. */
	bool FireFromServer(const FVector& AimDirection);

	/** Ponto de saída dos projéteis (calculado igual em cliente e servidor). */
	FVector GetMuzzleLocation() const;

	/** Servidor: cancela rajadas e recarga (morte/fim de rodada). */
	void ServerResetState();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Classe do projétil. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Weapon")
	TSubclassOf<ARatProjectile> ProjectileClass;

protected:
	/** Cliente: pede o disparo para o PONTO sob a mira (o servidor mira da boca do cano até ele). */
	UFUNCTION(Server, Reliable)
	void ServerFire(FVector_NetQuantize10 AimTarget);

	UFUNCTION(Server, Reliable)
	void ServerReload();

	UFUNCTION()
	void OnRep_WeaponType();

	UFUNCTION()
	void OnRep_Reloading();
	/** Som da recarga (início/fim): o dono ouve em 2D, os outros no lugar. */
	void PlayReloadSound(bool bStart) const;
	bool bDryClicked = false;

private:
	ARatCharacter* GetRat() const;
	bool CanFireNow(double Now) const;
	void SpawnProjectile(const FVector& AimTarget);
	/** Direção da boca do cano até o alvo já compensando a queda do projétil (arco baixo). */
	FVector BallisticDirection(const FVector& From, const FVector& Target) const;
	bool FireAtTarget(const FVector& AimTarget);
	void FireBurstShot();
	void StartReload();
	void FinishReload();
	FVector ComputeLocalAimTarget() const;

	UPROPERTY(ReplicatedUsing = OnRep_WeaponType)
	ERatWeaponType WeaponType = ERatWeaponType::CheesePistol;

	UPROPERTY(Replicated)
	int32 Ammo = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Reloading)
	bool bReloading = false;

	UPROPERTY(Replicated)
	float ReloadStartServerTime = 0.f;

	bool bTriggerHeld = false;
	double LastLocalFireTime = -100.0;
	double LastServerFireTime = -100.0;
	int32 PendingBurstShots = 0;
	FVector PendingBurstTarget = FVector::ZeroVector;
	FTimerHandle BurstTimer;
	FTimerHandle ReloadTimer;
};
