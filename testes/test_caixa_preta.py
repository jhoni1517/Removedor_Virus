"""Caixa-preta: o veredito em português sai dos registros reais do Android."""
from celscan.acoes import caixa_preta as cp


def ids(*a, **k):
    return [c["id"] for c in cp.analisar(*a, **k)]


def test_sistema_caiu_e_gpu():
    log = "12-17 19:10:01.1 E kgsl-3d0: |kgsl_gpu_fault| GPU fault\n"
    r = ids([("2026-12-17 19:10:02", "system_server_watchdog")], "", log, "", "", False)
    assert r[:2] == ["sistema_caiu", "gpu"]


def test_decoder_e_app_fechou():
    crash = ("--------- beginning of crash\nE AndroidRuntime: FATAL EXCEPTION: main\n"
             "E AndroidRuntime: Process: com.crunchyroll.crunchyroid, PID: 1\n"
             "E AndroidRuntime: android.media.MediaCodec$CodecException: Error 0xffffec77\n")
    r = ids([], crash, "", "", "", False)
    assert "decodificador" in r and "app_fechou" in r


def test_memoria_e_calor():
    log = "\n".join(["I lowmemorykiller: Kill 'com.x' (1)"] * 6)
    r = ids([], "", log, "Thermal Status: 3", "", False)
    assert "memoria" in r and "calor" in r


def test_nada():
    assert ids([], "", "", "", "", False) == ["nada"]


def test_reiniciou_inteiro():
    assert ids([], "", "", "", "", True)[0] == "sistema_caiu"
