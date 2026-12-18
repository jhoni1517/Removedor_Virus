"""Perfis de um toque: Assistir, Jogar, Bateria — e Normal, que volta tudo como estava antes do primeiro perfil.

Cada perfil junta ajustes que já existem e já são conferidos no celular. Antes do primeiro perfil o CelScan salva
um ponto de restauração ("antes dos perfis"); o Normal restaura esse ponto.
"""

from __future__ import annotations

import json
import re
from typing import Any

from celscan import config
from celscan.acoes import restauracao, turbo

PERFIS = {
    "assistir": {"titulo": "Assistir", "descricao": "Netflix, YouTube e vídeos sem engasgo: tela na taxa máxima, "
                 "economia desligada e apps de vídeo destravados.",
                 "ajustes": ["hz_maximo", "animacoes_rapidas", "fantasmas"], "economia_off": True, "video": True},
    "jogar": {"titulo": "Jogar", "descricao": "Tudo pelo desempenho: taxa máxima, sem troca de rede no meio da "
              "partida e sem economia (esquenta e gasta mais).",
              "ajustes": turbo.PERFIS["maximo"]["ajustes"], "economia_off": True, "video": False},
    "bateria": {"titulo": "Bateria", "descricao": "Dura mais e esquenta menos: tela em economia, apps parados "
                "congelados e menos busca de Wi-Fi.",
                "ajustes": turbo.PERFIS["bateria"]["ajustes"], "economia_off": False, "video": False},
    "normal": {"titulo": "Normal", "descricao": "Volta tudo como estava antes do primeiro perfil.", "ajustes": [],
               "economia_off": False, "video": False},
}
MOTIVO = "antes dos perfis"


def _estado_arq():
    return config.DIR / "perfis.json"


def _ler_estado() -> dict[str, Any]:
    try:
        return json.loads(_estado_arq().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def atual(serial: str) -> dict[str, Any]:
    e = _ler_estado().get(serial) or {}
    return {"perfil": e.get("perfil", "normal"), "ponto": e.get("ponto"),
            "perfis": [{"id": k, "titulo": v["titulo"], "descricao": v["descricao"]} for k, v in PERFIS.items()]}


def _gravar(serial: str, **valores) -> None:
    d = _ler_estado()
    d[serial] = {**(d.get(serial) or {}), **valores}
    config.DIR.mkdir(parents=True, exist_ok=True)
    _estado_arq().write_text(json.dumps(d), encoding="utf-8")


def aplicar(ap, perfil: str, progresso=None, cancelar=None) -> dict[str, Any]:
    if perfil not in PERFIS:
        raise ValueError(f"perfil desconhecido: {perfil}")
    serial = getattr(ap, "serial", "")
    est = _ler_estado().get(serial) or {}
    if perfil == "normal":
        if not est.get("ponto"):
            return {"perfil": "normal", "ok": True, "feitos": ["já está no normal (nenhum perfil foi usado)"]}
        r = restauracao.restaurar(ap, est["ponto"], progresso)
        _gravar(serial, perfil="normal", ponto=None)
        return {"perfil": "normal", "ok": r["ok"], "feitos": [f"{r['mudancas']} mudança(s) desfeitas"],
                "nao_voltaram": r["nao_voltaram"]}
    if not est.get("ponto"):
        p = restauracao.criar(ap, MOTIVO, progresso)
        _gravar(serial, ponto=p["id"])
    cfg = PERFIS[perfil]
    feitos, falhas = [], []
    if progresso:
        progresso({"etapa": "perfil", "descricao": f"Ligando o perfil {cfg['titulo']}", "detalhe": "ajustes",
                   "atual": 1, "total": 3, "estimativa_s": 20})
    ids = [i for i in cfg["ajustes"] if not (i == "hz_maximo" and not turbo._contexto(ap)["hz_max"])]
    if ids:
        r = turbo.aplicar_ajustes(ap, ids, f"Perfil {cfg['titulo']}")
        for x in r["resultado"]:
            (feitos if x["ok"] else falhas).append(turbo.POR_ID[x["id"]].titulo if x["id"] in turbo.POR_ID
                                                    else x["id"])
    if cfg["economia_off"] and (ap.sh("settings get global low_power").strip() == "1"):
        ap.sh("settings put global low_power 0")
        (feitos if ap.sh("settings get global low_power").strip() != "1" else falhas).append("modo economia desligado")
    if cfg["video"]:
        from celscan.acoes import destravar

        if progresso:
            progresso({"etapa": "perfil", "descricao": "Destravando apps de vídeo", "detalhe": "",
                       "atual": 2, "total": 3, "estimativa_s": 60})
        ativos = set(re.findall(r"^package:([\w.]+)", ap.sh("pm list packages -e"), re.M))
        for pkg in [p for p in destravar.VIDEO if p in ativos]:
            if cancelar is not None and cancelar.is_set():
                break
            r = destravar.destravar_app(ap, pkg)
            (feitos if "compilado por completo" in r["feitos"] else falhas).append(destravar.VIDEO[pkg])
    _gravar(serial, perfil=perfil)
    return {"perfil": perfil, "ok": not falhas, "feitos": feitos, "falhas": falhas}
