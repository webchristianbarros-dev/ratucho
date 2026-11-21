#pragma once

#include "CoreMinimal.h"
#include "Game/RatuchoTypes.h"
#include "GameFramework/PlayerState.h"
#include "RatPlayerState.generated.h"

/** Identidade e estatísticas públicas de um participante (jogador ou bot). Replicado a todos. */
UCLASS()
class RATUCHO_API ARatPlayerState : public APlayerState
{
	GENERATED_BODY()

public:
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho")
	int32 Kills = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho")
	int32 Deaths = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho")
	FLinearColor RatColor = FLinearColor::Gray;

	/** Arma escolhida; mantida entre respawns. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho")
	ERatWeaponType Weapon = ERatWeaponType::CheesePistol;

	/** Personagem escolhido (Pip, Neve, Vovô). */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho")
	ERatCharacterType Character = ERatCharacterType::Pip;

	/** Acessórios (índice no catálogo do slot; -1 = nenhum): chapéu, óculos, pescoço. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho") int32 AccHead = -1;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho") int32 AccEyes = -1;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho") int32 AccNeck = -1;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho") int32 AccTop = -1;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho") int32 AccBottom = -1;

	/** Traço de personalidade (bots) — só informativo. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Ratucho")
	FString Trait;

	void ResetRoundStats()
	{
		Kills = 0;
		Deaths = 0;
		Streak = 0;
		Multi = 0;
		LastKillTime = -100.0;
		Nemesis.Reset();
	}

	// --- Só no servidor: sequência de eliminações (medalhas) ---
	int32 Streak = 0;          // eliminações seguidas sem morrer
	int32 Multi = 0;           // eliminações em sequência rápida (<= 4 s entre elas)
	double LastKillTime = -100.0;
	TWeakObjectPtr<APlayerState> Nemesis;   // quem te eliminou por último (vingança)

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
};
