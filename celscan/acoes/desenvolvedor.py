"""Modo desenvolvedor sem caça ao tesouro + conexão sem fio que se reconecta sozinha.

Atalhos (pelo cabo):
- abre direto a tela de Opções do desenvolvedor (ou "Sobre o telefone", para os 7 toques);
- liga as Opções do desenvolvedor (development_settings_enabled = 1) e a tela ligada enquanto carrega;
- liga a Depuração sem fio (Android 11+).
Antes da primeira conexão o PC não alcança o celular: aí o CelScan mostra o caminho exato da marca.

Sem fio estável:
- "Deixar sem fio": com o cabo ainda ligado, põe o adb em TCP 5555 e conecta pelo IP; o IP fica guardado;
- um vigia tenta reconectar sozinho (IPs guardados + celulares já pareados que anunciam _adb-tls-connect).
"""

from __future__ import annotations

import json
import re
import threading
import time
from typing import Any

from celscan import config
from celscan.core import adb

TELAS = {
    "desenvolvedor": ["am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
                      "am start -n com.android.settings/.Settings\\$DevelopmentSettingsDashboardActivity"],
    "sobre": ["am start -a android.settings.DEVICE_INFO_SETTINGS",
              "am start -n com.android.settings/.Settings\\$MyDeviceInfoActivity"],
    "sem_fio": ["am start -a android.settings.WIRELESS_DEBUGGING_SETTINGS",
                "am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS"],
}
PASSOS = {
    "xiaomi": ["Configurações > Sobre o telefone", "Toque 7 vezes em 'Versão do SO' (HyperOS) ou 'Versão da MIUI'",
               "Volte: Configurações > Configurações adicionais > Opções do desenvolvedor",
               "Ligue 'Depuração USB' e também 'Depuração USB (Configurações de segurança)'",
               "Ao conectar o cabo, toque em 'Permitir' no aviso do celular"],
    "samsung": ["Configurações > Sobre o telefone > Informações do software",
                "Toque 7 vezes em 'Número de compilação'", "Volte: Configurações > Opções do desenvolvedor",
                "Ligue 'Depuração USB'", "Ao conectar o cabo, toque em 'Permitir'"],
    "motorola": ["Configurações > Sobre o telefone", "Toque 7 vezes em 'Número da versão'",
                 "Configurações > Sistema > Opções do desenvolvedor", "Ligue 'Depuração USB'",
                 "Ao conectar o cabo, toque em 'Permitir'"],
    "outros": ["Configurações > Sobre o telefone (às vezes em 'Informações do software')",
               "Toque 7 vezes em 'Número da versão' / 'Número de compilação'",
               "Procure 'Opções do desenvolvedor' em Configurações (ou Sistema)", "Ligue 'Depuração USB'",
               "Ao conectar o cabo, toque em 'Permitir'"],
}


def passos(marca: str | None = None) -> dict[str, list[str]]:
    m = (marca or "").lower()
    chave = "xiaomi" if any(x in m for x in ("xiaomi", "redmi", "poco")) else m if m in PASSOS else None
    return {chave: PASSOS[chave]} if chave else PASSOS


def abrir(ap, tela: str) -> dict[str, Any]:
    """Abre a tela no celular. Tenta o atalho padrão e o do fabricante; acorda a tela antes."""
    if tela not in TELAS:
        raise ValueError(f"tela desconhecida: {tela}")
    ap.sh("input keyevent KEYCODE_WAKEUP", erro=True)
    for cmd in TELAS[tela]:
        out = ap.sh(cmd, erro=True)
        if "Error" not in out and "Exception" not in out:
            return {"ok": True, "tela": tela}
    return {"ok": False, "tela": tela, "erro": "o celular não abriu essa tela; abra pelo caminho mostrado"}


def ligar(ap, tela_ligada: bool = True) -> dict[str, Any]:
    """Liga as Opções do desenvolvedor e, opcional, a tela sempre acesa no carregador (para não cair no meio)."""
    feitos, falhas = [], []
    ap.sh("settings put global development_settings_enabled 1", erro=True)
    (feitos if ap.sh("settings get global development_settings_enabled").strip() == "1" else falhas).append(
        "Opções do desenvolvedor ligadas")
    if tela_ligada:
        ap.sh("settings put global stay_on_while_plugged_in 7", erro=True)
        (feitos if ap.sh("settings get global stay_on_while_plugged_in").strip() == "7" else falhas).append(
            "tela ligada enquanto carrega")
    return {"ok": not falhas, "feitos": feitos, "falhas": falhas}


# ---------------------------------------------------------------------------------------------- sem fio estável

def _arq():
    return config.DIR / "sem_fio.json"


def conhecidos() -> dict[str, dict[str, Any]]:
    try:
        d = json.loads(_arq().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar(endereco: str, info: dict[str, Any]) -> None:
    d = conhecidos()
    d[endereco] = {**d.get(endereco, {}), **info, "visto": time.time()}
    config.DIR.mkdir(parents=True, exist_ok=True)
    _arq().write_text(json.dumps(d), encoding="utf-8")


def esquecer(endereco: str) -> None:
    d = conhecidos()
    d.pop(endereco, None)
    _arq().write_text(json.dumps(d), encoding="utf-8")


def ip_wifi(ap) -> str | None:
    saida = ap.sh("ip -f inet addr show wlan0 2>/dev/null; ip -f inet addr show 2>/dev/null | grep -A2 wlan", erro=True)
    m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)/", saida)
    return m.group(1) if m and not m.group(1).startswith("127.") else None


def deixar_sem_fio(ap, modelo: str = "") -> dict[str, Any]:
    """Com o cabo ligado: adb em TCP 5555 + conecta pelo IP. Depois dá para tirar o cabo."""
    ip = ip_wifi(ap)
    if not ip:
        return {"ok": False, "erro": "o celular não está num Wi-Fi (ligue o Wi-Fi na mesma rede do PC)"}
    ap.adb("tcpip", "5555", timeout=20, erro=True)
    endereco = f"{ip}:5555"
    saida = ""
    for _ in range(6):
        time.sleep(1.5)
        saida = adb.conectar(endereco)
        if "connected" in saida.lower() and "cannot" not in saida.lower():
            _guardar(endereco, {"modelo": modelo, "tipo": "tcpip"})
            return {"ok": True, "endereco": endereco, "obs": "Pode tirar o cabo. Se o celular reiniciar, ligue o cabo "
                    "uma vez e clique de novo (ou use a Depuração sem fio do Android 11+, que volta sozinha)."}
    return {"ok": False, "erro": f"não conectou pelo Wi-Fi ({saida or 'sem resposta'}); PC e celular estão na mesma "
                                 "rede? Algumas redes de visitante bloqueiam."}


RX_MDNS = re.compile(r"(\S+)\s+_adb-tls-connect\._tcp\.?\s+(\d+\.\d+\.\d+\.\d+:\d+)")


def reconectar(listados: set[str]) -> list[str]:
    """Uma rodada do vigia: tenta os IPs guardados e os celulares já pareados que anunciam na rede."""
    feitos = []
    alvos = [e for e in conhecidos() if e not in listados]
    try:
        saida = adb.run(["mdns", "services"], timeout=10).stdout or ""
        alvos += [end for _nome, end in RX_MDNS.findall(saida) if end not in listados and end not in alvos]
    except adb.AdbErro:
        pass
    for end in alvos[:8]:
        try:
            out = adb.conectar(end).lower()
        except adb.AdbErro:
            continue
        if "connected" in out and "cannot" not in out and "failed" not in out:
            feitos.append(end)
            if end in conhecidos() or "_adb-tls" not in end:
                _guardar(end, {})
    return feitos


def vigiar(listados, parar: threading.Event, intervalo: float = 20.0) -> None:
    """Laço em segundo plano: a cada 20 s reconecta o que caiu. listados() devolve os seriais vistos agora."""
    while not parar.wait(intervalo):
        try:
            atuais = listados()
            if atuais is None:  # modo mouse OTG: porta USB reservada, não mexe no adb
                continue
            reconectar(set(atuais))
        except Exception:  # noqa: BLE001 - o vigia nunca derruba o programa
            continue
