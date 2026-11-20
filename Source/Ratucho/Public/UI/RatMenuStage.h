#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RatMenuStage.generated.h"

class URatPuppetComponent;
class USceneCaptureComponent2D;
class UStaticMeshComponent;
class USkeletalMeshComponent;
class UTextureRenderTarget2D;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USkeletalMesh;
class UStaticMesh;

/**
 * "Estúdio" do menu: o rato 3D de verdade (mesmo esqueleto e animação procedural do jogo), com roupas e acessórios,
 * iluminado e filmado por uma câmera que grava só ele numa textura. O menu mostra essa textura com transparência,
 * então o rato fica vivo e nítido em cima do pedestal (respira, olha em volta, pula, gira, anda, mostra a arma).
 * Só existe no menu (local, sem rede).
 */
UCLASS()
class RATUCHO_API ARatMenuStage : public AActor
{
	GENERATED_BODY()

public:
	ARatMenuStage();

	/** Rato (0 Pedrinho, 1 Nina, 2 Juno) e escolhas de roupa (cabeça, olhos, pescoço, cima, baixo; -1 = nada). */
	void SetLook(int32 Character, const int32 (&Acc)[5], int32 Weapon);
	/** Liga/desliga a filmagem (só filma quando o menu mostra este estúdio). */
	void SetLive(bool bLive);
	/** Olhar para a esquerda ou direita da tela (os ratos de enfeite do início se olham). */
	void SetFacing(float YawOffset) { FacingYaw = YawOffset; }

	/** Material de interface já ligado às capturas (para o pincel do Slate). */
	UMaterialInstanceDynamic* GetUIMaterial() const { return UIMaterial; }
	UTextureRenderTarget2D* GetColorRT() const { return ColorRT; }

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

protected:
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Spin;      // gira o rato (giros e pulinhos)
	UPROPERTY(VisibleAnywhere) TObjectPtr<URatPuppetComponent> Puppet;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> WeaponMesh;
	UPROPERTY(VisibleAnywhere) TArray<TObjectPtr<UStaticMeshComponent>> AccessoryComps;
	UPROPERTY(VisibleAnywhere) TArray<TObjectPtr<USkeletalMeshComponent>> ClothComps;   // roupa de cima e de baixo (3D, seguem o esqueleto)
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneCaptureComponent2D> CaptureColor;
	UPROPERTY(VisibleAnywhere) TArray<TObjectPtr<UPointLightComponent>> Lights;

	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> CharacterMeshes;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> WeaponMeshes;
	UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> ColorRT;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> UIMaterial;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> SkinMIDs;
	UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Preloaded;   // roupas/acessórios carregados na abertura

private:
	void ApplyLook();
	void ChooseAct();

	int32 Character = 0;
	int32 Acc[5] = { -1, -1, -1, -1, -1 };
	int32 Weapon = 0;
	bool bDirty = true;
	bool bLive = false;
	int32 CaptureParity = 0;
	float FacingYaw = 0.f;

	// pequenas "cenas" do rato no menu
	enum class EAct : uint8 { Idle, LookAround, Hop, Spin, Strut, ShowOff };
	EAct Act = EAct::Idle;
	float ActTime = 0.f;
	float ActLen = 2.f;
	float Time = 0.f;
	FTransform WeaponGripFix = FTransform::Identity;
};
