"""Privacidade: quem usou a câmera, o microfone e a localização — e quando. Com botão para tirar o acesso.

O próprio Android anota cada uso (appops). Uma leitura só do 'dumpsys appops' dá, por app, o último acesso de cada
sensor. Pega o que o antivírus não acusa: app sério que abusa (rede social ouvindo, lanterna pedindo localização)
e espião disfarçado. Tirar o acesso revoga a permissão e trava o appops, com desfazer no Histórico.
"""

from __future__ import annotations

import re
from typing import Any

from celscan.acoes import quarentena
from celscan.core.seguranca import exigir_pacote

SENSORES = {"CAMERA": "camera", "RECORD_AUDIO": "microfone", "FINE_LOCATION": "localizacao",
            "COARSE_LOCATION": "localizacao"}
PERMISSOES = {"camera": ["android.permission.CAMERA"], "microfone": ["android.permission.RECORD_AUDIO"],
              "localizacao": ["android.permission.ACCESS_FINE_LOCATION", "android.permission.ACCESS_COARSE_LOCATION",
                              "android.permission.ACCESS_BACKGROUND_LOCATION"]}
OPS_DO = {"camera": ["CAMERA"], "microfone": ["RECORD_AUDIO"], "localizacao": ["FINE_LOCATION", "COARSE_LOCATION"]}
CMD = ("dumpsys appops 2>/dev/null | grep -E '^ *Package [A-Za-z0-9_.]+:|^ +[A-Z_]+ \\(|Access:|time=|Running'")
RX_PKG = re.compile(r"^\s*Package ([\w.]+):")
RX_OP = re.compile(r"^\s+([A-Z_]+) \((\w+)\):(.*)$")
RX_REL = re.compile(r"\(-((?:\d+(?:ms|[dhms]))+)\)")
RX_ANTIGO = re.compile(r"time=\+((?:\d+(?:ms|[dhms]))+) ago")
SEMANA = 7 * 86400


def segundos(t: str) -> float:
    total = 0.0
    for n, u in re.findall(r"(\d+)(ms|d|h|m|s)", t):
        total += int(n) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}[u]
    return total


def ler(texto: str) -> dict[str, dict[str, dict[str, Any]]]:
    """pacote -> sensor -> {s_atras (mais recente), modo, agora}."""
    res: dict[str, dict[str, dict[str, Any]]] = {}
    pkg = op = None
    for linha in texto.splitlines():
        m = RX_PKG.match(linha)
        if m:
            pkg, op = m.group(1), None
            continue
        m = RX_OP.match(linha)
        if m:
            op = m.group(1) if m.group(1) in SENSORES else None
            if op and pkg:
                x = res.setdefault(pkg, {}).setdefault(SENSORES[op], {"s_atras": None, "modo": m.group(2),
                                                                       "agora": False})
                if m.group(2) in ("allow", "foreground"):
                    x["modo"] = m.group(2)
                resto = m.group(3)
                a = RX_ANTIGO.search(resto)
                if a:
                    _anotar(x, segundos(a.group(1)), "running" in resto.lower())
            continue
        if op and pkg and ("Access:" in linha or "time=" in linha or "Running" in linha):
            x = res[pkg][SENSORES[op]]
            r = RX_REL.search(linha) or RX_ANTIGO.search(linha)
            agora = "running" in linha.lower()
            if r:
                _anotar(x, segundos(r.group(1)), agora)
            elif agora:
                x["agora"] = True
    return res


def _anotar(x: dict[str, Any], s: float, agora: bool) -> None:
    if x["s_atras"] is None or s < x["s_atras"]:
        x["s_atras"] = s
    x["agora"] = x["agora"] or agora


def relatorio(texto: str, nomes: dict[str, str] | None = None, terceiros: set[str] | None = None) -> dict[str, Any]:
    nomes = nomes or {}
    apps = []
    for pkg, sens in ler(texto).items():
        usos = {k: v for k, v in sens.items() if v["agora"] or (v["s_atras"] is not None and v["s_atras"] <= SEMANA)}
        if not usos:
            continue
        recente = min((v["s_atras"] for v in usos.values() if v["s_atras"] is not None), default=0)
        apps.append({"pacote": pkg, "nome": nomes.get(pkg), "usos": usos, "recente_s": recente,
                     "agora": any(v["agora"] for v in usos.values()),
                     "do_usuario": terceiros is None or pkg in terceiros})
    apps.sort(key=lambda a: (not a["agora"], not a["do_usuario"], a["recente_s"]))
    return {"apps": apps, "agora": [a["pacote"] for a in apps if a["agora"]]}


def ler_celular(ap) -> dict[str, Any]:
    terceiros = set(re.findall(r"^package:([\w.]+)", ap.sh("pm list packages -3"), re.M))
    return relatorio(ap.sh(CMD, timeout=120), terceiros=terceiros)


def revogar(ap, pkg: str, sensor: str) -> dict[str, Any]:
    """Tira o acesso do app ao sensor (permissão + appops). Registra para desfazer."""
    exigir_pacote(pkg)
    if sensor not in PERMISSOES:
        raise ValueError(f"sensor desconhecido: {sensor}")
    concedidas = ap.sh(f"dumpsys package {pkg} | grep -E 'permission\\.(CAMERA|RECORD_AUDIO|ACCESS_)'", erro=True)
    desfazer: list[dict[str, Any]] = []
    revogar_perm = [p for p in PERMISSOES[sensor] if re.search(rf"{re.escape(p)}: granted=true", concedidas)]
    for p in revogar_perm:
        desfazer.append({"tipo": "cmd", "desfazer": f"pm grant {pkg} {p}", "descricao": f"{pkg}: {p} de volta"})
    ops = []
    for op in OPS_DO[sensor]:
        m = re.search(rf"{op}:\s*(\w+)", ap.sh(f"appops get {pkg} {op}"))
        anterior = m.group(1) if m else "default"
        if anterior not in ("ignore", "deny"):
            desfazer.append({"tipo": "appops", "pacote": pkg, "op": op, "anterior": anterior})
            ops.append(op)
    pasta = quarentena.criar_ajuste(ap, f"privacidade-{pkg}", f"Sem {sensor}: {pkg}", desfazer) if desfazer else None
    for p in revogar_perm:
        ap.sh(f"pm revoke {pkg} {p}", erro=True)
    for op in ops:
        ap.sh(f"appops set {pkg} {op} ignore", erro=True)
    ap.sh(f"am force-stop {pkg}")
    conferido = all(re.search(rf"{op}:\s*(ignore|deny)", ap.sh(f"appops get {pkg} {op}")) for op in OPS_DO[sensor])
    return {"pacote": pkg, "sensor": sensor, "ok": conferido, "desfazer_id": pasta.name if pasta else None,
            "permissoes": revogar_perm}
