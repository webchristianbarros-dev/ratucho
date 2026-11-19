#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RatTunnel.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class UArrowComponent;

/**
 * Buraco de rato dentro/atrás de um móvel. Os buracos da mesma rede (Network) se conectam por
 * dentro dos móveis: com o rato dentro do gatilho, E leva até o PRÓXIMO buraco da rede.
 * A viagem é decidida no servidor (validação de posição e recarga por rato).
 */
UCLASS()
class RATUCHO_API ARatTunnel : public AActor
{
	GENERATED_BODY()

public:
	ARatTunnel();

	/** Nome mostrado no HUD ("Armário da pia", "Estante"...). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Tunnel")
	FText DisplayName;

	/** Buracos com a mesma rede se conectam. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Tunnel")
	FName Network = TEXT("Moveis");

	/** Ordem na rede (a viagem vai para o próximo índice). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ratucho|Tunnel")
	int32 Order = 0;

	/** Próximo buraco da rede (para onde E leva). */
	ARatTunnel* GetDestination() const;

	/** Servidor: leva o rato até o destino. Retorna true se viajou. */
	bool TravelServer(APawn* Rat);

	/** Ponto de saída (na frente do buraco, no chão). */
	FTransform GetExitTransform() const;

	UPROPERTY(VisibleAnywhere, Category = "Ratucho|Tunnel") TObjectPtr<UBoxComponent> Trigger;
	UPROPERTY(VisibleAnywhere, Category = "Ratucho|Tunnel") TObjectPtr<UStaticMeshComponent> Hole;
	UPROPERTY(VisibleAnywhere, Category = "Ratucho|Tunnel") TObjectPtr<UArrowComponent> ExitArrow;

private:
	/** Recarga por rato (evita ir e voltar no mesmo instante). */
	TMap<TWeakObjectPtr<APawn>, double> LastUse;
};
