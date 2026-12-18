"""Vigia contínuo: enquanto o celular está conectado, avisa NA HORA quando algo suspeito acontece.

A cada ~30 s (só quando o celular não está ocupado com outra operação), numa chamada só:
- app novo instalado (e se veio de fora da loja);
- alguém ligou uma acessibilidade ou um "leitor de notificações" (o caminho nº 1 dos golpes de banco);
- novo administrador do dispositivo;
- tela de anúncio aberta por cima de outro app (adware).
A primeira leitura é só a base: nada é alertado sobre o que já estava lá (para isso existe a verificação).
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from typing import Any

from celscan.acoes import flagrante
from celscan.config import LOJAS

LEITURA = r"""
sec(){ echo "@@SEC $1"; }
sec pacotes; pm list packages -3 -i
sec acess; settings get secure enabled_accessibility_services
sec notif; settings get secure enabled_notification_listeners
sec admins; dumpsys device_policy 2>/dev/null | grep -E 'admin=ComponentInfo' | head -n 20
sec foco; dumpsys window | grep -m1 mCurrentFocus
sec fim
"""
RX_PKG = re.compile(r"^package:([\w.]+)\s+installer=(\S*)", re.M)


def _lista(valor: str) -> set[str]:
    v = (valor or "").strip()
    return set() if v in ("", "null") else {x for x in v.split(":") if x}


def ler(s: dict[str, str]) -> dict[str, Any]:
    pacotes = {p: (i if i != "null" else "") for p, i in RX_PKG.findall(s.get("pacotes", ""))}
    m = flagrante.RX_FOCO.search(s.get("foco", ""))
    foco, atividade = (m.group(1), m.group(2) or "") if m else (None, "")
    return {"pacotes": pacotes, "acess": _lista(s.get("acess", "")), "notif": _lista(s.get("notif", "")),
            "admins": set(re.findall(r"ComponentInfo\{([^}]+)\}", s.get("admins", ""))),
            "foco": foco, "anuncio": bool(foco and flagrante.ANUNCIOS.search(atividade))}


def comparar(antes: dict[str, Any] | None, agora: dict[str, Any]) -> list[dict[str, Any]]:
    """Alertas do que mudou desde a última leitura."""
    if antes is None:
        return []
    alertas = []
    for p in sorted(set(agora["pacotes"]) - set(antes["pacotes"])):
        inst = agora["pacotes"][p]
        fora = inst not in LOJAS
        alertas.append({"nivel": "ALTO" if fora else "BAIXO", "tipo": "instalado", "pacote": p,
                        "texto": f"App novo instalado: {p}" + (f" (veio de fora da loja: {inst or 'desconhecido'})"
                                                               if fora else " (pela loja)")})
    for comp in sorted(agora["acess"] - antes["acess"]):
        alertas.append({"nivel": "ALTO", "tipo": "acessibilidade", "pacote": comp.split("/")[0],
                        "texto": f"Acessibilidade ligada para {comp.split('/')[0]}: pode ler a tela e tocar sozinho. "
                                 "Se não foi você, desligue agora."})
    for comp in sorted(agora["notif"] - antes["notif"]):
        alertas.append({"nivel": "MÉDIO", "tipo": "notificacoes", "pacote": comp.split("/")[0],
                        "texto": f"{comp.split('/')[0]} agora lê todas as notificações (inclusive códigos de SMS)."})
    for comp in sorted(agora["admins"] - antes["admins"]):
        alertas.append({"nivel": "ALTO", "tipo": "admin", "pacote": comp.split("/")[0],
                        "texto": f"{comp.split('/')[0]} virou administrador do celular (fica difícil de remover)."})
    if agora["anuncio"] and not antes.get("anuncio") and antes.get("foco") and antes["foco"] != agora["foco"]:
        alertas.append({"nivel": "MÉDIO", "tipo": "anuncio", "pacote": agora["foco"],
                        "texto": f"Anúncio de tela cheia de {agora['foco']} abriu por cima de {antes['foco']}."})
    return alertas


class Vigia:
    def __init__(self, publicar, ocupado, intervalo: float = 30.0):
        self.publicar, self.ocupado, self.intervalo = publicar, ocupado, intervalo
        self.base: dict[str, dict[str, Any]] = {}
        self.alertas: dict[str, deque] = {}

    def rodada(self, serial: str, ap) -> list[dict[str, Any]]:
        agora = ler(ap.script(LEITURA, timeout=60))
        novos = comparar(self.base.get(serial), agora)
        self.base[serial] = agora
        for a in novos:
            a = {**a, "serial": serial, "quando": time.time()}
            self.alertas.setdefault(serial, deque(maxlen=60)).appendleft(a)
            self.publicar({"tipo": "alerta", "alerta": a})
        return novos

    def lista(self, serial: str) -> list[dict[str, Any]]:
        return list(self.alertas.get(serial, ()))

    def laco(self, seriais, parar: threading.Event, ligado) -> None:
        from celscan.core import adb

        while not parar.wait(self.intervalo):
            if not ligado():
                continue
            vistos = seriais()
            for s in list(self.base):
                if s not in vistos:
                    self.base.pop(s, None)  # desconectou: na volta a primeira leitura é base de novo
            for s in vistos:
                if self.ocupado(s):
                    continue
                try:
                    self.rodada(s, adb.Aparelho(s))
                except Exception:  # noqa: BLE001 - o vigia nunca derruba o programa
                    continue
