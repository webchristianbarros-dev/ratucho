#pragma once

#include "CoreMinimal.h"
#include "Game/RatuchoTypes.h"
#include "GameFramework/Character.h"
#include "RatCharacter.generated.h"

class USpringArmComponent;
class UCameraComponent;
class USceneComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class URatMovementComponent;
class URatWeaponComponent;
class URatPuppetComponent;
class UStaticMesh;
class ACheese;
struct FInputActionValue;

/**
 * Rato jogável (jogador humano ou bot) — mesmo personagem e mesmas regras para ambos.
 *
 * Autoridade: vida, dano, morte e invulnerabilidade são alterados só no servidor
 * e replicados. O cliente local envia input (movimento via CharacterMovement,
 * disparo/queijo via RPC Server*).
 */
UCLASS(Blueprintable)
class RATUCHO_API ARatCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ARatCharacter(const FObjectInitializer& ObjectInitializer);

	// --- Acesso ------------------------------------------------------------
	UFUNCTION(BlueprintPure, Category = "Ratucho") URatMovementComponent* GetRatMovement() const { return RatMovement; }
	UFUNCTION(BlueprintPure, Category = "Ratucho") URatWeaponComponent* GetWeapon() const { return Weapon; }
	UFUNCTION(BlueprintPure, Category = "Ratucho") float GetHealth() const { return Health; }
	UFUNCTION(BlueprintPure, Category = "Ratucho") float GetMaxHealth() const { return MaxHealth; }
	UFUNCTION(BlueprintPure, Category = "Ratucho") bool IsDead() const { return bIsDead; }
	UFUNCTION(BlueprintPure, Category = "Ratucho") bool IsInvulnerable() const;
	UFUNCTION(BlueprintPure, Category = "Ratucho") bool IsCarryingCheese() const { return bCarryingCheese; }
	/** Botão direito segurado: mira (zoom; o rifle vira luneta e acerta exato). */
	bool IsAiming() const { return bAiming; }
	/** Testes automáticos: liga/desliga a mira como o botão direito. */
	void SetAimingForTest(bool bOn) { bAiming = bOn; ServerSetAiming(bOn); }

	/** Buraco de rato em que o rato está agora (para o HUD e a interação E). */
	class ARatTunnel* GetOverlappingTunnel() const;
	USceneComponent* GetCheeseSocket() const { return CheeseSocket; }

	/** Nome legível para HUD/feed. */
	FString GetDisplayName() const;

	// --- Regras (servidor) ---------------------------------------------------
	/** Chamado pelo GameMode logo após o spawn. */
	void ServerInitForRound(ERatWeaponType WeaponType, float InvulnerabilitySeconds);

	/** Congela o rato no fim da rodada. */
	void ServerFreeze();

	virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;
	virtual void FellOutOfWorld(const UDamageType& DmgType) override;
	/** O gato pegou o rato: morre na hora (servidor). */
	void KillByCat();
	bool WasKilledByCat() const { return bKilledByCat; }
	/** Servidor: arma e região do próximo dano (chamado logo antes de TakeDamage pelos tiros). */
	void SetPendingHitInfo(ERatWeaponType InWeapon, bool bHead) { PendingHitWeapon = static_cast<uint8>(InWeapon); bPendingHitHead = bHead; }
	/** Arma do golpe final (255 = outro: queda, gato, atropelamento) e se foi na cabeça. */
	uint8 GetKillWeapon() const { return KillWeapon; }
	bool WasKillHeadshot() const { return bKillHead; }

	/** Veículo que este rato está dirigindo (nulo a pé). Definido pelo veículo, no servidor. */
	class ARatVehicle* GetDrivenVehicle() const { return DrivenVehicle; }
	void SetDrivenVehicle(class ARatVehicle* Vehicle);
	/** Veículo livre mais perto que dá para entrar agora (para o HUD e o E). */
	class ARatVehicle* FindEnterableVehicle() const;

	// --- Notificações (todas as máquinas) ------------------------------------
	void OnCheeseCarryChanged(bool bCarrying);
	void UpdateWeaponVisual(ERatWeaponType WeaponType);
	/** Local: o jogador apertou o gatilho e um disparo foi pedido (vira para a mira). */
	void NotifyLocalFired();
	/** Bots (servidor): encara a mira enquanto luta. */
	void SetCombatFacing(bool bEnable);
	/** Todas as máquinas: um projétil deste rato apareceu (recuo visual da arma). */
	void NotifyFiredVisual() { LastFireVisualTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0; }

	// --- ACharacter ----------------------------------------------------------
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual void OnJumped_Implementation() override;
	virtual void OnMovementModeChanged(EMovementMode PrevMovementMode, uint8 PreviousCustomMode = 0) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void OnRep_PlayerState() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// --- Parâmetros ------------------------------------------------------------
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ratucho|Health", meta = (ClampMin = "1"))
	float MaxHealth = 120.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ratucho|Camera")
	float LookSensitivity = 0.45f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ratucho|Visual")
	float HardLandingSpeed = 900.f;

	// --- Componentes -----------------------------------------------------------
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Camera") TObjectPtr<USpringArmComponent> CameraBoom;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Camera") TObjectPtr<UCameraComponent> FollowCamera;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Combat") TObjectPtr<URatWeaponComponent> Weapon;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Visual") TObjectPtr<USceneComponent> VisualRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Visual") TObjectPtr<USceneComponent> CheeseSocket;
	/** Rato modelado no Blender (SK_Rat) com animação procedural. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Visual") TObjectPtr<URatPuppetComponent> Puppet;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ratucho|Visual") TObjectPtr<UStaticMeshComponent> WeaponMesh;
	/** Malhas das 4 armas (ordem de ERatWeaponType). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Visual") TArray<TObjectPtr<UStaticMesh>> WeaponMeshAssets;
	/** Correção da pegada da arma atual (mão no cabo, cano para a frente). */
	FTransform WeaponGripFix = FTransform::Identity;
	float HeldGunLength = 20.f;   // cm da empunhadura à boca (mão de apoio)

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual bool CanJumpInternal_Implementation() const override;

	void Input_Move(const FInputActionValue& Value);
	void Input_Look(const FInputActionValue& Value);
	void Input_SprintStarted(const FInputActionValue& Value);
	void Input_SprintCompleted(const FInputActionValue& Value);
	void Input_JumpStarted(const FInputActionValue& Value);
	void Input_JumpCompleted(const FInputActionValue& Value);
	void Input_FireStarted(const FInputActionValue& Value);
	void Input_FireCompleted(const FInputActionValue& Value);
	void Input_Interact(const FInputActionValue& Value);
	void Input_ThrowCheese(const FInputActionValue& Value);
	void Input_Reload(const FInputActionValue& Value);

	UFUNCTION(Server, Reliable) void ServerInteract();
	UFUNCTION(Server, Reliable) void ServerSelectWeapon(ERatWeaponType NewType);
	void Input_Weapon1(const FInputActionValue& Value);
	void Input_Weapon2(const FInputActionValue& Value);
	void Input_Weapon3(const FInputActionValue& Value);
	void Input_Weapon4(const FInputActionValue& Value);
	void Input_WeaponNext(const FInputActionValue& Value);
	UFUNCTION(Server, Reliable) void ServerThrowCheese();
	void Input_MoveCompleted(const FInputActionValue& Value);
	void Input_AimStarted(const FInputActionValue& Value);
	void Input_AimCompleted(const FInputActionValue& Value);
	UFUNCTION(Server, Reliable) void ServerSetAiming(bool bOn);
	UPROPERTY(Replicated) bool bAiming = false;
	float AimBlend = 0.f;
	double LastLookInputTime = -100.0;   // câmera do veículo só volta para trás com o mouse parado
	float DefaultFOV = 90.f;
	float DefaultArm = 200.f;
	UFUNCTION(Server, Unreliable) void ServerDriveInput(FVector2D Input);
	UFUNCTION(Server, Reliable) void ServerVehicleDrift(bool bOn);
	UFUNCTION(Server, Reliable) void ServerVehicleBoost(bool bOn);
	UFUNCTION() void OnRep_DrivenVehicle();
	void ApplyDrivingState();
	void SendDriveInput(const FVector2D& Input);
	UPROPERTY(ReplicatedUsing = OnRep_DrivenVehicle) TObjectPtr<class ARatVehicle> DrivenVehicle;
	FVector2D LastDriveInput = FVector2D(99.f, 99.f);
	double LastDriveSend = 0.0;

	UFUNCTION() void OnRep_Health(float OldHealth);
	UFUNCTION() void OnRep_IsDead();

private:
	void Die(AController* Killer);
	void ApplyColors();
	void UpdateAnimation(float DeltaSeconds);
	ACheese* FindCheese() const;

	UPROPERTY(Transient) TObjectPtr<URatMovementComponent> RatMovement;

	UPROPERTY(ReplicatedUsing = OnRep_Health) float Health = 100.f;
	UPROPERTY(ReplicatedUsing = OnRep_IsDead) bool bIsDead = false;
	bool bKilledByCat = false;
	UPROPERTY(Replicated) double InvulnerableUntil = 0.0;
	/** Direção do golpe final (o corpo voa para lá). Zero = cai no lugar. */
	UPROPERTY(Replicated) FVector_NetQuantizeNormal DeathDir = FVector::ZeroVector;
	UPROPERTY(Replicated) bool bKillHead = false;
	uint8 PendingHitWeapon = 255;
	bool bPendingHitHead = false;
	uint8 KillWeapon = 255;
	FVector LastHitDir = FVector::ZeroVector;
	float HurtTilt = 0.f;   // tranco visual ao levar dano
	FRotator AliveRot = FRotator::ZeroRotator;
	/** Giro visual suavizado (graus que o corpo desenhado ainda está atrás da rotação física). */
	float VisualYawOffset = 0.f;
	float LastActorYaw = 0.f;
	bool bVisualYawInit = false;
	/** Degrau suavizado (cm que o corpo desenhado ainda está atrás da cápsula na vertical). */
	float VisualZOffset = 0.f;
	float LastActorZ = 0.f;
	bool bWasWalkingVisual = false;
	float KillCamBlend = 0.f;

	/** Último atacante válido (para crédito de eliminação). Só no servidor. */
	TWeakObjectPtr<AController> LastDamager;

	bool bCarryingCheese = false;
	double CombatFacingUntil = 0.0;
	bool bCombatFacing = false;
	double LastFireVisualTime = -100.0;
	// coice da câmera (local)
	float RecoilPending = 0.f;
	float RecoilToRecover = 0.f;
	float RecoilYawPending = 0.f;
public:
	/** Segundos desde o último tiro visto (mira abre e fecha). */
	float GetSecondsSinceFired() const { return GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds() - LastFireVisualTime) : 99.f; }
private:

	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> FurMIDs;

	/** Material por personagem (índice = ERatCharacterType): Pip, Neve, Vovo. */
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> CharacterMaterials;
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> CharacterMeshes;
	/** Acessórios vestidos (cabeça, olhos, pescoço), presos aos ossos head/head/chest. */
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> AccessoryComps;
	UPROPERTY() TArray<TObjectPtr<USkeletalMeshComponent>> ClothComps;   // roupa de cima e de baixo (3D)
	bool bHiddenForCamera = false;   // rato escondido para o dono quando a câmera encosta nele
	void ApplyAccessories();
	FLinearColor FurColor = FLinearColor(0.5f, 0.45f, 0.42f);
	float DamageFlash = 0.f;
	bool bFlashActive = false;
	FVector VisualScale = FVector::OneVector;
	float LastFallSpeed = 0.f;
	float DeathAnim = 0.f;
	float CelebrateTime = 0.f;
	float LastConfetti = -1.f;
};
