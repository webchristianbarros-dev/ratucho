#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"

class UWorld;

/** Ações que o jogador pode trocar de tecla no menu de configurações. */
enum class ERatBind : uint8
{
	Forward, Back, Left, Right, Jump, Sprint, Fire, Aim, Interact, ThrowCheese, Reload, Scoreboard,
	Count
};

/**
 * Configurações do jogador (salvas no GameUserSettings.ini, seção [Ratazana.Settings]):
 * volume geral, sensibilidade do mouse, inverter o mouse e as teclas. Valem no menu e na partida.
 */
namespace RatSettings
{
	struct FData
	{
		float MasterVolume = 0.8f;   // 0..1
		float MouseSensitivity = 1.f; // multiplica a sensibilidade base (0.2..2.5)
		bool bInvertY = false;
		FKey Keys[static_cast<int32>(ERatBind::Count)];
	};

	RATUCHO_API FData& Get();
	RATUCHO_API void Load();
	RATUCHO_API void Save();
	RATUCHO_API FKey DefaultKey(ERatBind Bind);
	RATUCHO_API FText BindName(ERatBind Bind);
	/** Nome da tecla em português (Espaço, Botão esquerdo do mouse...). */
	RATUCHO_API FText KeyLabel(const FKey& Key);
	/** Aplica o volume no dispositivo de áudio do mundo. */
	RATUCHO_API void ApplyAudio(UWorld* World);
}
