#include "Game/RatuchoTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/Texture.h"

#define LOCTEXT_NAMESPACE "Ratucho"

FRatWeaponStats RatuchoDefaults::MakeWeaponStats(ERatWeaponType Type)
{
	FRatWeaponStats S;
	switch (Type)
	{
	case ERatWeaponType::Rifle:
		// Rifle de luneta: lento e muito forte, bala metálica reta e veloz. Para longe.
		S.DisplayName = LOCTEXT("Rifle", "Rifle");
		S.Description = LOCTEXT("RifleDesc", "Bala metálica certeira e forte. Lento: mire bem.");
		S.Damage = 48.f;
		S.ProjectileSpeed = 24000.f;   // quase instantâneo (sensação de tiro de verdade)
		S.ProjectileGravityScale = 0.02f;
		S.MaxRange = 7000.f;
		S.SpreadDegrees = 1.2f;            // sem mirar (botão direito) é impreciso; mirando, perfeito
		S.FireInterval = 1.15f;
		S.MagazineSize = 4;
		S.ReloadTime = 2.2f;
		S.ProjectileRadius = 10.f;    // raios generosos: o rato é pequeno
		S.BotEngageRange = 4200.f;
		break;

	case ERatWeaponType::KetchupCannon:
		// Canhão de ketchup: bola azul em arco que estoura em área. Ótimo contra grupos e atrás de cobertura.
		S.DisplayName = LOCTEXT("KetchupCannon", "Canhão de Ketchup");
		S.Description = LOCTEXT("KetchupCannonDesc", "Bola pesada em arco que estoura e acerta em volta.");
		S.Damage = 30.f;
		S.SplashRadius = 170.f;
		S.SplashDamage = 24.f;
		S.ProjectileSpeed = 3600.f;
		S.ProjectileGravityScale = 0.75f;
		S.MaxRange = 3800.f;
		S.SpreadDegrees = 0.4f;
		S.FireInterval = 1.0f;
		S.MagazineSize = 3;
		S.ReloadTime = 2.4f;
		S.ProjectileRadius = 16.f;
		S.BotEngageRange = 2200.f;
		break;

	case ERatWeaponType::GooGun:
		// Pistola de gosma: rajada de 3 bolhas verdes, dispersa. Forte de perto.
		S.DisplayName = LOCTEXT("GooGun", "Pistola de Gosma");
		S.Description = LOCTEXT("GooGunDesc", "Rajada de 3 bolhas de gosma. Dispersa: melhor de perto.");
		S.Damage = 9.f;
		S.ProjectileSpeed = 6500.f;
		S.ProjectileGravityScale = 0.2f;
		S.MaxRange = 2400.f;
		S.SpreadDegrees = 2.2f;
		S.ShotsPerTrigger = 3;
		S.BurstShotInterval = 0.08f;
		S.FireInterval = 0.55f;
		S.MagazineSize = 15;
		S.ReloadTime = 2.0f;
		S.ProjectileRadius = 14.f;
		S.BotEngageRange = 1500.f;
		break;

	case ERatWeaponType::CheesePistol:
	default:
		// Pistola de queijo: a arma de base. Cadência boa, bala de queijo com leve queda.
		S.DisplayName = LOCTEXT("CheesePistol", "Pistola de Queijo");
		S.Description = LOCTEXT("CheesePistolDesc", "Balas de queijo rápidas. Equilibrada para qualquer distância.");
		S.Damage = 16.f;
		S.ProjectileSpeed = 11000.f;
		S.ProjectileGravityScale = 0.06f;
		S.MaxRange = 4500.f;
		S.SpreadDegrees = 0.35f;
		S.FireInterval = 0.45f;
		S.MagazineSize = 10;
		S.ReloadTime = 1.5f;
		S.ProjectileRadius = 12.f;
		S.BotEngageRange = 2800.f;
		break;
	}
	return S;
}

TArrayView<const FRatAccessory> RatuchoDefaults::Accessories(int32 Slot)
{
	static const FRatAccessory Head[] = { {TEXT("RedCap"), TEXT("Boné vermelho")}, {TEXT("PirateHat"), TEXT("Chapéu pirata")}, {TEXT("CowboyHat"), TEXT("Chapéu de caubói")},
		{TEXT("Beanie"), TEXT("Gorro azul")}, {TEXT("HardHat"), TEXT("Capacete")}, {TEXT("GreenCap"), TEXT("Boné verde")} };
	static const FRatAccessory Eyes[] = { {TEXT("Goggles"), TEXT("Óculos de aviador")}, {TEXT("Sunglasses"), TEXT("Óculos escuros")}, {TEXT("GogglesRound"), TEXT("Óculos redondos")} };
	static const FRatAccessory Neck[] = { {TEXT("RedScarf"), TEXT("Cachecol vermelho")}, {TEXT("BlueScarf"), TEXT("Cachecol azul")}, {TEXT("Chain"), TEXT("Corrente")} };
	// roupas de corpo: peças 3D SK_Cloth_<Id>_<Rato> (seguem o esqueleto) + mangas pintadas T_Cloth_<Id>_<Rato> (TopTex)
	static const FRatAccessory Top[] = { {TEXT("HoodieBlack"), TEXT("Moletom preto")}, {TEXT("HoodiePink"), TEXT("Moletom rosa")}, {TEXT("DenimVest"), TEXT("Colete jeans")},
		{TEXT("PlaidShirt"), TEXT("Camisa xadrez")}, {TEXT("LabCoat"), TEXT("Jaleco")}, {TEXT("SafetyVest"), TEXT("Colete refletivo")}, {TEXT("SkullTee"), TEXT("Camiseta caveira")} };
	static const FRatAccessory Bottom[] = { {TEXT("JeanShorts"), TEXT("Bermuda jeans")}, {TEXT("CamoShorts"), TEXT("Bermuda camuflada")}, {TEXT("CargoPants"), TEXT("Calça cargo")},
		{TEXT("PlaidSkirt"), TEXT("Saia xadrez")}, {TEXT("SportShorts"), TEXT("Short esportivo")}, {TEXT("StripedPants"), TEXT("Calça listrada")}, {TEXT("Sweatpants"), TEXT("Calça de moletom")}, {TEXT("Jeans"), TEXT("Calça jeans")} };
	switch (Slot)
	{
	case 0: return TArrayView<const FRatAccessory>(Head, UE_ARRAY_COUNT(Head));
	case 1: return TArrayView<const FRatAccessory>(Eyes, UE_ARRAY_COUNT(Eyes));
	case 3: return TArrayView<const FRatAccessory>(Top, UE_ARRAY_COUNT(Top));
	case 4: return TArrayView<const FRatAccessory>(Bottom, UE_ARRAY_COUNT(Bottom));
	default: return TArrayView<const FRatAccessory>(Neck, UE_ARRAY_COUNT(Neck));
	}
}

FString RatuchoDefaults::CharacterAssetName(ERatCharacterType Type)
{
	switch (Type)
	{
	case ERatCharacterType::Neve: return TEXT("Nina");
	case ERatCharacterType::Vovo: return TEXT("Juno");
	default: return TEXT("Pedrinho");
	}
}

void RatuchoDefaults::ApplyCloth(USkeletalMeshComponent* Comp, USkinnedMeshComponent* Leader, int32 ClothSlot, int32 Choice, const FString& Rat)
{
	if (!Comp)
	{
		return;
	}
	const TArrayView<const FRatAccessory> Cat = Accessories(3 + ClothSlot);
	USkeletalMesh* Mesh = nullptr;
	if (Cat.IsValidIndex(Choice))
	{
		const FString Path = FString::Printf(TEXT("/Game/Ratucho/Characters/Ratazana/Garments/SK_Garment_%s_%s.SK_Garment_%s_%s"), Cat[Choice].Id, *Rat, Cat[Choice].Id, *Rat);
		Mesh = LoadObject<USkeletalMesh>(nullptr, *Path);
	}
	if (Comp->GetSkeletalMeshAsset() != Mesh)
	{
		Comp->SetSkeletalMeshAsset(Mesh);
	}
	Comp->SetLeaderPoseComponent(Leader, true);    // mesmo esqueleto do rato: copia a pose a cada quadro
	Comp->SetVisibility(Mesh != nullptr);
}

UTexture* RatuchoDefaults::ClothSkinLayer(int32 ClothSlot, int32 Choice, const FString& Rat)
{
	UTexture* None = LoadObject<UTexture>(nullptr, TEXT("/Game/Ratucho/Characters/Ratazana/Clothes/T_Cloth_None.T_Cloth_None"));
	const TArrayView<const FRatAccessory> Cat = Accessories(3 + ClothSlot);
	// "forro" na pele embaixo da roupa 3D (cor lisa da roupa + mangas): onde o corpo escapa pelas bordas aparece
	// pano, não pelo. A saia não tem: as pernas ficam de fora.
	if (!Cat.IsValidIndex(Choice) || FCString::Strcmp(Cat[Choice].Id, TEXT("PlaidSkirt")) == 0)
	{
		return None;
	}
	const FString Path = FString::Printf(TEXT("/Game/Ratucho/Characters/Ratazana/Clothes/T_Cloth_%s_%s.T_Cloth_%s_%s"), Cat[Choice].Id, *Rat, Cat[Choice].Id, *Rat);
	UTexture* T = LoadObject<UTexture>(nullptr, *Path);
	return T ? T : None;
}

const FRatWeaponArt& RatuchoDefaults::WeaponArt(ERatWeaponType Type)
{
	// Grip/Muzzle medidos nos ícones (vista lateral) de cada arma; cano em +X (a gosma aponta para -X).
	static const FRatWeaponArt Art[] = {
		{ TEXT("/Game/Ratucho/Assets/Ratazana/SM_PistolaQueijo.SM_PistolaQueijo"), TEXT("/Game/Ratucho/Assets/Ratazana/SM_Proj_Queijo.SM_Proj_Queijo"),
		  TEXT("/Game/Ratucho/UI/Textures/T_Icon_PistolaQueijo.T_Icon_PistolaQueijo"), TEXT("Pistola de Queijo"),
		  FVector(-6.7f, 0.f, 11.4f), FVector(13.9f, 0.f, 21.5f), 90.f, 1.3f, FLinearColor(1.f, 0.78f, 0.15f) },
		{ TEXT("/Game/Ratucho/Assets/Ratazana/SM_Rifle.SM_Rifle"), TEXT("/Game/Ratucho/Assets/Ratazana/SM_Proj_Metal.SM_Proj_Metal"),
		  TEXT("/Game/Ratucho/UI/Textures/T_Icon_Rifle.T_Icon_Rifle"), TEXT("Rifle"),
		  FVector(-8.5f, 0.f, 11.5f), FVector(24.5f, 0.f, 16.5f), 90.f, 1.1f, FLinearColor(0.75f, 0.85f, 1.f) },
		{ TEXT("/Game/Ratucho/Assets/Ratazana/SM_CanhaoKetchup.SM_CanhaoKetchup"), TEXT("/Game/Ratucho/Assets/Ratazana/SM_Proj_Bola.SM_Proj_Bola"),
		  TEXT("/Game/Ratucho/UI/Textures/T_Icon_CanhaoKetchup.T_Icon_CanhaoKetchup"), TEXT("Canhão de Ketchup"),
		  FVector(-11.5f, 0.f, 9.f), FVector(17.6f, 0.f, 21.4f), 90.f, 1.6f, FLinearColor(0.3f, 0.6f, 1.f) },
		{ TEXT("/Game/Ratucho/Assets/Ratazana/SM_PistolaGosma.SM_PistolaGosma"), TEXT("/Game/Ratucho/Assets/Ratazana/SM_Proj_Gosma.SM_Proj_Gosma"),
		  TEXT("/Game/Ratucho/UI/Textures/T_Icon_PistolaGosma.T_Icon_PistolaGosma"), TEXT("Pistola de Gosma"),
		  FVector(8.1f, 0.f, 7.9f), FVector(-14.7f, 0.f, 18.6f), -90.f, 1.2f, FLinearColor(0.5f, 1.f, 0.15f) },
	};
	const int32 I = FMath::Clamp(static_cast<int32>(Type), 0, static_cast<int32>(UE_ARRAY_COUNT(Art)) - 1);
	return Art[I];
}
TArray<FRatBotProfile> RatuchoDefaults::MakeBotRoster()
{
	auto P = [](const TCHAR* Name, const TCHAR* Trait, float Aggr, float Cheese, float Opp, float Flank, float Caution, float Rand, float Aim, FLinearColor Color, ERatWeaponType W, ERatCharacterType Ch)
	{
		FRatBotProfile B;
		B.Name = Name; B.Trait = Trait; B.Aggression = Aggr; B.CheesePriority = Cheese; B.Opportunism = Opp;
		B.FlankBias = Flank; B.CautionHealth = Caution; B.Unpredictability = Rand; B.AimErrorDegrees = Aim;
		B.Color = Color; B.PreferredWeapon = W; B.Character = Ch;
		return B;
	};

	using W = ERatWeaponType;
	using C = ERatCharacterType;
	// Cores de pelo naturais de rato (caramelo, marrom, cinza, branco, preto) para leitura à distância.
	return {
		P(TEXT("Pipoca"),   TEXT("agressivo"),     0.95f, 0.35f, 0.3f, 0.1f, 0.10f, 0.10f, 3.0f, FLinearColor(0.7f, 0.5f, 0.28f), W::GooGun, C::Pip),
		P(TEXT("Queijudo"), TEXT("caçador de queijo"), 0.35f, 1.0f, 0.2f, 0.0f, 0.20f, 0.05f, 4.0f, FLinearColor(0.55f, 0.36f, 0.2f), W::Rifle, C::Vovo),
		P(TEXT("Fubá"),     TEXT("oportunista"),   0.6f, 0.55f, 1.0f, 0.2f, 0.25f, 0.10f, 3.5f, FLinearColor(0.85f, 0.7f, 0.45f), W::CheesePistol, C::Pip),
		P(TEXT("Bigode"),   TEXT("flanqueador"),   0.7f, 0.5f, 0.4f, 1.0f, 0.20f, 0.10f, 3.0f, FLinearColor(0.2f, 0.18f, 0.17f), W::KetchupCannon, C::Vovo),
		P(TEXT("Mel"),      TEXT("cautelosa"),     0.45f, 0.6f, 0.4f, 0.3f, 0.50f, 0.05f, 2.5f, FLinearColor(0.95f, 0.94f, 0.92f), W::Rifle, C::Neve),
		P(TEXT("Parafuso"), TEXT("imprevisível"),  0.6f, 0.6f, 0.3f, 0.5f, 0.20f, 0.60f, 5.0f, FLinearColor(0.45f, 0.45f, 0.48f), W::KetchupCannon, C::Pip),
		P(TEXT("Farofa"),   TEXT("equilibrado"),   0.55f, 0.55f, 0.5f, 0.3f, 0.30f, 0.15f, 3.5f, FLinearColor(0.75f, 0.6f, 0.5f), W::CheesePistol, C::Neve),
		P(TEXT("Tampinha"), TEXT("veloz"),         0.65f, 0.7f, 0.3f, 0.6f, 0.30f, 0.20f, 4.0f, FLinearColor(0.32f, 0.22f, 0.16f), W::GooGun, C::Pip),
	};
}

FLinearColor RatuchoDefaults::CharacterFurColor(ERatCharacterType Type)
{
	switch (Type)
	{
	case ERatCharacterType::Neve: return FLinearColor(0.86f, 0.68f, 0.52f);
	case ERatCharacterType::Vovo: return FLinearColor(0.5f, 0.5f, 0.52f);
	default:                      return FLinearColor(0.4f, 0.25f, 0.15f);
	}
}

FText RatuchoDefaults::CharacterDisplayName(ERatCharacterType Type)
{
	switch (Type)
	{
	case ERatCharacterType::Neve: return LOCTEXT("CharNeve", "Nina");
	case ERatCharacterType::Vovo: return LOCTEXT("CharVovo", "Juno");
	default:                      return LOCTEXT("CharPip", "Pedrinho");
	}
}

FText RatuchoDefaults::CharacterDescription(ERatCharacterType Type)
{
	switch (Type)
	{
	case ERatCharacterType::Neve: return LOCTEXT("CharNeveDesc", "Esperta, de laço rosa e rápida no gatilho.");
	case ERatCharacterType::Vovo: return LOCTEXT("CharVovoDesc", "Veterano da cozinha. Óculos de aviador e muita calma.");
	default:                      return LOCTEXT("CharPipDesc", "Jovem aventureiro de bandana vermelha, cheio de energia.");
	}
}

TArray<FLinearColor> RatuchoDefaults::MakePlayerColors()
{
	return {
		FLinearColor(0.45f, 0.3f, 0.2f),   // marrom (jogador 1)
		FLinearColor(0.6f, 0.6f, 0.62f),   // cinza claro
		FLinearColor(0.2f, 0.2f, 0.25f),   // grafite
		FLinearColor(0.8f, 0.55f, 0.35f),  // caramelo
	};
}

#undef LOCTEXT_NAMESPACE
