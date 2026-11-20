#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "RatuchoMenuGameMode.generated.h"

class SRatMainMenu;
class SWidget;

/** GameMode do mapa de menu (sem pawn; só UI). Mapeado pelo prefixo "L_MainMenu". */
UCLASS()
class RATUCHO_API ARatuchoMenuGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ARatuchoMenuGameMode();
};

/** Controller do menu principal: mostra a UI e executa as ações dos botões. */
UCLASS()
class RATUCHO_API ARatMenuPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	/** Hospeda uma partida (Listen Server) na Cozinha. */
	void StartMatch(int32 NumBots, int32 Weapon, int32 CharacterIndex = 0, int32 Head = -1, int32 Eyes = -1, int32 Neck = -1, int32 Top = -1, int32 Bottom = -1);

	/** Entra na partida de outro jogador na rede local. */
	void JoinMatch(const FString& Address, int32 Weapon, int32 CharacterIndex = 0, int32 Head = -1, int32 Eyes = -1, int32 Neck = -1, int32 Top = -1, int32 Bottom = -1);

	/** Alterna Baixo → Médio → Alto e aplica. Retorna o novo rótulo. */
	FText CycleGraphicsQuality();
	FText GetGraphicsQualityLabel() const;
	/** Tela cheia / janela. */
	void ToggleFullscreen();
	bool IsFullscreen() const;
	/** Endereço da última tentativa de entrar na partida de um amigo (para avisar se falhou). */
	static FString LastJoinAddress;

	void QuitGame();

	/** Estúdios 3D do menu: 0 e 1 = ratos de enfeite do início, 2 = rato escolhido na seleção. */
	class ARatMenuStage* GetStage(int32 Index) const { return Stages.IsValidIndex(Index) ? Stages[Index].Get() : nullptr; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	TSharedPtr<SRatMainMenu> Menu;
	TSharedPtr<SWidget> Container;
	UPROPERTY(Transient) TArray<TObjectPtr<class ARatMenuStage>> Stages;
};
