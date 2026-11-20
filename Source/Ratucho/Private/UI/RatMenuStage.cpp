#include "UI/RatMenuStage.h"

#include "Characters/RatPuppetComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Game/RatuchoTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"
#include "Misc/CommandLine.h"
#include "TextureResource.h"
#include "Components/SkeletalMeshComponent.h"

namespace
{
	constexpr int32 CapW = 900;
	constexpr int32 CapH = 1200;
	constexpr float OrthoW = 78.f;    // cm de largura filmados (o rato tem ~72 cm + chapéu)
	constexpr float CamZ = 50.f;      // centro da imagem (cm acima dos pés)
}

ARatMenuStage::ARatMenuStage()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	Spin = CreateDefaultSubobject<USceneComponent>(TEXT("Spin"));
	Spin->SetupAttachment(Root);

	Puppet = CreateDefaultSubobject<URatPuppetComponent>(TEXT("Puppet"));
	Puppet->SetupAttachment(Spin);
	Puppet->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));   // malha olha para +Y; o ator para +X (igual ao rato do jogo)
	Puppet->SetCastShadow(true);

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkPedrinho(TEXT("/Game/Ratucho/Characters/RatHQ/SK_RatHQ_Pedrinho.SK_RatHQ_Pedrinho"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkNina(TEXT("/Game/Ratucho/Characters/RatHQ/SK_RatHQ_Nina.SK_RatHQ_Nina"));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkJuno(TEXT("/Game/Ratucho/Characters/RatHQ/SK_RatHQ_Juno.SK_RatHQ_Juno"));
	CharacterMeshes = { SkPedrinho.Object, SkNina.Object, SkJuno.Object };
	if (SkPedrinho.Succeeded()) { Puppet->SetSkinnedAssetAndUpdate(SkPedrinho.Object); }

	WeaponMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Weapon"));
	WeaponMesh->SetupAttachment(Puppet);
	WeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W0(RatuchoDefaults::WeaponArt(ERatWeaponType::CheesePistol).MeshPath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W1(RatuchoDefaults::WeaponArt(ERatWeaponType::Rifle).MeshPath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W2(RatuchoDefaults::WeaponArt(ERatWeaponType::KetchupCannon).MeshPath);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> W3(RatuchoDefaults::WeaponArt(ERatWeaponType::GooGun).MeshPath);
	WeaponMeshes = { W0.Object, W1.Object, W2.Object, W3.Object };

	for (int32 i = 0; i < 3; ++i)
	{
		UStaticMeshComponent* A = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Acc%d"), i));
		A->SetupAttachment(Puppet);
		A->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		A->SetVisibility(false);
		AccessoryComps.Add(A);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		USkeletalMeshComponent* K = CreateDefaultSubobject<USkeletalMeshComponent>(*FString::Printf(TEXT("Cloth%d"), i));
		K->SetupAttachment(Puppet);
		K->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		K->bUseBoundsFromLeaderPoseComponent = true;
		K->SetVisibility(false);
		ClothComps.Add(K);
	}

	// luz de estúdio: principal quente na frente-esquerda, preenchimento fria, contorno atrás
	auto MakeLight = [this](const TCHAR* Name, const FVector& At, float Cd, const FLinearColor& Col, bool bShadow)
	{
		UPointLightComponent* L = CreateDefaultSubobject<UPointLightComponent>(Name);
		L->SetupAttachment(Root);
		L->SetRelativeLocation(At);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(Cd);
		L->SetLightColor(Col);
		L->SetAttenuationRadius(800.f);
		L->SetCastShadows(bShadow);
		L->SetSourceRadius(60.f);   // fonte grande = brilho suave (sem manchas estouradas)
		Lights.Add(L);
	};
	MakeLight(TEXT("Key"), FVector(220.f, -170.f, 190.f), 70.f, FLinearColor(1.f, 0.93f, 0.82f), true);
	MakeLight(TEXT("Fill"), FVector(240.f, 200.f, 70.f), 50.f, FLinearColor(0.8f, 0.88f, 1.f), false);
	MakeLight(TEXT("Rim"), FVector(-200.f, 60.f, 170.f), 60.f, FLinearColor(1.f, 0.85f, 0.65f), false);

	auto MakeCapture = [this](const TCHAR* Name) -> USceneCaptureComponent2D*
	{
		USceneCaptureComponent2D* C = CreateDefaultSubobject<USceneCaptureComponent2D>(Name);
		C->SetupAttachment(Root);
		C->SetRelativeLocation(FVector(400.f, 0.f, CamZ));
		C->SetRelativeRotation(FRotator(0.f, 180.f, 0.f));
		C->ProjectionType = ECameraProjectionMode::Orthographic;
		C->OrthoWidth = OrthoW;
		C->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
		C->bCaptureEveryFrame = false;
		C->bCaptureOnMovement = false;
		C->ShowFlags.SetFog(false);
		C->ShowFlags.SetAtmosphere(false);
		C->ShowFlags.SetMotionBlur(false);
		C->ShowFlags.SetBloom(false);
		C->ShowFlags.SetGrain(false);
		return C;
	};
	CaptureColor = MakeCapture(TEXT("CaptureColor"));
	CaptureColor->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	// exposição fixa (sem adaptação ao fundo preto)
	CaptureColor->PostProcessSettings.bOverride_AutoExposureMethod = true;
	CaptureColor->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
	CaptureColor->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	CaptureColor->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
	CaptureColor->PostProcessSettings.bOverride_AutoExposureBias = true;
	CaptureColor->PostProcessSettings.AutoExposureBias = 0.f;
	CaptureColor->bAlwaysPersistRenderingState = true;   // histórico do anti-serrilhado (bordas lisas)
}

void ARatMenuStage::BeginPlay()
{
	Super::BeginPlay();
	ColorRT = NewObject<UTextureRenderTarget2D>(this);
	ColorRT->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA8_SRGB;
	ColorRT->ClearColor = FLinearColor::Black;
	ColorRT->InitAutoFormat(CapW, CapH);
	ColorRT->UpdateResourceImmediate(true);
	CaptureColor->TextureTarget = ColorRT;
	CaptureColor->ShowOnlyComponents.Reset();
	CaptureColor->ShowOnlyComponents.Add(Puppet);
	CaptureColor->ShowOnlyComponents.Add(WeaponMesh);
	for (UStaticMeshComponent* A : AccessoryComps) { CaptureColor->ShowOnlyComponents.Add(A); }
	for (USkeletalMeshComponent* K : ClothComps) { CaptureColor->ShowOnlyComponents.Add(K); }
	// o estúdio fica longe da câmera do jogador: sem isto o streaming de texturas deixa só as mips pequenas (rato borrado/cinza)
	for (UActorComponent* AC : GetComponents())
	{
		if (UPrimitiveComponent* P = Cast<UPrimitiveComponent>(AC)) { P->bForceMipStreaming = true; }
	}
	if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Ratucho/UI/M_UI_Stage.M_UI_Stage")))
	{
		UIMaterial = UMaterialInstanceDynamic::Create(M, this);
		UIMaterial->SetTextureParameterValue(TEXT("Color"), ColorRT);
	}
	ApplyLook();
	ChooseAct();
	// os estúdios se revezam na filmagem (um por quadro): o menu não engasga com duas capturas por quadro
	static int32 StageCounter = 0;
	CaptureParity = StageCounter++ % 2;
	// carrega de uma vez (durante a abertura) todas as roupas e acessórios: escolher um item não trava o menu
	static TWeakObjectPtr<UWorld> PreloadWorld;   // uma vez a cada vez que o menu abre
	if (PreloadWorld.Get() != GetWorld())
	{
		PreloadWorld = GetWorld();
		const double T0 = FPlatformTime::Seconds();
		for (int32 C = 0; C < 3; ++C)
		{
			const FString Rat = RatuchoDefaults::CharacterAssetName(static_cast<ERatCharacterType>(C));
			for (int32 S = 0; S < 5; ++S)
			{
				const TArrayView<const FRatAccessory> Cat = RatuchoDefaults::Accessories(S);
				for (int32 i = 0; i < Cat.Num(); ++i)
				{
					const FString Path = S < 3
						? FString::Printf(TEXT("/Game/Ratucho/Characters/Ratazana/Accessories/SM_Acc_%s_%s.SM_Acc_%s_%s"), Cat[i].Id, *Rat, Cat[i].Id, *Rat)
						: FString::Printf(TEXT("/Game/Ratucho/Characters/RatHQ/Garments/SK_GarmentHQ_%s_%s.SK_GarmentHQ_%s_%s"), Cat[i].Id, *Rat, Cat[i].Id, *Rat);
					if (UObject* O = LoadObject<UObject>(nullptr, *Path)) { Preloaded.Add(O); }
					if (S >= 3)
					{
						if (UTexture* T = RatuchoDefaults::ClothSkinLayer(S - 3, i, Rat)) { Preloaded.Add(T); }
					}
				}
			}
		}
		UE_LOG(LogTemp, Display, TEXT("[Stage] %d itens de roupa pré-carregados em %.2f s"), Preloaded.Num(), FPlatformTime::Seconds() - T0);
	}
}

void ARatMenuStage::SetLook(int32 InCharacter, const int32 (&InAcc)[5], int32 InWeapon)
{
	bool bChanged = InCharacter != Character || InWeapon != Weapon;
	for (int32 i = 0; i < 5; ++i) { bChanged |= InAcc[i] != Acc[i]; Acc[i] = InAcc[i]; }
	Character = InCharacter; Weapon = InWeapon;
	if (bChanged) { bDirty = true; }
}

void ARatMenuStage::SetLive(bool bInLive)
{
	bLive = bInLive;
	CaptureColor->bCaptureEveryFrame = false;   // filma no Tick, em quadros alternados
	SetActorTickEnabled(bLive);
	Puppet->SetComponentTickEnabled(bLive);
}

void ARatMenuStage::ApplyLook()
{
	bDirty = false;
	const int32 C = FMath::Clamp(Character, 0, 2);
	if (CharacterMeshes.IsValidIndex(C) && CharacterMeshes[C] && Puppet->GetSkinnedAsset() != CharacterMeshes[C])
	{
		// tira os materiais do rato anterior (senão a Nina/Juno ficam com a textura do Pedrinho na UV delas)
		Puppet->EmptyOverrideMaterials();
		Puppet->SetSkinnedAssetAndUpdate(CharacterMeshes[C]);
	}
	const FString Rat = RatuchoDefaults::CharacterAssetName(static_cast<ERatCharacterType>(C));
	// roupas: peças 3D que seguem o esqueleto do rato + mangas pintadas na pele (TopTex do M_RatSkin)
	SkinMIDs.Reset();
	for (int32 Slot = 0; Slot < Puppet->GetNumMaterials(); ++Slot)
	{
		if (UMaterialInstanceDynamic* MID = Puppet->CreateDynamicMaterialInstance(Slot)) { SkinMIDs.Add(MID); }
	}
	for (int32 k = 0; k < 2; ++k)
	{
		const int32 Choice = Acc[3 + k];
		RatuchoDefaults::ApplyCloth(ClothComps.IsValidIndex(k) ? ClothComps[k].Get() : nullptr, Puppet, k, Choice, Rat);
		UTexture* T = RatuchoDefaults::ClothSkinLayer(k, Choice, Rat);
		for (UMaterialInstanceDynamic* MID : SkinMIDs) { if (T) { MID->SetTextureParameterValue(k == 0 ? TEXT("TopTex") : TEXT("BottomTex"), T); } }
	}
	// acessórios presos aos ossos (o FBX está no espaço do personagem: desfaz a pose de referência do osso)
	if (const USkeletalMesh* SK = Cast<USkeletalMesh>(Puppet->GetSkinnedAsset()))
	{
		static const FName Bones[3] = { TEXT("head"), TEXT("head"), TEXT("chest") };
		const FReferenceSkeleton& Ref = SK->GetRefSkeleton();
		for (int32 S = 0; S < 3; ++S)
		{
			UStaticMeshComponent* A = AccessoryComps[S];
			const TArrayView<const FRatAccessory> Cat = RatuchoDefaults::Accessories(S);
			UStaticMesh* M = Cat.IsValidIndex(Acc[S]) ? LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Ratucho/Characters/Ratazana/Accessories/SM_Acc_%s_%s.SM_Acc_%s_%s"),
				Cat[Acc[S]].Id, *Rat, Cat[Acc[S]].Id, *Rat)) : nullptr;
			const int32 BI = Ref.FindBoneIndex(Bones[S]);
			if (!M || BI == INDEX_NONE)
			{
				A->SetVisibility(false);
				continue;
			}
			FTransform BoneCS = Ref.GetRefBonePose()[BI];
			for (int32 P = Ref.GetParentIndex(BI); P != INDEX_NONE; P = Ref.GetParentIndex(P)) { BoneCS = BoneCS * Ref.GetRefBonePose()[P]; }
			A->SetStaticMesh(M);
			A->AttachToComponent(Puppet, FAttachmentTransformRules::KeepRelativeTransform, Bones[S]);
			A->SetRelativeTransform(BoneCS.Inverse());
			A->SetVisibility(true);
		}
	}
	// arma na mão
	const int32 W = FMath::Clamp(Weapon, 0, 3);
	if (WeaponMeshes.IsValidIndex(W) && WeaponMeshes[W]) { WeaponMesh->SetStaticMesh(WeaponMeshes[W]); }
	WeaponMesh->SetVisibility(false);   // no menu o rato fica de mãos livres (a arma aparece só na partida)
	const FRatWeaponArt& Art = RatuchoDefaults::WeaponArt(static_cast<ERatWeaponType>(W));
	const FQuat R(FVector::UpVector, FMath::DegreesToRadians(Art.Yaw));
	WeaponGripFix = FTransform(R, R.RotateVector(-Art.Grip));
}

void ARatMenuStage::ChooseAct()
{
	// sorteia a próxima "cena" (parado aparece mais, para não ficar agitado demais)
	// no menu o rato está sem arma (mãos livres): sem a cena de atirar
	static const EAct Bag[] = { EAct::Idle, EAct::Idle, EAct::LookAround, EAct::Hop, EAct::Spin, EAct::Strut, EAct::Strut, EAct::LookAround };
	EAct Next = Bag[FMath::RandRange(0, UE_ARRAY_COUNT(Bag) - 1)];
	if (Next == Act && Next != EAct::Idle) { Next = EAct::Idle; }
	Act = Next;
	ActTime = 0.f;
	switch (Act)
	{
	case EAct::Idle:       ActLen = FMath::FRandRange(1.8f, 3.2f); break;
	case EAct::LookAround: ActLen = 2.6f; break;
	case EAct::Hop:        ActLen = 1.1f; break;
	case EAct::Spin:       ActLen = 1.3f; break;
	case EAct::Strut:      ActLen = 2.4f; break;
	case EAct::ShowOff:    ActLen = 1.8f; break;
	}
}

void ARatMenuStage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bDirty) { ApplyLook(); }
	const float Dt = FMath::Min(DeltaSeconds, 0.05f);
	Time += Dt;
	ActTime += Dt;
	if (ActTime >= ActLen) { ChooseAct(); }
	const float A = FMath::Clamp(ActTime / ActLen, 0.f, 1.f);

	FRatPoseInput In;
	In.WalkSpeed = 440.f;
	In.bUnarmed = true;   // menu: mãos livres, braços relaxados
	float Yaw = 28.f + FacingYaw;   // 3/4, como os retratos
	float Lift = 0.f;
	switch (Act)
	{
	case EAct::LookAround:
		Yaw += 38.f * FMath::Sin(A * 2.f * PI);
		break;
	case EAct::Hop:
	{
		const float H = FMath::Sin(A * PI);
		Lift = 22.f * H;
		In.bFalling = A > 0.1f && A < 0.9f;
		In.VerticalSpeed = FMath::Cos(A * PI) * 500.f;
		break;
	}
	case EAct::Spin:
		Yaw += 360.f * FMath::InterpEaseInOut(0.f, 1.f, A, 2.f);
		Lift = 10.f * FMath::Sin(A * PI);
		In.bFalling = A > 0.15f && A < 0.85f;
		break;
	case EAct::Strut:
		In.Speed2D = 230.f * FMath::Min(1.f, FMath::Min(A, 1.f - A) * 6.f);   // anda no lugar (entra e sai suave)
		Yaw += 10.f * FMath::Sin(Time * 2.f);
		break;
	case EAct::ShowOff:
		// aponta a arma e "atira" duas vezes
		In.AimPitch = 12.f;
		In.RecoilAlpha = FMath::Max(0.f, 1.f - FMath::Fmod(ActTime, 0.6f) / 0.18f) * (ActTime > 0.4f ? 1.f : 0.f);
		Yaw -= 18.f;
		break;
	default:
		Yaw += 6.f * FMath::Sin(Time * 0.9f);
		break;
	}
	// Teste da pegada/marcha (linha de comando): -RatMenuArmed [-RatMenuAim] [-RatMenuWalk|-RatMenuRun|-RatMenuJump] [-RatMenuYaw=90]
	static const bool bArmedTest = FParse::Param(FCommandLine::Get(), TEXT("RatMenuArmed"));
	if (bArmedTest)
	{
		static const bool bAimT = FParse::Param(FCommandLine::Get(), TEXT("RatMenuAim"));
		static const bool bWalkT = FParse::Param(FCommandLine::Get(), TEXT("RatMenuWalk"));
		static const bool bRunT = FParse::Param(FCommandLine::Get(), TEXT("RatMenuRun"));
		static const bool bJumpT = FParse::Param(FCommandLine::Get(), TEXT("RatMenuJump"));
		static float TestYaw = 28.f;
		static const bool bYaw = FParse::Value(FCommandLine::Get(), TEXT("RatMenuYaw="), TestYaw);
		In = FRatPoseInput();
		In.WalkSpeed = 440.f;
		In.bAiming = bAimT;
		In.AimPitch = bAimT ? 5.f : 0.f;
		In.GunLength = 25.f;
		In.Speed2D = bRunT ? 680.f : (bWalkT ? 380.f : 0.f);
		In.bSprintGait = bRunT;
		In.bFalling = bJumpT;
		In.VerticalSpeed = bJumpT ? 200.f : 0.f;
		Yaw = bYaw ? TestYaw : 28.f;
		Lift = bJumpT ? 18.f : 0.f;
		WeaponMesh->SetVisibility(true);
	}
	Spin->SetRelativeLocationAndRotation(FVector(0.f, 0.f, Lift), FRotator(0.f, Yaw, 0.f));
	Puppet->UpdatePuppet(In, Dt);
	WeaponMesh->SetRelativeTransform(WeaponGripFix * Puppet->GetWeaponTransform());
	if (bLive && (GFrameCounter + CaptureParity) % 2 == 0)
	{
		CaptureColor->CaptureSceneDeferred();
	}
}
