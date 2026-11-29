"""Ponto de restauração: foto do estado do celular antes de mexer, e "voltar tudo" num clique.

Guarda o que o CelScan pode mudar: configurações (global/secure/system), quais apps estão ativos, desativados ou
removidos para o usuário, permissões especiais (appops) dos apps, baldes de uso, apps sem internet em segundo
plano e o device_config do gerenciador de memória. Restaurar compara a foto com o celular agora e volta só o
que mudou — sem apagar nada que o usuário instalou depois.
"""

from __future__ import annotations

import json
import re
import shlex
import time
from typing import Any

from celscan import config
from celscan.core.seguranca import essencial

OPS = ("RUN_ANY_IN_BACKGROUND", "POST_NOTIFICATION", "WAKE_LOCK", "SYSTEM_ALERT_WINDOW", "REQUEST_INSTALL_PACKAGES")
# chaves que mudam sozinhas (relógio, contadores, sessão): restaurar essas seria lixo ou atrapalharia
VOLATEIS = re.compile(r"(time|count|boot|last|_ts$|timestamp|uptime|session|uuid|token|seed|_id$|nonce|cache|"
                      r"screen_brightness$|volume|ringtone|wifi_saved|bluetooth_addr|battery|dock|alarm|"
                      r"usb_|adb_|development_settings|stay_on|zen_|charging|night_display_last)", re.I)
FOTO = r"""
sec(){ echo "@@SEC $1"; }
sec global; settings list global
sec secure; settings list secure
sec system; settings list system
sec todos; pm list packages -u
sec instalados; pm list packages
sec desativados; pm list packages -d
sec baldes; am get-standby-bucket 2>/dev/null
sec netpol; cmd netpolicy list restrict-background-blacklist 2>/dev/null
sec am; device_config list activity_manager 2>/dev/null
sec sync; device_config get_sync_disabled_for_tests 2>/dev/null
sec appops; dumpsys appops 2>/dev/null | grep -E '^ *Package [A-Za-z0-9_.]+:|^ +(OPS_AQUI) \('
sec fim
""".replace("OPS_AQUI", "|".join(OPS))
RX_PKG = re.compile(r"^package:([\w.]+)", re.M)


def _pasta():
    return config.DIR / "pontos"


# Só as configurações que o CelScan mexe entram na foto. Restaurar "tudo" voltaria Wi-Fi, dados, acessibilidade
# (inclusive a de um vírus já removido) e o que o usuário mudou por conta própria depois.
EXTRAS = {("global", "low_power"), ("global", "private_dns_mode"), ("global", "private_dns_specifier"),
          ("global", "package_verifier_enable"), ("global", "window_animation_scale"),
          ("global", "transition_animation_scale"), ("global", "animator_duration_scale")}


def _chaves() -> set[tuple[str, str]]:
    from celscan.acoes import turbo

    chaves = set(EXTRAS)
    for a in turbo.AJUSTES:
        for tipo, ns, chave, _ in a.mudancas:
            if tipo == "settings":
                chaves.add((ns, chave))
    return chaves


def _settings(texto: str, ns: str | None = None) -> dict[str, str]:
    permitidas = _chaves() if ns else None
    res = {}
    for linha in texto.splitlines():
        k, sep, v = linha.partition("=")
        if not sep or not re.fullmatch(r"[\w.\-]+", k) or len(v) >= 2000:
            continue
        if permitidas is not None:
            if (ns, k) in permitidas:
                res[k] = v
        elif not VOLATEIS.search(k):
            res[k] = v
    return res


def _appops(texto: str) -> dict[str, dict[str, str]]:
    """Modos que fogem do padrão, por app (o dumpsys só lista o que foi mexido ou usado)."""
    res: dict[str, dict[str, str]] = {}
    atual = None
    for linha in texto.splitlines():
        m = re.match(r"^\s*Package ([\w.]+):", linha)
        if m:
            atual = m.group(1)
            continue
        m = re.match(r"^\s+([A-Z_]+) \((\w+)\)", linha)
        if atual and m and m.group(1) in OPS:
            res.setdefault(atual, {})[m.group(1)] = m.group(2)
    return res


def montar(s: dict[str, str]) -> dict[str, Any]:
    todos = set(RX_PKG.findall(s.get("todos", "")))
    instalados = set(RX_PKG.findall(s.get("instalados", "")))
    desativados = set(RX_PKG.findall(s.get("desativados", "")))
    estado = {p: ("removido" if p not in instalados else "desativado" if p in desativados else "ativo")
              for p in todos}
    baldes = {}
    for linha in s.get("baldes", "").splitlines():
        m = re.match(r"^\s*([\w.]+):\s*(\d+)", linha)
        if m:
            baldes[m.group(1)] = m.group(2)
    return {"settings": {ns: _settings(s.get(ns, ""), ns) for ns in ("global", "secure", "system")},
            "pacotes": estado, "appops": _appops(s.get("appops", "")), "baldes": baldes,
            "netpol": sorted(set(re.findall(r"\b(\d{4,})\b", s.get("netpol", "")))),
            "activity_manager": _settings(s.get("am", "")), "sync": (s.get("sync") or "none").strip().split()[0]
            if (s.get("sync") or "").strip() else "none"}


def criar(ap, motivo: str = "manual", progresso=None) -> dict[str, Any]:
    if progresso:
        progresso({"etapa": "ponto", "descricao": "Salvando ponto de restauração", "detalhe": "foto do celular "
                   "antes de mexer", "atual": None, "total": None, "estimativa_s": 40})
    foto = montar(ap.script(FOTO, timeout=600))
    serial = re.sub(r"[^A-Za-z0-9]", "", getattr(ap, "serial", "") or "x")[:24] or "x"
    ident = f"{serial}-{int(time.time())}"
    d = {"id": ident, "serial": getattr(ap, "serial", ""), "data": time.time(), "motivo": motivo, **foto}
    _pasta().mkdir(parents=True, exist_ok=True)
    (_pasta() / f"{ident}.json").write_text(json.dumps(d), encoding="utf-8")
    return {"id": ident, "data": d["data"], "motivo": motivo, "apps": len(foto["pacotes"]),
            "configuracoes": sum(len(v) for v in foto["settings"].values())}


def listar(serial: str) -> list[dict[str, Any]]:
    res = []
    for arq in sorted(_pasta().glob("*.json"), reverse=True):
        try:
            d = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("serial") == serial:
            res.append({"id": d["id"], "data": d["data"], "motivo": d.get("motivo", "")})
    return res[:20]


def _ler(ident: str) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9]{1,24}-\d{6,12}", ident or ""):
        raise ValueError("ponto de restauração inválido")
    return json.loads((_pasta() / f"{ident}.json").read_text(encoding="utf-8"))


def diferencas(antes: dict[str, Any], agora: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Comandos para voltar ao estado da foto: [(tipo, comando, descrição)]."""
    cmds: list[tuple[str, str, str]] = []
    for ns in ("global", "secure", "system"):
        a, b = antes["settings"].get(ns, {}), agora["settings"].get(ns, {})
        for k, v in a.items():
            if b.get(k) != v:
                cmds.append(("config", f"settings put {ns} {k} {shlex.quote(v)}", f"{ns}/{k}"))
        for k in set(b) - set(a):  # o CelScan criou depois da foto
            cmds.append(("config", f"settings delete {ns} {k}", f"{ns}/{k} (criada depois)"))
    for p, est in antes["pacotes"].items():
        atual = agora["pacotes"].get(p)
        if atual is None or atual == est or essencial(p):
            continue
        if est == "ativo":
            cmds.append(("app", f"pm enable --user 0 {p}; cmd package install-existing --user 0 {p}; "
                                f"pm unsuspend --user 0 {p}", f"{p} de volta"))
        elif est == "desativado":
            cmds.append(("app", f"pm disable-user --user 0 {p}", f"{p} desativado de novo"))
        elif est == "removido" and atual != "removido":
            cmds.append(("app", f"pm uninstall -k --user 0 {p}", f"{p} removido de novo"))
    for p in set(antes["appops"]) | set(agora["appops"]):
        a_ops, b_ops = antes["appops"].get(p, {}), agora["appops"].get(p, {})
        for op in set(a_ops) | set(b_ops):
            alvo = a_ops.get(op, "default")
            if b_ops.get(op, "default") != alvo and p in agora["pacotes"]:
                cmds.append(("permissao", f"appops set {p} {op} {alvo}", f"{p} {op}"))
    nomes = {"5": "exempted", "10": "active", "20": "working_set", "30": "frequent", "40": "rare", "45": "restricted",
             "50": "never"}
    for p, b in antes["baldes"].items():
        if agora["baldes"].get(p) not in (None, b) and b in nomes and b not in ("5", "50"):
            cmds.append(("balde", f"am set-standby-bucket {p} {nomes[b]}", p))
    a_np, b_np = set(antes["netpol"]), set(agora["netpol"])
    cmds += [("internet", f"cmd netpolicy add restrict-background-blacklist {u}", f"uid {u}") for u in a_np - b_np]
    cmds += [("internet", f"cmd netpolicy remove restrict-background-blacklist {u}", f"uid {u}") for u in b_np - a_np]
    for k, v in antes["activity_manager"].items():
        if agora["activity_manager"].get(k) != v:
            cmds.append(("memoria", f"device_config put activity_manager {k} {shlex.quote(v)}", k))
    for k in set(agora["activity_manager"]) - set(antes["activity_manager"]):
        cmds.append(("memoria", f"device_config delete activity_manager {k}", k))
    if antes.get("sync") != agora.get("sync") and antes.get("sync") in ("none", "persistent", "until_reboot"):
        cmds.append(("memoria", f"device_config set_sync_disabled_for_tests {antes['sync']}", "sincronização"))
    return cmds


def restaurar(ap, ident: str, progresso=None) -> dict[str, Any]:
    antes = _ler(ident)
    if progresso:
        progresso({"etapa": "ponto", "descricao": "Comparando com o ponto de restauração", "detalhe": "",
                   "atual": 0, "total": 2, "estimativa_s": 60})
    agora = montar(ap.script(FOTO, timeout=600))
    cmds = diferencas(antes, agora)
    if progresso:
        progresso({"etapa": "ponto", "descricao": "Voltando ao estado salvo", "detalhe": f"{len(cmds)} mudança(s)",
                   "atual": 1, "total": 2, "estimativa_s": max(5, len(cmds) // 5)})
    # em lotes: centenas de "settings put" num shell só, em vez de uma conexão por comando
    for i in range(0, len(cmds), 40):
        ap.sh("; ".join(c for _, c, _ in cmds[i:i + 40]), timeout=300, erro=True)
    sobra = diferencas(antes, montar(ap.script(FOTO, timeout=600))) if cmds else []
    por_tipo: dict[str, int] = {}
    for t, _, _ in cmds:
        por_tipo[t] = por_tipo.get(t, 0) + 1
    return {"mudancas": len(cmds), "por_tipo": por_tipo, "nao_voltaram": [d for _, _, d in sobra][:30],
            "ok": not sobra}
