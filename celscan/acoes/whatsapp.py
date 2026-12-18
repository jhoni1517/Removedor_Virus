"""Limpeza do WhatsApp (e WhatsApp Business): o que mais enche o celular, separado por tipo e por idade.

Fotos, vídeos, áudios, notas de voz, figurinhas, documentos, GIFs e status, com quanto ocupa no total e quanto é
de mais de 3 meses / 1 ano. Apaga por tipo + idade, SEMPRE copiando antes para o PC (mesma rotina do Espaço).
Por conversa não dá: o WhatsApp guarda quem mandou cada arquivo num banco criptografado; o CelScan não mexe nele.
"""

from __future__ import annotations

import shlex
from typing import Any

BASES = {"whatsapp": "/sdcard/Android/media/com.whatsapp/WhatsApp/Media",
         "business": "/sdcard/Android/media/com.whatsapp.w4b/WhatsApp Business/Media",
         "antigo": "/sdcard/WhatsApp/Media"}
TIPOS = {
    "fotos": ("Fotos", "WhatsApp Images"), "videos": ("Vídeos", "WhatsApp Video"),
    "audios": ("Áudios e músicas", "WhatsApp Audio"), "voz": ("Notas de voz", "WhatsApp Voice Notes"),
    "documentos": ("Documentos", "WhatsApp Documents"), "figurinhas": ("Figurinhas", "WhatsApp Stickers"),
    "gifs": ("GIFs", "WhatsApp Animated Gifs"), "status": ("Status salvos", ".Statuses"),
}
AWK = ("awk -v agora=$(date +%s) '{n++; t+=$1; if (agora-$2>7776000) {v+=$1; nv++} "
       "if (agora-$2>31536000) {a+=$1; na++}} END {print n+0, t+0, nv+0, v+0, na+0, a+0}'")


def _script() -> str:
    linhas = ['sec(){ echo "@@SEC $1"; }']
    for b, base in BASES.items():
        for t, (_n, pasta) in TIPOS.items():
            d = shlex.quote(f"{base}/{pasta}")
            linhas.append(f"sec {b}_{t}; find {d} -type f ! -name .nomedia -exec stat -c '%s %Y' {{}} + 2>/dev/null"
                          f" | {AWK}")
    linhas.append("sec fim")
    return "\n".join(linhas)


def montar(s: dict[str, str]) -> dict[str, Any]:
    tipos: dict[str, dict[str, Any]] = {}
    for t, (nome, _p) in TIPOS.items():
        x = {"id": t, "nome": nome, "arquivos": 0, "mb": 0.0, "mb_3meses": 0.0, "mb_1ano": 0.0,
             "arquivos_3meses": 0, "arquivos_1ano": 0}
        for b in BASES:
            v = (s.get(f"{b}_{t}") or "").split()
            if len(v) == 6 and all(p.isdigit() for p in v):
                n, tot, nv, vel, na, ano = map(int, v)
                x["arquivos"] += n
                x["mb"] += tot / 1048576
                x["arquivos_3meses"] += nv
                x["mb_3meses"] += vel / 1048576
                x["arquivos_1ano"] += na
                x["mb_1ano"] += ano / 1048576
        for k in ("mb", "mb_3meses", "mb_1ano"):
            x[k] = round(x[k], 1)
        if x["arquivos"]:
            tipos[t] = x
    total = round(sum(x["mb"] for x in tipos.values()), 1)
    return {"tipos": sorted(tipos.values(), key=lambda x: -x["mb"]), "total_mb": total,
            "obs": "Separado por tipo e idade. Por conversa não dá sem abrir o banco criptografado do WhatsApp."}


def resumo(ap) -> dict[str, Any]:
    return montar(ap.script(_script(), timeout=300))


def arquivos(ap, tipos: list[str], dias: int) -> list[str]:
    if any(t not in TIPOS for t in tipos):
        raise ValueError("tipo desconhecido")
    if not 0 <= dias <= 3650:
        raise ValueError("dias: entre 0 e 3650")
    idade = f"-mtime +{dias}" if dias else ""
    res: list[str] = []
    for base in BASES.values():
        for t in tipos:
            d = shlex.quote(f"{base}/{TIPOS[t][1]}")
            saida = ap.sh(f"find {d} -type f ! -name .nomedia {idade} 2>/dev/null | head -n 20000", timeout=180)
            res += [x for x in saida.splitlines() if x.strip()]
    return res


def limpar(ap, tipos: list[str], dias: int, backup_dir, progresso=None) -> dict[str, Any]:
    from celscan.acoes import gastos

    lista = arquivos(ap, tipos, dias)
    r = gastos.apagar(ap, lista, backup_dir, progresso)
    return {**r, "encontrados": len(lista)}
