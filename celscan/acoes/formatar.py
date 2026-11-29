"""Antes e depois de formatar: guarda TUDO no PC e devolve no celular limpo.

Antes: arquivos (fotos, WhatsApp, documentos... pela rotina de backup), os APKs dos apps instalados pelo usuário
(com os pedaços "split") e os contatos em .vcf quando o Android deixa ler.
Depois: devolve cada arquivo para a MESMA pasta (mapa_celular.json), reinstala os apps pelo cabo e coloca o .vcf
em Download e abre a importação de contatos. Dados internos dos apps (login, jogo salvo) não saem sem root: quem
guarda isso é a conta do próprio app (WhatsApp: backup do Google Drive; jogos: Play Games).
"""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any

from celscan.acoes import backup
from celscan.core.adb import AdbErro
from celscan.core.seguranca import exigir_pacote

RX_PKG = re.compile(r"^package:([\w.]+)", re.M)


def _tamanho_remoto(ap, caminhos: list[str]) -> int:
    saida = ap.sh("stat -c %s " + " ".join(shlex.quote(c) for c in caminhos) + " 2>/dev/null", erro=True)
    return sum(int(x) for x in saida.split() if x.isdigit())


def backup_apps(ap, raiz: Path, progresso=None, cancelar=None, max_mb: int = 1024) -> dict[str, Any]:
    pacotes = sorted(set(RX_PKG.findall(ap.sh("pm list packages -3"))))
    pasta = raiz / "Apps (APK)"
    pasta.mkdir(parents=True, exist_ok=True)
    feitos, pulados, falhas = [], [], []
    for n, pkg in enumerate(pacotes, 1):
        if cancelar is not None and cancelar.is_set():
            break
        if progresso:
            progresso({"etapa": "apps", "descricao": "Guardando os apps (APK)", "detalhe": pkg, "atual": n - 1,
                       "total": len(pacotes), "estimativa_s": 3 * (len(pacotes) - n)})
        caminhos = [c[8:] for c in ap.sh(f"pm path {pkg}").splitlines() if c.startswith("package:")]
        if not caminhos:
            continue
        mb = _tamanho_remoto(ap, caminhos) / 1048576
        if mb > max_mb:
            pulados.append({"pacote": pkg, "mb": round(mb)})
            continue
        destino = pasta / pkg
        destino.mkdir(exist_ok=True)
        try:
            for c in caminhos:
                ap.adb("pull", c, str(destino / Path(c).name), timeout=900)
            feitos.append({"pacote": pkg, "mb": round(mb, 1), "arquivos": len(caminhos)})
        except AdbErro as e:
            falhas.append({"pacote": pkg, "erro": str(e)[:120]})
    (pasta / "apps.json").write_text(json.dumps({"apps": feitos, "grandes_demais": pulados}, indent=1),
                                     encoding="utf-8")
    return {"apps": len(feitos), "grandes_demais": pulados, "falhas": falhas}


def _vcf(linhas: str) -> tuple[str, int]:
    """'content query' de contatos -> vCard (nome, telefones, e-mails)."""
    pessoas: dict[str, dict[str, Any]] = {}
    for linha in linhas.splitlines():
        m = re.search(r"contact_id=(\d+), display_name=(.*?), mimetype=(\S+), data1=(.*)$", linha)
        if not m:
            continue
        cid, nome, tipo, valor = m.groups()
        p = pessoas.setdefault(cid, {"nome": nome.strip(), "tel": [], "email": []})
        valor = valor.strip()
        if valor in ("", "NULL"):
            continue
        if tipo.endswith("phone_v2"):
            p["tel"].append(valor)
        elif tipo.endswith("email_v2"):
            p["email"].append(valor)
    partes = []
    for p in pessoas.values():
        if not (p["tel"] or p["email"]):
            continue
        nome = p["nome"].replace("\\", "").replace(";", ",")
        v = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{nome}", f"N:{nome};;;;"]
        v += [f"TEL;TYPE=CELL:{t}" for t in dict.fromkeys(p["tel"])]
        v += [f"EMAIL:{e}" for e in dict.fromkeys(p["email"])]
        partes.append("\r\n".join([*v, "END:VCARD"]))
    return "\r\n".join(partes) + ("\r\n" if partes else ""), len(partes)


def backup_contatos(ap, raiz: Path) -> dict[str, Any]:
    saida = ap.sh("content query --uri content://com.android.contacts/data --projection "
                  "contact_id:display_name:mimetype:data1 2>&1", timeout=120, erro=True)
    if "Row:" not in saida:
        return {"contatos": 0, "obs": "o Android não deixou ler os contatos pelo cabo: eles ficam na conta Google "
                                      "(Configurações > Google > Backup)"}
    texto, n = _vcf(saida)
    (raiz / "contatos.vcf").write_text(texto, encoding="utf-8")
    return {"contatos": n}


def backups(pasta: Path | None = None) -> list[dict[str, Any]]:
    base = pasta or backup.pasta_padrao()
    res = []
    if base.is_dir():
        for d in sorted((x for x in base.iterdir() if x.is_dir()), key=lambda x: x.stat().st_mtime, reverse=True):
            mapa = d / "mapa_celular.json"
            apps = d / "Apps (APK)" / "apps.json"
            if not (mapa.exists() or apps.exists()):
                continue
            try:
                n_arq = len(json.loads(mapa.read_text(encoding="utf-8"))) if mapa.exists() else 0
                n_apps = len(json.loads(apps.read_text(encoding="utf-8"))["apps"]) if apps.exists() else 0
            except (OSError, ValueError, KeyError):
                n_arq = n_apps = 0
            res.append({"pasta": str(d), "nome": d.name, "arquivos": n_arq, "apps": n_apps,
                        "contatos": (d / "contatos.vcf").exists(), "data": d.stat().st_mtime})
    return res


def restaurar(ap, raiz: Path, arquivos: bool = True, apps: bool = True, contatos: bool = True, progresso=None,
              cancelar=None) -> dict[str, Any]:
    res: dict[str, Any] = {"arquivos": 0, "apps": 0, "falhas": []}
    if arquivos and (raiz / "mapa_celular.json").exists():
        mapa = json.loads((raiz / "mapa_celular.json").read_text(encoding="utf-8"))
        itens = [(raiz / rel, cel) for rel, cel in mapa.items() if backup_seguro(cel) and (raiz / rel).is_file()]
        for n, (local, cel) in enumerate(itens, 1):
            if cancelar is not None and cancelar.is_set():
                break
            if progresso and (n % 20 == 1 or n == len(itens)):
                progresso({"etapa": "restaurar", "descricao": "Devolvendo arquivos ao celular", "detalhe":
                           local.name, "atual": n - 1, "total": len(itens), "estimativa_s": None})
            try:
                ap.sh(f"mkdir -p {shlex.quote(cel.rsplit('/', 1)[0])}")
                ap.adb("push", str(local), cel, timeout=900)
                res["arquivos"] += 1
            except AdbErro as e:
                res["falhas"].append({"item": cel, "erro": str(e)[:120]})
        if res["arquivos"]:
            ap.sh("cmd media.scanner rescan /sdcard 2>/dev/null || true", erro=True)  # aparecer na galeria
    pasta_apps = raiz / "Apps (APK)"
    if apps and pasta_apps.is_dir():
        dirs = [d for d in sorted(pasta_apps.iterdir()) if d.is_dir() and list(d.glob("*.apk"))]
        for n, d in enumerate(dirs, 1):
            if cancelar is not None and cancelar.is_set():
                break
            try:
                exigir_pacote(d.name)
            except ValueError:
                continue
            if progresso:
                progresso({"etapa": "restaurar", "descricao": "Reinstalando os apps", "detalhe": d.name,
                           "atual": n - 1, "total": len(dirs), "estimativa_s": 6 * (len(dirs) - n)})
            apks = [str(a) for a in sorted(d.glob("*.apk"))]
            try:
                out = ap.adb("install-multiple", "-r", *apks, timeout=900, erro=True) if len(apks) > 1 else \
                    ap.adb("install", "-r", apks[0], timeout=900, erro=True)
                if "Success" in out:
                    res["apps"] += 1
                else:
                    res["falhas"].append({"item": d.name, "erro": (out.strip().splitlines() or ["?"])[-1][:120]})
            except AdbErro as e:
                res["falhas"].append({"item": d.name, "erro": str(e)[:120]})
    vcf = raiz / "contatos.vcf"
    if contatos and vcf.exists():
        alvo = "/sdcard/Download/contatos-celscan.vcf"
        try:
            ap.adb("push", str(vcf), alvo, timeout=120)
            res["contatos"] = alvo
            ap.sh(f"am start -a android.intent.action.VIEW -t text/x-vcard -d file://{alvo}", erro=True)
            res["obs_contatos"] = ("O arquivo de contatos está em Download/contatos-celscan.vcf. Se a importação não "
                                   "abriu sozinha, abra o app Contatos > Importar > escolha esse arquivo.")
        except AdbErro as e:
            res["falhas"].append({"item": "contatos", "erro": str(e)[:120]})
    return res


def backup_seguro(caminho: str) -> bool:
    c = caminho or ""
    return c.startswith(("/sdcard/", "/storage/emulated/0/")) and ".." not in c.split("/") and "\n" not in c
