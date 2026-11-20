#pragma once

#include "CoreMinimal.h"
#include "RatuchoTypes.generated.h"

UENUM(BlueprintType)
enum class ERatWeaponType : uint8
{
	CheesePistol  UMETA(DisplayName = "Pistola de Queijo"),
	Rifle         UMETA(DisplayName = "Rifle"),
	KetchupCannon UMETA(DisplayName = "Canhão de Ketchup"),
	GooGun        UMETA(DisplayName = "Pistola de Gosma"),
	Count         UMETA(Hidden)
};

/** Personagens jogáveis (mesmo esqueleto e regras; muda só o visual). */
UENUM(BlueprintType)
enum class ERatCharacterType : uint8
{
	Pip  UMETA(DisplayName = "Pip"),
	Neve UMETA(DisplayName = "Neve"),
	Vovo UMETA(DisplayName = "Vovô"),
	Count UMETA(Hidden)
};

/** Clima da partida (sorteado no início de cada rodada). */
UENUM(BlueprintType)
enum class ERatWeather : uint8
{
	SunnyDay,
	Sunset,
	RainyNight
};

UENUM(BlueprintType)
enum class ERatMatchPhase : uint8
{
	Warmup,
	InProgress,
	Ended
};

UENUM(BlueprintType)
enum class ERatCheeseEvent : uint8
{
	Spawned,
	PickedUp,
	Thrown,
	DroppedOnDeath,
	DroppedOnLeave
};

/** Parâmetros de balanceamento de uma arma (todos ajustáveis sem tocar em lógica). */
USTRUCT(BlueprintType)
struct RATUCHO_API FRatWeaponStats
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon") FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon") FText Description;
	/** Dano por projétil. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float Damage = 34.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "100")) float ProjectileSpeed = 3600.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float ProjectileGravityScale = 0.35f;
	/** Alcance máximo (cm); define o tempo de vida do projétil. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "100")) float MaxRange = 4500.f;
	/** Dispersão (meio-ângulo do cone, graus). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float SpreadDegrees = 0.5f;
	/** Projéteis por gatilho (rajada). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "1")) int32 ShotsPerTrigger = 1;
	/** Intervalo entre tiros da mesma rajada (s). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float BurstShotInterval = 0.07f;
	/** Intervalo mínimo entre gatilhos (s). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0.02")) float FireInterval = 0.65f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "1")) int32 MagazineSize = 6;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float ReloadTime = 1.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "1")) float ProjectileRadius = 9.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon") FVector ProjectileScale = FVector(0.12f, 0.12f, 0.16f);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon") FLinearColor ProjectileColor = FLinearColor(0.6f, 0.4f, 0.2f);
	/** Dano em área no impacto (0 = sem área). Raio em cm; dano cai até 30% na borda. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float SplashRadius = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0")) float SplashDamage = 0.f;
	/** Alcance que os bots consideram "efetivo" para abrir fogo (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "100")) float BotEngageRange = 2600.f;
};

/** Perfil de personalidade de um bot. */
USTRUCT(BlueprintType)
struct RATUCHO_API FRatBotProfile
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot") FString Name;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot") FString Trait;
	/** Vontade de procurar combate (0–1). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float Aggression = 0.5f;
	/** Prioridade de ir atrás do queijo (0–1). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float CheesePriority = 0.5f;
	/** Preferência por alvos enfraquecidos (0–1). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float Opportunism = 0.3f;
	/** Tendência a flanquear ao perseguir (0–1). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float FlankBias = 0.f;
	/** Fração da vida abaixo da qual foge (0–1). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float CautionHealth = 0.25f;
	/** Chance de mudar de ideia aleatoriamente (0–1). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float Unpredictability = 0.1f;
	/** Chance de pegar um veículo livre próximo quando o destino está longe. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0", ClampMax = "1")) float VehicleLove = 0.6f;
	/** Erro de mira base (graus). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot", meta = (ClampMin = "0")) float AimErrorDegrees = 3.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot") FLinearColor Color = FLinearColor::Gray;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot") ERatWeaponType PreferredWeapon = ERatWeaponType::CheesePistol;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bot") ERatCharacterType Character = ERatCharacterType::Pip;
};

/** Aparência de cada arma (malhas próprias RATAZANA). Posições em cm no espaço da malha da arma. */
struct FRatWeaponArt
{
	const TCHAR* MeshPath;
	const TCHAR* ProjectilePath;
	const TCHAR* IconPath;
	const TCHAR* ShortName;
	FVector Grip;        // onde a mão segura
	FVector Muzzle;      // por onde sai o tiro
	float Yaw;           // gira a arma para o cano apontar para a frente do personagem
	float ProjectileScale;
	FLinearColor Trail;
};

/** Acessório vestível (malha por personagem: SM_Acc_<Id>_<Personagem>). */
struct FRatAccessory
{
	const TCHAR* Id;
	const TCHAR* Name;
};

namespace RatuchoDefaults
{
	RATUCHO_API const FRatWeaponArt& WeaponArt(ERatWeaponType Type);
	/** Slot 0 = cabeça, 1 = olhos, 2 = pescoço. */
	/** Itens por espaço: 0 cabeça, 1 olhos, 2 pescoço, 3 roupa de cima, 4 roupa de baixo. */
	inline constexpr int32 NumAccessorySlots = 5;
	RATUCHO_API TArrayView<const FRatAccessory> Accessories(int32 Slot);
	RATUCHO_API FString CharacterAssetName(ERatCharacterType Type);
	/** Roupa de corpo 3D (0 = de cima, 1 = de baixo) no componente que segue o esqueleto do rato; -1 esconde. */
	RATUCHO_API void ApplyCloth(class USkeletalMeshComponent* Comp, class USkinnedMeshComponent* Leader, int32 ClothSlot, int32 Choice, const FString& Rat);
	/** Camada pintada na pele do rato para a roupa (só as mangas das de cima); T_Cloth_None quando não há. */
	RATUCHO_API class UTexture* ClothSkinLayer(int32 ClothSlot, int32 Choice, const FString& Rat);
	inline constexpr int32 NumWeapons = static_cast<int32>(ERatWeaponType::Count);
	RATUCHO_API FRatWeaponStats MakeWeaponStats(ERatWeaponType Type);
	RATUCHO_API TArray<FRatBotProfile> MakeBotRoster();
	RATUCHO_API TArray<FLinearColor> MakePlayerColors();
	/** Cor de pelo padrão de cada personagem. */
	RATUCHO_API FLinearColor CharacterFurColor(ERatCharacterType Type);
	RATUCHO_API FText CharacterDisplayName(ERatCharacterType Type);
	RATUCHO_API FText CharacterDescription(ERatCharacterType Type);

	/** Caminhos dos mapas. */
	inline const TCHAR* MenuMap = TEXT("/Game/Ratucho/Maps/L_MainMenu");
	inline const TCHAR* KitchenMap = TEXT("/Game/Ratucho/Maps/Levels/L_CozinhaRatazana");   // cozinha própria (a antiga L_Cozinha fica guardada)
}
