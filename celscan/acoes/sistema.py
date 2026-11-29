"""Apps do sistema sem limite de lista: tirar qualquer app de fábrica e "neutralizar" o que o Android não deixa tirar.

Escada, do mais leve ao mais forte, sempre conferindo no celular e com desfazer no Histórico:
1. desativar (pm disable-user) -> 2. remover só para o usuário (pm uninstall -k --user 0)
3. NEUTRALIZAR, quando a marca protege o app e as duas recusam: o app continua instalado, mas
   - para agora e não roda em segundo plano (appops RUN_ANY_IN_BACKGROUND ignore + balde "restrito");
   - não manda notificação nem propaganda (POST_NOTIFICATION ignore) e não desenha por cima (SYSTEM_ALERT_WINDOW);
   - não segura o celular acordado (WAKE_LOCK ignore);
   - não usa internet em segundo plano (netpolicy restrict-background-blacklist);
   - opcional "pausar": pm suspend — o ícone fica cinza e o app não abre.

Nunca toca nos ESSENCIAIS (tela inicial, telefone, configurações...). Os que a lista pública UAD marca como
"Unsafe" só saem com confirmação explícita.
"""

from __future__ import annotations

import re
from typing import Any

from celscan.acoes import otimizacao, quarentena
from celscan.core.seguranca import essencial, exigir_pacote

OPS = (("RUN_ANY_IN_BACKGROUND", "ignore"), ("POST_NOTIFICATION", "ignore"), ("WAKE_LOCK", "ignore"),
       ("SYSTEM_ALERT_WINDOW", "deny"))
RX_PKG = re.compile(r"^package:([\w.]+)", re.M)


def neutralizados(ap, pacotes: list[str] | set[str]) -> set[str]:
    """Quais destes apps (ativos) já estão neutralizados: proibidos de rodar em segundo plano. Uma chamada só."""
    lista = [p for p in sorted(pacotes) if re.fullmatch(r"[\w.]+", p)]
    if not lista:
        return set()
    saida = ap.sh("for p in " + " ".join(lista) + "; do echo \"@@$p $(appops get $p RUN_ANY_IN_BACKGROUND)\"; done",
                  timeout=180, erro=True)
    return {m.group(1) for m in re.finditer(r"^@@([\w.]+) .*RUN_ANY_IN_BACKGROUND:\s*ignore", saida, re.M)}


def _pacotes(ap, flags: str) -> set[str]:
    return set(RX_PKG.findall(ap.sh(f"pm list packages {flags}")))


def listar(ap) -> dict[str, Any]:
    """Todos os apps de fábrica, com o estado de cada um e o risco segundo a lista UAD."""
    from celscan.acoes import faxina

    todos = _pacotes(ap, "-s -u")
    ativos = _pacotes(ap, "-s -e")
    desativados = _pacotes(ap, "-s -d")
    instalados = _pacotes(ap, "-s")
    uad = otimizacao.lista_uad()
    neutros = neutralizados(ap, ativos - {p for p in ativos if essencial(p)})
    nomes = {a.pacote: a.nome for lista in faxina.LISTAS.values() for a in lista}
    risco = {"Recommended": "seguro", "Advanced": "avancado", "Expert": "especialista", "Unsafe": "perigoso"}
    res = []
    for pkg in sorted(todos):
        e = uad.get(pkg) or {}
        estado = ("neutralizado" if pkg in neutros else "ativo" if pkg in ativos else "desativado"
                  if pkg in desativados else "removido" if pkg not in instalados else "ativo")
        res.append({"pacote": pkg, "nome": nomes.get(pkg), "estado": estado,
                    "essencial": essencial(pkg), "risco": "essencial" if essencial(pkg) else
                    risco.get(e.get("removal", ""), "desconhecido"),
                    "descricao": (e.get("description") or "").strip().split("\n")[0][:140]})
    return {"apps": res, "total": len(res), "ativos": sum(1 for a in res if a["estado"] == "ativo")}


def _uid(ap, pkg: str) -> str | None:
    m = re.search(rf"package:{re.escape(pkg)} uid:(\d+)", ap.sh(f"pm list packages -U {pkg}"))
    return m.group(1) if m else None


def neutralizar(ap, pkg: str, pausar: bool = False) -> dict[str, Any]:
    """O app fica, mas sem poder nenhum. Tudo conferido e reversível."""
    from celscan.acoes import turbo

    desfazer: list[dict[str, Any]] = []
    planos = []
    for op, alvo in OPS:
        m = re.search(rf"{op}:\s*(\w+)", ap.sh(f"appops get {pkg} {op}"))
        anterior = m.group(1) if m else "default"
        if anterior != alvo:
            desfazer.append({"tipo": "appops", "pacote": pkg, "op": op, "anterior": anterior})
            planos.append((op, alvo))
    balde = turbo.balde(ap, pkg)
    if balde and balde != "restricted":
        desfazer.append({"tipo": "cmd", "desfazer": f"am set-standby-bucket {pkg} {balde}",
                         "descricao": f"{pkg} de volta ao balde '{balde}'"})
    uid = _uid(ap, pkg)
    if uid:
        desfazer.append({"tipo": "cmd", "desfazer": f"cmd netpolicy remove restrict-background-blacklist {uid}",
                         "descricao": f"{pkg} volta a usar internet em segundo plano"})
    if pausar:
        desfazer.append({"tipo": "cmd", "desfazer": f"pm unsuspend --user 0 {pkg}", "descricao": f"{pkg} despausado"})
    pasta = quarentena.criar_ajuste(ap, f"neutralizar-{pkg}", f"Neutralizar {pkg}", desfazer) if desfazer else None

    ap.sh(f"am force-stop {pkg}")
    feitos, falhas = ["parado agora"], []
    for op, alvo in planos:
        ap.sh(f"appops set {pkg} {op} {alvo}", erro=True)
    for op, alvo in OPS:
        ok = re.search(rf"{op}:\s*{alvo}", ap.sh(f"appops get {pkg} {op}"))
        (feitos if ok else falhas).append({"RUN_ANY_IN_BACKGROUND": "sem rodar escondido",
                                           "POST_NOTIFICATION": "sem notificação/propaganda",
                                           "WAKE_LOCK": "sem segurar o celular acordado",
                                           "SYSTEM_ALERT_WINDOW": "sem desenhar por cima"}[op])
    if balde:
        if balde != "restricted":
            ap.sh(f"am set-standby-bucket {pkg} restricted", erro=True)
        (feitos if turbo.balde(ap, pkg) == "restricted" else falhas).append("marcado como pouco usado (roda o mínimo)")
    if uid:
        ap.sh(f"cmd netpolicy add restrict-background-blacklist {uid}", erro=True)
        lista = ap.sh("cmd netpolicy list restrict-background-blacklist", erro=True)
        (feitos if uid in lista.split() or uid in lista else falhas).append("sem internet em segundo plano")
    if pausar:
        out = ap.sh(f"pm suspend --user 0 {pkg}", erro=True)
        (feitos if "true" in out.lower() or "suspended" in out.lower() else falhas).append("pausado (ícone cinza)")
    return {"pacote": pkg, "feitos": feitos, "falhas": falhas, "desfazer_id": pasta.name if pasta else None,
            "ok": len(feitos) > 1}


def tirar(ap, pkg: str, forte: bool = True, pausar: bool = False, perigoso_ok: bool = False) -> dict[str, Any]:
    """Escada completa para um app de fábrica. Devolve o resultado REAL conferido no celular."""
    exigir_pacote(pkg)
    if essencial(pkg):
        return {"pacote": pkg, "resultado": "protegido", "ok": False,
                "detalhe": "app essencial do Android: o CelScan nunca tira (o celular pode parar de funcionar)"}
    risco = (otimizacao.lista_uad().get(pkg) or {}).get("removal")
    if risco == "Unsafe" and not perigoso_ok:
        return {"pacote": pkg, "resultado": "precisa_confirmar", "ok": False,
                "detalhe": "a lista UAD marca como perigoso: confirme para tirar mesmo assim"}
    ok, motivo = otimizacao.desativar_detalhado(ap, pkg)
    if ok:
        return {"pacote": pkg, "resultado": "removido" if "removido" in motivo else "desativado", "ok": True,
                "detalhe": motivo}
    if not forte:
        return {"pacote": pkg, "resultado": "falhou", "ok": False, "detalhe": motivo}
    n = neutralizar(ap, pkg, pausar=pausar)
    return {"pacote": pkg, "resultado": "neutralizado" if n["ok"] else "falhou", "ok": n["ok"],
            "detalhe": (f"o Android não deixou tirar ({motivo}); neutralizado: " + ", ".join(n["feitos"])
                        + (f". Não aceitou: {', '.join(n['falhas'])}" if n["falhas"] else "")),
            "desfazer_id": n["desfazer_id"]}


def devolver(ap, pkg: str) -> dict[str, Any]:
    """Traz de volta: reativa/reinstala para o usuário e desfaz a neutralização (poderes de volta ao padrão)."""
    from celscan.acoes import faxina

    exigir_pacote(pkg)
    ap.sh(f"pm unsuspend --user 0 {pkg}", erro=True)
    for op, _ in OPS:
        ap.sh(f"appops set {pkg} {op} default", erro=True)
    ap.sh(f"am set-standby-bucket {pkg} active", erro=True)
    uid = _uid(ap, pkg)
    if uid:
        ap.sh(f"cmd netpolicy remove restrict-background-blacklist {uid}", erro=True)
    return faxina.devolver(ap, pkg)
