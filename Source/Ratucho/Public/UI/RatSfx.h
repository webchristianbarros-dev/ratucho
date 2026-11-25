#pragma once

#include "CoreMinimal.h"

/** Sons sintetizados em código (estilo desenho animado). */
enum class ERatSfx : uint8
{
	FireSlingshot,
	FireCaps,
	HitWorld,
	HitRat,
	HitConfirm,
	KillConfirm,
	Death,
	CheeseMine,
	CheeseOther,
	Respawn,
	Countdown,
	RoundStart,
	RoundEnd,
	UiClick,
	// gato
	CatMeow,
	CatHiss,
	CatGrowl,
	// veículos
	VehicleEnter,
	VehicleEngine,
	VehicleCrash,
	VehicleSkid,
	// comemoração
	Fanfare,
	ConfettiPop,

	// tiros, um por arma
	FirePistol,
	FireRifle,
	FireKetchup,
	FireGoo,
	// acerto na cabeça e explosão (ketchup)
	Headshot,
	Explosion,
	// armas e combate
	Reload,
	ReloadDone,
	DryFire,
	WeaponSwitch,
	Hurt,
	Medal,
	Count
};

namespace RatSfx
{
	/** Toca um efeito. Se Location for informado, é 3D; senão 2D. Pitch muda a altura (ex.: motor pela velocidade).
	 *  Usa o som gravado em /Game/Ratucho/Audio quando existe (tiros, acertos, impactos); senão sintetiza. */
	RATUCHO_API void PlayCue(const UObject* WorldContext, ERatSfx Cue, const FVector* Location = nullptr, float Pitch = 1.f, float VolumeScale = 1.f);

	/** Carrega os sons gravados e a música de uma vez (entrada da partida), para não travar no primeiro uso. */
	RATUCHO_API void Preload();

	/** Música da partida (loop), ou nulo se não existir. */
	RATUCHO_API class USoundBase* MatchMusic();
}
