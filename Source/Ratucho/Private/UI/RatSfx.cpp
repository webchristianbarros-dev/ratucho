#include "UI/RatSfx.h"

#include "AudioDevice.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/StrongObjectPtr.h"
#include "Sound/SoundWaveProcedural.h"

namespace
{
	constexpr int32 SampleRate = 22050;

	struct FTone
	{
		float StartHz;
		float EndHz;
		float Duration;
		float Volume;
		float Noise; // 0..1 mistura de ruído (impactos)
	};

	FTone GetTone(ERatSfx Cue)
	{
		switch (Cue)
		{
		case ERatSfx::FireSlingshot: return { 420.f, 160.f, 0.12f, 0.45f, 0.25f };
		case ERatSfx::FireCaps:      return { 900.f, 600.f, 0.05f, 0.30f, 0.35f };
		case ERatSfx::HitWorld:      return { 260.f, 120.f, 0.06f, 0.30f, 0.7f };
		case ERatSfx::HitRat:        return { 520.f, 300.f, 0.08f, 0.45f, 0.4f };
		case ERatSfx::HitConfirm:    return { 1400.f, 1400.f, 0.05f, 0.35f, 0.f };
		case ERatSfx::KillConfirm:   return { 700.f, 1400.f, 0.22f, 0.45f, 0.f };
		case ERatSfx::Death:         return { 500.f, 90.f, 0.45f, 0.5f, 0.15f };
		case ERatSfx::CheeseMine:    return { 600.f, 1200.f, 0.25f, 0.5f, 0.f };
		case ERatSfx::CheeseOther:   return { 500.f, 350.f, 0.2f, 0.4f, 0.f };
		case ERatSfx::Respawn:       return { 300.f, 900.f, 0.3f, 0.35f, 0.f };
		case ERatSfx::Countdown:     return { 880.f, 880.f, 0.12f, 0.4f, 0.f };
		case ERatSfx::RoundStart:    return { 660.f, 1320.f, 0.35f, 0.5f, 0.f };
		case ERatSfx::RoundEnd:      return { 1000.f, 250.f, 0.8f, 0.5f, 0.f };
		case ERatSfx::UiClick:       return { 1200.f, 900.f, 0.04f, 0.25f, 0.f };
		case ERatSfx::VehicleEnter:  return { 280.f, 640.f, 0.16f, 0.4f, 0.f };   // "boing"
		case ERatSfx::ConfettiPop:   return { 1800.f, 700.f, 0.07f, 0.3f, 0.5f };
		default:                     return { 440.f, 440.f, 0.1f, 0.3f, 0.f };
		}
	}

	float Square(float Ph) { return FMath::Sin(Ph) > 0.f ? 1.f : -1.f; }

	/** Sons mais ricos (vozes do gato, motor, fanfarra): amostras em [-1, 1] e volume. */
	bool Synth(ERatSfx Cue, TArray<float>& Out, float& Volume)
	{
		FRandomStream Rng(static_cast<int32>(Cue) * 7919 + 13);
		auto Make = [&Out](float Dur) { Out.SetNumZeroed(FMath::Max(1, FMath::RoundToInt(Dur * SampleRate))); return Out.Num(); };
		switch (Cue)
		{
		case ERatSfx::CatMeow:
		{
			// "miau": sobe e desce, com vibrato e harmônicos que abrem (m-i-a-u)
			const int32 N = Make(0.62f); float Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				const float F0 = (A < 0.35f ? FMath::Lerp(480.f, 860.f, A / 0.35f) : FMath::Lerp(860.f, 420.f, (A - 0.35f) / 0.65f)) * (1.f + 0.025f * FMath::Sin(A * 2.f * PI * 4.f));
				Ph += 2.f * PI * F0 / SampleRate;
				const float Open = FMath::Sin(FMath::Clamp(A * 1.3f, 0.f, 1.f) * PI);   // boca abre e fecha
				const float S = FMath::Sin(Ph) + (0.25f + 0.5f * Open) * FMath::Sin(2.f * Ph) + 0.35f * Open * FMath::Sin(3.f * Ph) + 0.12f * FMath::Sin(4.f * Ph);
				const float Env = FMath::Min(1.f, A / 0.06f) * FMath::Min(1.f, (1.f - A) / 0.25f);
				Out[i] = 0.45f * S * Env;
			}
			Volume = 0.55f; return true;
		}
		case ERatSfx::CatHiss:
		{
			// chiado: ruído agudo (diferença entre amostras = passa-alta)
			const int32 N = Make(0.7f); float Prev = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				const float Nz = Rng.FRandRange(-1.f, 1.f);
				const float Hp = Nz - Prev; Prev = Nz;
				const float Env = FMath::Min(1.f, A / 0.05f) * FMath::Square(1.f - A);
				Out[i] = 0.55f * Hp * Env;
			}
			Volume = 0.5f; return true;
		}
		case ERatSfx::CatGrowl:
		{
			// rosnado do bote: grave serrilhado + ronco
			const int32 N = Make(0.45f); float Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				const float F = FMath::Lerp(95.f, 140.f, A) * (1.f + 0.1f * FMath::Sin(A * 2.f * PI * 22.f));
				Ph += 2.f * PI * F / SampleRate;
				const float Saw = 2.f * (Ph / (2.f * PI) - FMath::FloorToFloat(Ph / (2.f * PI) + 0.5f));
				const float Env = FMath::Min(1.f, A / 0.08f) * (1.f - A * 0.6f);
				Out[i] = (0.55f * Saw + 0.25f * Rng.FRandRange(-1.f, 1.f)) * Env;
			}
			Volume = 0.6f; return true;
		}
		case ERatSfx::VehicleEngine:
		{
			// "putt": estalo grave do motorzinho (tocado em sequência, a altura sobe com a velocidade)
			const int32 N = Make(0.11f); float Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				Ph += 2.f * PI * FMath::Lerp(120.f, 70.f, A) / SampleRate;
				Out[i] = (0.6f * Square(Ph) + 0.3f * Rng.FRandRange(-1.f, 1.f)) * FMath::Square(1.f - A);
			}
			Volume = 0.22f; return true;
		}
		case ERatSfx::VehicleCrash:
		{
			// batida: baque grave + chapa de lata
			const int32 N = Make(0.4f); float Ph = 0.f, Ph2 = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				Ph += 2.f * PI * FMath::Lerp(110.f, 45.f, A) / SampleRate;
				Ph2 += 2.f * PI * 1270.f / SampleRate;
				Out[i] = (0.6f * FMath::Sin(Ph) * FMath::Exp(-A * 6.f) + 0.35f * Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-A * 10.f)
					+ 0.2f * FMath::Sin(Ph2) * FMath::Sin(Ph2 * 1.41f) * FMath::Exp(-A * 4.f));
			}
			Volume = 0.6f; return true;
		}
		case ERatSfx::VehicleSkid:
		{
			// derrapagem: chiado de pneu (tom agudo oscilando + ruído)
			const int32 N = Make(0.28f); float Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				Ph += 2.f * PI * (1500.f + 180.f * FMath::Sin(A * 2.f * PI * 9.f)) / SampleRate;
				const float Env = FMath::Min(1.f, A / 0.08f) * FMath::Min(1.f, (1.f - A) / 0.2f);
				Out[i] = (0.35f * FMath::Sin(Ph) + 0.25f * Rng.FRandRange(-1.f, 1.f)) * Env;
			}
			Volume = 0.25f; return true;
		}
		case ERatSfx::Fanfare:
		{
			// fanfarra: dó-mi-sol-dó e o acorde final
			static const float Notes[] = { 523.25f, 659.25f, 783.99f, 1046.5f };
			const float NoteLen = 0.13f, Hold = 0.7f;
			const int32 N = Make(NoteLen * 4 + Hold); float Ph[4] = { 0.f, 0.f, 0.f, 0.f };
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				const int32 Note = FMath::Min(3, static_cast<int32>(T / NoteLen));
				float S = 0.f;
				if (T < NoteLen * 4)
				{
					Ph[0] += 2.f * PI * Notes[Note] / SampleRate;
					const float L = FMath::Fmod(T, NoteLen) / NoteLen;
					S = (0.5f * Square(Ph[0]) + 0.5f * FMath::Sin(Ph[0])) * FMath::Min(1.f, L / 0.1f) * (1.f - 0.3f * L);
				}
				else
				{
					const float A = (T - NoteLen * 4) / Hold;
					for (int32 k = 0; k < 3; ++k)
					{
						Ph[k + 1] += 2.f * PI * Notes[k + 1] * (1.f + 0.004f * FMath::Sin(T * 30.f)) / SampleRate;
						S += 0.33f * (0.4f * Square(Ph[k + 1]) + 0.6f * FMath::Sin(Ph[k + 1]));
					}
					S *= FMath::Square(1.f - A);
				}
				Out[i] = 0.7f * S;
			}
			Volume = 0.5f; return true;
		}
		case ERatSfx::FirePistol:
		{
			// "pew!" de desenho: estalo + tom que despenca, com um eco curtinho
			const int32 N = Make(0.26f); float Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				const float A = static_cast<float>(i) / N;
				Ph += 2.f * PI * FMath::Lerp(1900.f, 380.f, FMath::Min(1.f, T / 0.13f)) / SampleRate;
				const float Body = (0.6f * FMath::Sin(Ph) + 0.4f * Square(Ph)) * FMath::Exp(-T * 18.f);
				const float Click = Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-T * 160.f);
				Out[i] = 0.8f * Body + 0.7f * Click;
				if (i >= SampleRate * 0.07f) { Out[i] += 0.3f * Out[i - static_cast<int32>(SampleRate * 0.07f)]; }
				Out[i] *= FMath::Min(1.f, (1.f - A) / 0.15f);
			}
			Volume = 0.75f; return true;
		}
		case ERatSfx::FireRifle:
		{
			// estalo seco + baque grave + eco na cozinha
			const int32 N = Make(0.7f); float Ph = 0.f; float Lp = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				Ph += 2.f * PI * FMath::Lerp(150.f, 55.f, FMath::Min(1.f, T / 0.25f)) / SampleRate;
				const float Nz = Rng.FRandRange(-1.f, 1.f);
				Lp += (Nz - Lp) * 0.35f;                                  // ruído mais encorpado
				float S = 1.2f * Nz * FMath::Exp(-T * 90.f) + 0.9f * Lp * FMath::Exp(-T * 22.f) + 0.8f * FMath::Sin(Ph) * FMath::Exp(-T * 9.f);
				const int32 E1 = static_cast<int32>(SampleRate * 0.11f), E2 = static_cast<int32>(SampleRate * 0.23f);
				if (i >= E1) { S += 0.32f * Out[i - E1]; }
				if (i >= E2) { S += 0.18f * Out[i - E2]; }
				Out[i] = FMath::Clamp(S, -1.4f, 1.4f) * 0.75f;
			}
			Volume = 0.95f; return true;
		}
		case ERatSfx::FireKetchup:
		{
			// "blop-tum": bolha que sobe + baque do canhão + respingo
			const int32 N = Make(0.45f); float Ph = 0.f, Ph2 = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				Ph += 2.f * PI * (FMath::Lerp(160.f, 520.f, FMath::Min(1.f, T / 0.09f)) * (1.f + 0.15f * FMath::Sin(T * 2.f * PI * 38.f))) / SampleRate;
				Ph2 += 2.f * PI * FMath::Lerp(90.f, 40.f, FMath::Min(1.f, T / 0.3f)) / SampleRate;
				const float Blop = FMath::Sin(Ph) * FMath::Exp(-T * 20.f);
				const float Thump = FMath::Sin(Ph2) * FMath::Exp(-T * 8.f);
				const float Splat = Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-FMath::Abs(T - 0.05f) * 40.f) * 0.5f;
				Out[i] = 0.7f * Blop + 0.9f * Thump + Splat;
			}
			Volume = 0.8f; return true;
		}
		case ERatSfx::FireGoo:
		{
			// "splurt": ruído molhado que oscila (bolhas) e sobe
			const int32 N = Make(0.2f); float Ph = 0.f, Lp = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				const float A = static_cast<float>(i) / N;
				Ph += 2.f * PI * FMath::Lerp(260.f, 720.f, A) / SampleRate;
				const float Nz = Rng.FRandRange(-1.f, 1.f);
				Lp += (Nz - Lp) * (0.15f + 0.35f * (0.5f + 0.5f * FMath::Sin(T * 2.f * PI * 55.f)));
				Out[i] = (0.55f * FMath::Sin(Ph + 3.f * Lp) + 0.8f * Lp) * FMath::Min(1.f, A / 0.05f) * FMath::Square(1.f - A);
			}
			Volume = 0.7f; return true;
		}
		case ERatSfx::Death:
		{
			// morte de desenho animado, bem doida: "iiih!" -> apito descendo com tremedeira -> "boooing" -> "pop!"
			const float D1 = 0.22f, D2 = 0.55f, D3 = 0.42f, D4 = 0.12f;
			const int32 N = Make(D1 + D2 + D3 + D4); float Ph = 0.f, Ph2 = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				float S = 0.f;
				if (T < D1)
				{
					const float A = T / D1;   // guincho que sobe (o rato leva o susto)
					Ph += 2.f * PI * FMath::Lerp(900.f, 2300.f, A * A) * (1.f + 0.06f * FMath::Sin(T * 2.f * PI * 28.f)) / SampleRate;
					S = (0.6f * FMath::Sin(Ph) + 0.25f * FMath::Sin(2.f * Ph)) * FMath::Min(1.f, A / 0.1f);
				}
				else if (T < D1 + D2)
				{
					const float A = (T - D1) / D2;   // apito de êmbolo despencando, tremendo
					Ph += 2.f * PI * FMath::Lerp(2000.f, 260.f, A) * (1.f + 0.09f * FMath::Sin(A * 2.f * PI * 11.f)) / SampleRate;
					S = 0.62f * FMath::Sin(Ph) * (1.f - 0.3f * A);
				}
				else if (T < D1 + D2 + D3)
				{
					const float A = (T - D1 - D2) / D3;   // mola: "boooing" com a altura balançando
					Ph2 += 2.f * PI * (110.f * (1.f + 0.45f * FMath::Sin(A * 2.f * PI * 9.f) * (1.f - A))) / SampleRate;
					S = (0.55f * FMath::Sin(Ph2) + 0.35f * Square(Ph2) * 0.5f) * FMath::Exp(-A * 2.5f);
				}
				else
				{
					const float A = (T - D1 - D2 - D3) / D4;   // "pop" com brilho
					Ph += 2.f * PI * 2600.f / SampleRate;
					S = (0.7f * Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-A * 18.f) + 0.35f * FMath::Sin(Ph) * FMath::Exp(-A * 6.f));
				}
				Out[i] = S;
			}
			Volume = 0.7f; return true;
		}
		case ERatSfx::Reload:
		case ERatSfx::ReloadDone:
		case ERatSfx::DryFire:
		{
			// cliques metálicos: cada "clique" = estalo de ruído + ressonância curta de lata
			struct FClick { float At, Hz, Gain; };
			static const FClick Out1[] = { { 0.00f, 2400.f, 0.9f }, { 0.16f, 1700.f, 0.7f }, { 0.20f, 900.f, 0.5f } };   // solta o pente
			static const FClick Out2[] = { { 0.00f, 1500.f, 0.8f }, { 0.09f, 2600.f, 1.0f } };                         // trava e engatilha
			static const FClick Out3[] = { { 0.00f, 3200.f, 0.6f } };                                                 // gatilho no vazio
			const FClick* Cl = Cue == ERatSfx::Reload ? Out1 : (Cue == ERatSfx::ReloadDone ? Out2 : Out3);
			const int32 NC = Cue == ERatSfx::Reload ? 3 : (Cue == ERatSfx::ReloadDone ? 2 : 1);
			const int32 N = Make(Cue == ERatSfx::DryFire ? 0.07f : 0.32f);
			for (int32 c = 0; c < NC; ++c)
			{
				const int32 S0 = static_cast<int32>(Cl[c].At * SampleRate);
				float Ph = 0.f;
				for (int32 i = S0; i < N; ++i)
				{
					const float T = static_cast<float>(i - S0) / SampleRate;
					Ph += 2.f * PI * Cl[c].Hz / SampleRate;
					Out[i] += Cl[c].Gain * (0.8f * Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-T * 300.f) + 0.45f * FMath::Sin(Ph) * FMath::Sin(Ph * 1.47f) * FMath::Exp(-T * 45.f));
				}
			}
			if (Cue == ERatSfx::Reload)
			{
				// deslizar do pente (ruído filtrado subindo)
				float Lp = 0.f;
				const int32 A0 = static_cast<int32>(0.03f * SampleRate), A1 = static_cast<int32>(0.15f * SampleRate);
				for (int32 i = A0; i < A1 && i < N; ++i)
				{
					Lp += (Rng.FRandRange(-1.f, 1.f) - Lp) * 0.25f;
					Out[i] += 0.35f * Lp * FMath::Sin(PI * (i - A0) / static_cast<float>(A1 - A0));
				}
			}
			Volume = Cue == ERatSfx::DryFire ? 0.45f : 0.55f; return true;
		}
		case ERatSfx::WeaponSwitch:
		{
			// "fwip-clic": sopro rápido + clique
			const int32 N = Make(0.2f); float Lp = 0.f, Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float T = static_cast<float>(i) / SampleRate;
				Lp += (Rng.FRandRange(-1.f, 1.f) - Lp) * FMath::Lerp(0.05f, 0.5f, FMath::Min(1.f, T / 0.1f));
				float S = 0.6f * Lp * FMath::Sin(PI * FMath::Min(1.f, T / 0.12f));
				if (T > 0.12f)
				{
					const float U = T - 0.12f;
					Ph += 2.f * PI * 2100.f / SampleRate;
					S += 0.7f * Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-U * 280.f) + 0.35f * FMath::Sin(Ph) * FMath::Exp(-U * 50.f);
				}
				Out[i] = S;
			}
			Volume = 0.45f; return true;
		}
		case ERatSfx::Hurt:
		{
			// guincho de rato: chirp agudo que sobe e cai, com tremido
			const int32 N = Make(0.16f); float Ph = 0.f;
			for (int32 i = 0; i < N; ++i)
			{
				const float A = static_cast<float>(i) / N;
				const float F = (A < 0.3f ? FMath::Lerp(2200.f, 3400.f, A / 0.3f) : FMath::Lerp(3400.f, 1900.f, (A - 0.3f) / 0.7f)) * (1.f + 0.05f * FMath::Sin(A * 2.f * PI * 9.f));
				Ph += 2.f * PI * F / SampleRate;
				const float Env = FMath::Min(1.f, A / 0.08f) * FMath::Square(1.f - A);
				Out[i] = (0.7f * FMath::Sin(Ph) + 0.2f * FMath::Sin(2.f * Ph)) * Env;
			}
			Volume = 0.42f; return true;
		}
		case ERatSfx::Medal:
		{
			// recompensa: arpejo brilhante (sol-dó-mi-sol) com sininho por cima
			static const float Notes[] = { 783.99f, 1046.5f, 1318.5f, 1568.f };
			const float Step = 0.075f;
			const int32 N = Make(Step * 4 + 0.45f);
			for (int32 k = 0; k < 4; ++k)
			{
				const int32 S0 = static_cast<int32>(k * Step * SampleRate);
				float Ph = 0.f, Ph2 = 0.f;
				for (int32 i = S0; i < N; ++i)
				{
					const float T = static_cast<float>(i - S0) / SampleRate;
					Ph += 2.f * PI * Notes[k] / SampleRate;
					Ph2 += 2.f * PI * Notes[k] * 2.76f / SampleRate;   // parcial de sino
					const float Env = FMath::Min(1.f, T / 0.004f) * FMath::Exp(-T * (k == 3 ? 4.f : 9.f));
					Out[i] += 0.28f * (0.6f * FMath::Sin(Ph) + 0.25f * Square(Ph) + 0.3f * FMath::Sin(Ph2) * FMath::Exp(-T * 14.f)) * Env;
				}
			}
			Volume = 0.6f; return true;
		}
		default:
			return false;
		}
	}
}

namespace
{
	const TCHAR* AssetName(ERatSfx Cue)
	{
		switch (Cue)
		{
		case ERatSfx::FirePistol:  return TEXT("SW_Fire_Pistol");
		case ERatSfx::FireRifle:   return TEXT("SW_Fire_Rifle");
		case ERatSfx::FireKetchup: return TEXT("SW_Fire_Ketchup");
		case ERatSfx::FireGoo:     return TEXT("SW_Fire_Goo");
		case ERatSfx::HitConfirm:  return TEXT("SW_HitMarker");
		case ERatSfx::Headshot:    return TEXT("SW_Headshot");
		case ERatSfx::KillConfirm: return TEXT("SW_Kill");
		case ERatSfx::HitRat:      return TEXT("SW_HitRat");
		case ERatSfx::HitWorld:    return TEXT("SW_HitWorld");
		case ERatSfx::Death:       return TEXT("SW_Death");
		case ERatSfx::Explosion:   return TEXT("SW_Explosion");
		default:                   return nullptr;
		}
	}

	float AssetVolume(ERatSfx Cue)
	{
		switch (Cue)
		{
		case ERatSfx::FireGoo:    return 0.55f;   // ~12 tiros/s
		case ERatSfx::HitWorld:   return 0.45f;
		case ERatSfx::HitConfirm: return 0.7f;
		default:                  return 0.9f;
		}
	}

	USoundBase* AssetFor(ERatSfx Cue)
	{
		static TMap<uint8, TStrongObjectPtr<USoundBase>> Cache;
		static TSet<uint8> Missing;
		const uint8 K = static_cast<uint8>(Cue);
		if (const TStrongObjectPtr<USoundBase>* Found = Cache.Find(K))
		{
			return Found->Get();
		}
		const TCHAR* Name = AssetName(Cue);
		if (!Name || Missing.Contains(K))
		{
			return nullptr;
		}
		USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Ratucho/Audio/%s.%s"), Name, Name));
		if (!S)
		{
			Missing.Add(K);
			return nullptr;
		}
		Cache.Add(K, TStrongObjectPtr<USoundBase>(S));
		return S;
	}

	USoundAttenuation* RatAttenuation()
	{
		// tiros de longe ainda se ouvem (a cozinha é grande para um rato)
		static TStrongObjectPtr<USoundAttenuation> A;
		if (!A.IsValid())
		{
			A.Reset(NewObject<USoundAttenuation>(GetTransientPackage()));
			A->Attenuation.bAttenuate = true;
			A->Attenuation.bSpatialize = true;
			A->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
			A->Attenuation.AttenuationShapeExtents = FVector(400.f, 0.f, 0.f);
			A->Attenuation.FalloffDistance = 4500.f;
		}
		return A.Get();
	}
}

void RatSfx::Preload()
{
	// carrega agora (na entrada da partida) os sons gravados; senão o 1º tiro/explosão trava lendo o arquivo
	for (uint8 c = 0; c < static_cast<uint8>(ERatSfx::Count); ++c)
	{
		AssetFor(static_cast<ERatSfx>(c));
	}
	MatchMusic();
}

USoundBase* RatSfx::MatchMusic()
{
	static TStrongObjectPtr<USoundBase> M;
	if (!M.IsValid())
	{
		M.Reset(LoadObject<USoundBase>(nullptr, TEXT("/Game/Ratucho/Audio/SW_Music_Match.SW_Music_Match")));
	}
	return M.Get();
}

void RatSfx::PlayCue(const UObject* WorldContext, ERatSfx Cue, const FVector* Location, float Pitch, float VolumeScale)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World && GEngine && GEngine->GameViewport)
	{
		World = GEngine->GameViewport->GetWorld(); // cliques de UI sem contexto
	}
	if (!World || World->GetNetMode() == NM_DedicatedServer || !GEngine || !GEngine->UseSound())
	{
		return;
	}

	// som gravado (SourceArt/Audio -> /Game/Ratucho/Audio): bem mais encorpado que o sintetizado
	if (USoundBase* Asset = AssetFor(Cue))
	{
		const float V = AssetVolume(Cue) * VolumeScale;
		if (Location)
		{
			UGameplayStatics::PlaySoundAtLocation(World, Asset, *Location, V, Pitch, 0.f, RatAttenuation());
		}
		else
		{
			UGameplayStatics::PlaySound2D(World, Asset, V, Pitch);
		}
		return;
	}

	// a síntese é determinística (semente fixa por cue): calcula uma vez e reaproveita o PCM
	struct FCachedPcm { TArray<uint8> Bytes; float Volume = 0.3f; float Duration = 0.f; };
	static TMap<uint8, FCachedPcm> PcmCache;
	if (const FCachedPcm* C = PcmCache.Find(static_cast<uint8>(Cue)))
	{
		USoundWaveProcedural* W = NewObject<USoundWaveProcedural>(GetTransientPackage());
		W->SetSampleRate(SampleRate);
		W->NumChannels = 1;
		W->Duration = C->Duration;
		W->SoundGroup = SOUNDGROUP_Default;
		W->bLooping = false;
		W->QueueAudio(C->Bytes.GetData(), C->Bytes.Num());
		if (Location) { UGameplayStatics::PlaySoundAtLocation(World, W, *Location, C->Volume * VolumeScale, Pitch); }
		else { UGameplayStatics::PlaySound2D(World, W, C->Volume * VolumeScale, Pitch); }
		return;
	}

	TArray<float> Out;
	float Volume = 0.3f;
	if (!Synth(Cue, Out, Volume))
	{
		const FTone T = GetTone(Cue);
		Volume = T.Volume;
		const int32 NumSamples = FMath::Max(1, FMath::RoundToInt(T.Duration * SampleRate));
		Out.SetNumZeroed(NumSamples);
		float Phase = 0.f;
		FRandomStream Rng(static_cast<int32>(Cue) * 7919 + 13);
		for (int32 i = 0; i < NumSamples; ++i)
		{
			const float A = static_cast<float>(i) / NumSamples;
			const float Hz = FMath::Lerp(T.StartHz, T.EndHz, A);
			Phase += 2.f * PI * Hz / SampleRate;
			const float Env = FMath::Min(1.f, i / 60.f) * FMath::Square(1.f - A);
			const float Tone = FMath::Sin(Phase) > 0.f ? 0.6f : -0.6f; // onda quadrada suave (estilo "cartoon")
			const float Sine = FMath::Sin(Phase);
			const float Noise = Rng.FRandRange(-1.f, 1.f);
			Out[i] = FMath::Lerp(0.5f * Tone + 0.5f * Sine, Noise, T.Noise) * Env;
		}
	}

	USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(GetTransientPackage());
	Wave->SetSampleRate(SampleRate);
	Wave->NumChannels = 1;
	Wave->Duration = static_cast<float>(Out.Num()) / SampleRate;
	Wave->SoundGroup = SOUNDGROUP_Default;
	Wave->bLooping = false;
	TArray<uint8> Bytes;
	Bytes.SetNumZeroed(Out.Num() * sizeof(int16));
	int16* Samples = reinterpret_cast<int16*>(Bytes.GetData());
	for (int32 i = 0; i < Out.Num(); ++i)
	{
		Samples[i] = static_cast<int16>(FMath::Clamp(Out[i], -1.f, 1.f) * 14000.f);
	}
	Wave->QueueAudio(Bytes.GetData(), Bytes.Num());
	{
		FCachedPcm& C = PcmCache.Add(static_cast<uint8>(Cue));
		C.Bytes = Bytes; C.Volume = Volume; C.Duration = Wave->Duration;
	}

	if (Location)
	{
		UGameplayStatics::PlaySoundAtLocation(World, Wave, *Location, Volume * VolumeScale, Pitch);
	}
	else
	{
		UGameplayStatics::PlaySound2D(World, Wave, Volume * VolumeScale, Pitch);
	}
	// diagnóstico (-RatSfxLog): o som entrou mesmo no mixer?
	static const bool bLog = FParse::Param(FCommandLine::Get(), TEXT("RatSfxLog"));
	if (bLog)
	{
		FAudioDeviceHandle Dev = World->GetAudioDevice();
		UE_LOG(LogTemp, Display, TEXT("[Sfx] cue=%d vol=%.2f device=%d useSound=%d"), static_cast<int32>(Cue), Volume * VolumeScale,
			Dev.IsValid() ? 1 : 0, GEngine->UseSound() ? 1 : 0);
	}
}
