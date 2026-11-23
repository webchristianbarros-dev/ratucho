#include "Game/RatSettings.h"

#include "AudioDevice.h"
#include "Engine/World.h"
#include "Misc/ConfigCacheIni.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <mmdeviceapi.h>
#include <audiopolicy.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif

#define LOCTEXT_NAMESPACE "RatSettings"

namespace
{
	const TCHAR* Section = TEXT("Ratazana.Settings");
	const TCHAR* BindKeys[] = { TEXT("Forward"), TEXT("Back"), TEXT("Left"), TEXT("Right"), TEXT("Jump"), TEXT("Sprint"), TEXT("Fire"),
		TEXT("Aim"), TEXT("Interact"), TEXT("ThrowCheese"), TEXT("Reload"), TEXT("Scoreboard") };
	bool bLoaded = false;
}

FKey RatSettings::DefaultKey(ERatBind Bind)
{
	switch (Bind)
	{
	case ERatBind::Forward:     return EKeys::W;
	case ERatBind::Back:        return EKeys::S;
	case ERatBind::Left:        return EKeys::A;
	case ERatBind::Right:       return EKeys::D;
	case ERatBind::Jump:        return EKeys::SpaceBar;
	case ERatBind::Sprint:      return EKeys::LeftShift;
	case ERatBind::Fire:        return EKeys::LeftMouseButton;
	case ERatBind::Aim:         return EKeys::RightMouseButton;
	case ERatBind::Interact:    return EKeys::E;
	case ERatBind::ThrowCheese: return EKeys::G;
	case ERatBind::Reload:      return EKeys::R;
	case ERatBind::Scoreboard:  return EKeys::Tab;
	default:                    return EKeys::Invalid;
	}
}

FText RatSettings::BindName(ERatBind Bind)
{
	switch (Bind)
	{
	case ERatBind::Forward:     return LOCTEXT("Fwd", "Andar para frente");
	case ERatBind::Back:        return LOCTEXT("Back", "Andar para trás / frear");
	case ERatBind::Left:        return LOCTEXT("Left", "Esquerda");
	case ERatBind::Right:       return LOCTEXT("Right", "Direita");
	case ERatBind::Jump:        return LOCTEXT("Jump", "Pular / derrapar");
	case ERatBind::Sprint:      return LOCTEXT("Sprint", "Correr / turbo");
	case ERatBind::Fire:        return LOCTEXT("Fire", "Atirar");
	case ERatBind::Aim:         return LOCTEXT("Aim", "Mirar");
	case ERatBind::Interact:    return LOCTEXT("Use", "Entrar no veículo / usar");
	case ERatBind::ThrowCheese: return LOCTEXT("Throw", "Lançar o queijo");
	case ERatBind::Reload:      return LOCTEXT("Reload", "Recarregar");
	case ERatBind::Scoreboard:  return LOCTEXT("Score", "Ranking (segurar)");
	default:                    return FText::GetEmpty();
	}
}

FText RatSettings::KeyLabel(const FKey& Key)
{
	static const TMap<FName, FText> Names = {
		{ EKeys::SpaceBar.GetFName(), LOCTEXT("KSpace", "Espaço") },
		{ EKeys::LeftShift.GetFName(), LOCTEXT("KLShift", "Shift esquerdo") },
		{ EKeys::RightShift.GetFName(), LOCTEXT("KRShift", "Shift direito") },
		{ EKeys::LeftControl.GetFName(), LOCTEXT("KLCtrl", "Ctrl esquerdo") },
		{ EKeys::RightControl.GetFName(), LOCTEXT("KRCtrl", "Ctrl direito") },
		{ EKeys::LeftAlt.GetFName(), LOCTEXT("KLAlt", "Alt esquerdo") },
		{ EKeys::LeftMouseButton.GetFName(), LOCTEXT("KLMB", "Botão esquerdo do mouse") },
		{ EKeys::RightMouseButton.GetFName(), LOCTEXT("KRMB", "Botão direito do mouse") },
		{ EKeys::MiddleMouseButton.GetFName(), LOCTEXT("KMMB", "Botão do meio do mouse") },
		{ EKeys::ThumbMouseButton.GetFName(), LOCTEXT("KM4", "Botão lateral 1 do mouse") },
		{ EKeys::ThumbMouseButton2.GetFName(), LOCTEXT("KM5", "Botão lateral 2 do mouse") },
		{ EKeys::Up.GetFName(), LOCTEXT("KUp", "Seta para cima") },
		{ EKeys::Down.GetFName(), LOCTEXT("KDown", "Seta para baixo") },
		{ EKeys::Left.GetFName(), LOCTEXT("KLeft", "Seta para a esquerda") },
		{ EKeys::Right.GetFName(), LOCTEXT("KRight", "Seta para a direita") },
		{ EKeys::Enter.GetFName(), LOCTEXT("KEnter", "Enter") },
		{ EKeys::CapsLock.GetFName(), LOCTEXT("KCaps", "Caps Lock") },
	};
	if (const FText* T = Names.Find(Key.GetFName()))
	{
		return *T;
	}
	return Key.GetDisplayName();
}

RatSettings::FData& RatSettings::Get()
{
	static FData Data;
	if (!bLoaded)
	{
		bLoaded = true;
		for (int32 i = 0; i < static_cast<int32>(ERatBind::Count); ++i)
		{
			Data.Keys[i] = DefaultKey(static_cast<ERatBind>(i));
		}
		Load();
	}
	return Data;
}

void RatSettings::Load()
{
	FData& D = Get();
	if (!GConfig)
	{
		return;
	}
	GConfig->GetFloat(Section, TEXT("MasterVolume"), D.MasterVolume, GGameUserSettingsIni);
	GConfig->GetFloat(Section, TEXT("MouseSensitivity"), D.MouseSensitivity, GGameUserSettingsIni);
	GConfig->GetBool(Section, TEXT("InvertY"), D.bInvertY, GGameUserSettingsIni);
	for (int32 i = 0; i < static_cast<int32>(ERatBind::Count); ++i)
	{
		FString Name;
		if (GConfig->GetString(Section, *FString::Printf(TEXT("Key_%s"), BindKeys[i]), Name, GGameUserSettingsIni))
		{
			const FKey K(*Name);
			if (K.IsValid()) { D.Keys[i] = K; }
		}
	}
	D.MasterVolume = FMath::Clamp(D.MasterVolume, 0.f, 1.f);
	D.MouseSensitivity = FMath::Clamp(D.MouseSensitivity, 0.2f, 2.5f);
}

void RatSettings::Save()
{
	const FData& D = Get();
	if (!GConfig)
	{
		return;
	}
	GConfig->SetFloat(Section, TEXT("MasterVolume"), D.MasterVolume, GGameUserSettingsIni);
	GConfig->SetFloat(Section, TEXT("MouseSensitivity"), D.MouseSensitivity, GGameUserSettingsIni);
	GConfig->SetBool(Section, TEXT("InvertY"), D.bInvertY, GGameUserSettingsIni);
	for (int32 i = 0; i < static_cast<int32>(ERatBind::Count); ++i)
	{
		GConfig->SetString(Section, *FString::Printf(TEXT("Key_%s"), BindKeys[i]), *D.Keys[i].GetFName().ToString(), GGameUserSettingsIni);
	}
	GConfig->Flush(false, GGameUserSettingsIni);
}

#if PLATFORM_WINDOWS
namespace
{
	/**
	 * O Windows guarda "mudo" por aplicativo no mixer de volume; se o jogo ficou mudo numa sessão anterior ele já
	 * abre sem som nenhum (foi o "o jogo não tem som"). Na primeira vez que a sessão de áudio deste processo existe,
	 * tira o mudo. Só uma vez por execução: se o jogador silenciar durante o jogo, fica como ele deixou.
	 */
	void UnmuteOwnAudioSessionOnce()
	{
		static bool bDone = false;
		if (bDone)
		{
			return;
		}
		IMMDeviceEnumerator* Enum = nullptr;
		if (FAILED(CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator), reinterpret_cast<void**>(&Enum))) || !Enum)
		{
			return;
		}
		const DWORD Me = GetCurrentProcessId();
		IMMDeviceCollection* Devices = nullptr;
		if (SUCCEEDED(Enum->EnumAudioEndpoints(eRender, DEVICE_STATE_ACTIVE, &Devices)) && Devices)
		{
			UINT NumDevices = 0;
			Devices->GetCount(&NumDevices);
			for (UINT d = 0; d < NumDevices; ++d)
			{
				IMMDevice* Device = nullptr;
				IAudioSessionManager2* Manager = nullptr;
				IAudioSessionEnumerator* Sessions = nullptr;
				if (SUCCEEDED(Devices->Item(d, &Device)) && Device &&
					SUCCEEDED(Device->Activate(__uuidof(IAudioSessionManager2), CLSCTX_ALL, nullptr, reinterpret_cast<void**>(&Manager))) && Manager &&
					SUCCEEDED(Manager->GetSessionEnumerator(&Sessions)) && Sessions)
				{
					int NumSessions = 0;
					Sessions->GetCount(&NumSessions);
					for (int s = 0; s < NumSessions; ++s)
					{
						IAudioSessionControl* Control = nullptr;
						IAudioSessionControl2* Control2 = nullptr;
						ISimpleAudioVolume* Volume = nullptr;
						DWORD Pid = 0;
						if (SUCCEEDED(Sessions->GetSession(s, &Control)) && Control &&
							SUCCEEDED(Control->QueryInterface(__uuidof(IAudioSessionControl2), reinterpret_cast<void**>(&Control2))) && Control2 &&
							SUCCEEDED(Control2->GetProcessId(&Pid)) && Pid == Me &&
							SUCCEEDED(Control->QueryInterface(__uuidof(ISimpleAudioVolume), reinterpret_cast<void**>(&Volume))) && Volume)
						{
							bDone = true;
							BOOL bMuted = 0;
							float Level = 1.f;
							Volume->GetMute(&bMuted);
							Volume->GetMasterVolume(&Level);
							if (bMuted)
							{
								Volume->SetMute(0, nullptr);
							}
							if (Level < 0.05f)
							{
								Volume->SetMasterVolume(1.f, nullptr);   // volume zerado no mixer também conta como "sem som"
							}
							UE_LOG(LogTemp, Display, TEXT("[Audio] sessão do Windows: estava mudo=%d volume=%.2f -> liberada"), bMuted ? 1 : 0, Level);
						}
						if (Volume) { Volume->Release(); }
						if (Control2) { Control2->Release(); }
						if (Control) { Control->Release(); }
					}
				}
				if (Sessions) { Sessions->Release(); }
				if (Manager) { Manager->Release(); }
				if (Device) { Device->Release(); }
			}
			Devices->Release();
		}
		Enum->Release();
	}
}
#endif

void RatSettings::ApplyAudio(UWorld* World)
{
	if (!World)
	{
		return;
	}
#if PLATFORM_WINDOWS
	UnmuteOwnAudioSessionOnce();
#endif
	if (FAudioDeviceHandle Device = World->GetAudioDevice())
	{
		Device->SetTransientPrimaryVolume(Get().MasterVolume);
	}
}

#undef LOCTEXT_NAMESPACE
