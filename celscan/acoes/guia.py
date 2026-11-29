"""Primeiro uso guiado: confere AO VIVO se o celular está pronto para o CelScan mexer de verdade.

No Xiaomi a maioria dos "otimizei e não mudou nada" vem de uma chave desligada nas Opções do desenvolvedor.
Cada item é testado no aparelho (não é só um texto de ajuda) e traz o caminho exato para ligar.
"""

from __future__ import annotations

import re
from typing import Any

TESTE = r"""
sec(){ echo "@@SEC $1"; }
sec marca; getprop ro.product.manufacturer
sec escrita; settings put global celscan_teste 7 2>&1; settings get global celscan_teste
settings delete global celscan_teste >/dev/null 2>&1
sec appops; appops get com.android.shell RUN_ANY_IN_BACKGROUND 2>&1 | head -n 2
sec bateria; dumpsys battery | grep -E '^ +level:'
sec df; df /data 2>/dev/null | tail -n 1
sec stay; settings get global stay_on_while_plugged_in
sec fim
"""


def montar(s: dict[str, str]) -> dict[str, Any]:
    marca = (s.get("marca") or "").strip().lower()
    xiaomi = any(m in marca for m in ("xiaomi", "redmi", "poco"))
    itens: list[dict[str, Any]] = [{"id": "conectado", "titulo": "Celular conectado e autorizado", "ok": True,
                                    "como": ""}]
    linhas = [x.strip() for x in (s.get("escrita") or "").splitlines() if x.strip()]
    escrita = bool(linhas) and linhas[-1] == "7"
    itens.append({
        "id": "escrita", "ok": escrita,
        "titulo": "Depuração USB (Configurações de segurança)" if xiaomi else "Permissão para mudar configurações",
        "como": ("Configurações > Configurações adicionais > Opções do desenvolvedor > ative 'Depuração USB "
                 "(Configurações de segurança)'. Pede a conta Mi logada e chip no celular. Sem isso o Xiaomi "
                 "recusa os ajustes em silêncio.") if xiaomi else
                "Desconecte e conecte o cabo e aceite 'Permitir depuração USB' no celular."})
    ap_ok = "securityexception" not in (s.get("appops") or "").lower()
    itens.append({"id": "appops", "titulo": "Controle de apps em segundo plano liberado", "ok": ap_ok,
                  "como": "Mesma chave acima (Configurações de segurança) no Xiaomi; nos outros, reconecte o cabo."})
    m = re.search(r"level:\s*(\d+)", s.get("bateria") or "")
    nivel = int(m.group(1)) if m else None
    itens.append({"id": "bateria", "titulo": f"Bateria acima de 20%{f' (agora {nivel}%)' if nivel is not None else ''}",
                  "ok": nivel is None or nivel >= 20,
                  "como": "Carregue um pouco antes: a compilação dos apps gasta bateria e o Android recusa abaixo "
                          "de ~15%."})
    p = (s.get("df") or "").split()
    livre_gb = round(int(p[3]) / 1048576, 1) if len(p) >= 4 and p[3].isdigit() else None
    itens.append({"id": "espaco", "titulo": "Pelo menos 2 GB livres" + (f" (agora {livre_gb} GB)" if livre_gb else ""),
                  "ok": livre_gb is None or livre_gb >= 2,
                  "como": "Libere espaço na aba Bateria e espaço: compilar os apps precisa de espaço temporário."})
    if xiaomi:
        itens.append({"id": "instalar_usb", "titulo": "Instalar via USB (só para o CelScan Agente)", "ok": None,
                      "como": "Opções do desenvolvedor > 'Instalar via USB'. Opcional: deixa a verificação de vírus "
                              "mostrar nome e ícone de todos os apps mais rápido. Não dá para conferir sem instalar."})
    obrigatorios = [i for i in itens if i["ok"] is not None]
    return {"marca": marca, "xiaomi": xiaomi, "itens": itens, "pronto": all(i["ok"] for i in obrigatorios),
            "faltando": sum(1 for i in obrigatorios if not i["ok"])}


def conferir(ap) -> dict[str, Any]:
    return montar(ap.script(TESTE, timeout=60))
