"""Caixa-preta: grava o que o Android registrou enquanto a pessoa reproduz um travamento e explica em português.

Fluxo: começar() limpa os registros e anota a hora; a pessoa faz travar (ex.: anime em tela cheia + volume);
terminar() lê os registros de falha do próprio Android (dropbox: crash, ANR, watchdog, tombstone), o logcat
filtrado (memória, vídeo, GPU, calor, tela) e o estado na hora, e devolve um veredito + relatório em texto.
Nada é alterado no celular.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from celscan import config

_INICIO: dict[str, float] = {}

# tipos do "dropbox" do Android (dumpsys dropbox) que importam
_DROPBOX = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (data_app_crash|system_app_crash|system_server_crash|"
                      r"data_app_anr|system_app_anr|system_server_anr|system_server_watchdog|SYSTEM_TOMBSTONE|"
                      r"system_server_native_crash|SYSTEM_RESTART|data_app_native_crash|system_app_native_crash)"
                      r"\b.*$", re.M)
_LOG_FILTRO = (r"FATAL EXCEPTION|ANR in|Watchdog|WATCHDOG|lowmemorykiller|lmkd|Kill '|Killing |OutOfMemory|"
               r"CodecException|MediaCodec.*(error|Error|fail)|C2.*(error|fail)|OMX.*(error|fail)|"
               r"kgsl|mali|GPU fault|gpu.*(hang|fault)|SurfaceFlinger.*(timeout|hang|error)|HWC.*error|"
               r"thermal|Thermal|throttl|setActiveMode|RefreshRate|refresh rate|"
               r"am_crash|am_anr|am_proc_died|am_low_memory|system_server.*restart|Zygote.*died|zygote.*died")


def _limpo(texto: str, limite: int = 400) -> list[str]:
    linhas = [x.rstrip() for x in texto.splitlines() if x.strip()]
    return linhas[-limite:]


def comecar(ap) -> dict[str, Any]:
    ap.sh("logcat -c 2>/dev/null; logcat -b crash -c 2>/dev/null; logcat -b events -c 2>/dev/null")
    agora = ap.sh("date +%s").strip()
    _INICIO[getattr(ap, "serial", "?")] = float(agora) if agora.isdigit() else time.time()
    return {"gravando": True}


def gravando(serial: str) -> bool:
    return serial in _INICIO


def terminar(ap) -> dict[str, Any]:
    serial = getattr(ap, "serial", "?")
    inicio = _INICIO.pop(serial, None)
    if inicio is None:
        raise ValueError("A gravação não foi iniciada")
    desde = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(inicio - 5))
    r = ap.script(f"""sec(){{ echo "@@SEC $1"; }}
sec dropbox; dumpsys dropbox 2>/dev/null | tail -n 200
sec crash; logcat -d -b crash 2>/dev/null | tail -n 300
sec log; logcat -d -b main,system,events -v time 2>/dev/null | grep -E "{_LOG_FILTRO}" | tail -n 400
sec memoria; cat /proc/meminfo | head -n 6
sec termico; dumpsys thermalservice 2>/dev/null | grep -iE "Thermal Status|mStatus|Temperature\\{{" | head -n 12
sec tela; dumpsys display 2>/dev/null | grep -iE "mActiveModeId|renderFrameRate|mActiveSfDisplayMode|fps=" | head
sec uptime; cat /proc/uptime
sec foco; dumpsys window 2>/dev/null | grep -m1 mCurrentFocus
""")
    eventos = [(m.group(1), m.group(2)) for m in _DROPBOX.finditer(r.get("dropbox", "")) if m.group(1) >= desde]
    crash, log = r.get("crash", ""), r.get("log", "")
    try:
        uptime = float((r.get("uptime") or "0").split()[0])
    except ValueError:
        uptime = 0.0
    reiniciou = uptime and uptime < time.time() - inicio + 5  # o celular inteiro ligou de novo no meio da gravação
    causas = analisar(eventos, crash, log, r.get("termico", ""), r.get("memoria", ""), bool(reiniciou))
    texto = _relatorio(inicio, eventos, crash, log, r, causas)
    pasta = Path(config.DIR) / "caixa_preta"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"caixa_preta_{serial}_{time.strftime('%Y%m%d_%H%M%S')}.txt"
    arquivo.write_text(texto, encoding="utf-8")
    return {"causas": causas, "eventos": [{"hora": h, "tipo": t} for h, t in eventos], "arquivo": str(arquivo),
            "segundos": round(time.time() - inicio)}


def analisar(eventos, crash: str, log: str, termico: str, memoria: str, reiniciou: bool) -> list[dict[str, str]]:
    """Veredito em português, do mais grave para o menos grave. Cada causa traz o que fazer."""
    tipos = {t for _, t in eventos}
    tudo = crash + "\n" + log
    causas: list[dict[str, str]] = []

    def causa(id_, titulo, explicacao, fazer):
        causas.append({"id": id_, "titulo": titulo, "explicacao": explicacao, "fazer": fazer})

    if reiniciou or tipos & {"system_server_watchdog", "system_server_crash", "system_server_native_crash",
                             "SYSTEM_RESTART"} or re.search(r"Zygote.*died|zygote.*died", tudo):
        causa("sistema_caiu", "O sistema inteiro caiu e reiniciou",
              "É por isso que o celular volta para a tela de bloqueio: o núcleo do Android travou e se "
              "reiniciou sozinho.",
              "Veja as outras causas abaixo: elas dizem o que derrubou o sistema.")
    if re.search(r"kgsl|mali|GPU fault|gpu.*(hang|fault)|SurfaceFlinger.*(timeout|hang)|HWC.*error", tudo, re.I):
        causa("gpu", "A placa de vídeo travou",
              "O desenho da tela (GPU) parou de responder. Em tela cheia o vídeo e o painel de volume são "
              "desenhados juntos; se a GPU engasga, tudo congela.",
              "Use o Modo Lite (tela Full HD, sem desfoque). Desligue 'Melhorias de vídeo'/'Super resolução' "
              "nas configurações de Tela e a 'Caixa de ferramentas de vídeo' do Xiaomi.")
    if re.search(r"CodecException|MediaCodec.*(error|Error|fail)|C2.*(error|fail)|OMX.*(error|fail)", tudo):
        causa("decodificador", "O decodificador de vídeo deu erro",
              "O chip que abre o vídeo falhou na troca de tamanho (janela → tela cheia).",
              "No app, baixe a qualidade para 720p e teste de novo. Se parar de travar, era isso.")
    mortes = len(re.findall(r"lowmemorykiller|lmkd.*kill|Kill '|am_low_memory", tudo))
    if mortes >= 5 or re.search(r"OutOfMemory", tudo):
        causa("memoria", "Faltou memória",
              f"O Android precisou fechar {mortes} app(s) à força durante o travamento.",
              "Use o Modo Ultra (só os apps usados rodam escondidos) e feche jogos antes de ver vídeo.")
    m = re.search(r"Thermal Status:\s*(\d)", termico) or re.search(r"mStatus=(\d)", termico)
    if (m and int(m.group(1)) >= 2) or re.search(r"throttl", log, re.I):
        causa("calor", "O celular esquentou e segurou o processador",
              "Com calor o Android reduz a velocidade, e o vídeo em tela cheia é o primeiro a engasgar.",
              "Tire a capinha enquanto assiste e não assista carregando.")
    if re.search(r"setActiveMode|RefreshRate|refresh rate", log) and len(re.findall(r"setActiveMode", log)) >= 4:
        causa("hz", "A tela fica trocando de taxa (Hz)",
              "Ao abrir a tela cheia ou o volume, a tela troca entre 60 e 120 Hz várias vezes; cada troca é um "
              "tranco.",
              "Aplique 'Tela sempre fluida' (Deixar rápido) ou fixe 60 Hz nas configurações de Tela.")
    app = re.search(r"FATAL EXCEPTION.*?\n.*?Process: ([\w.]+)", crash, re.S)
    if app or tipos & {"data_app_crash", "data_app_native_crash"}:
        nome = app.group(1) if app else "o app"
        causa("app_fechou", f"{nome} fechou com erro",
              "O app quebrou sozinho (não foi o sistema que fechou).",
              "Limpe o cache do app e atualize pela Play Store; se continuar, reinstale.")
    if tipos & {"data_app_anr", "system_app_anr", "system_server_anr"} or "ANR in" in tudo:
        causa("anr", "Um app parou de responder",
              "O Android mostrou (ou ia mostrar) 'o app não está respondendo'.",
              "Veja no relatório qual app foi; normalmente é o que estava aberto.")
    if not causas:
        causa("nada", "Nada foi registrado",
              "O Android não anotou erro nesse período. Ou o travamento não aconteceu durante a gravação, "
              "ou é só lentidão (sem erro).",
              "Grave de novo e faça travar enquanto grava. Se for só lentidão, use o Modo Lite.")
    return causas


def _relatorio(inicio, eventos, crash, log, r, causas) -> str:
    partes = [f"CelScan — Caixa-preta ({time.strftime('%d/%m/%Y %H:%M', time.localtime(inicio))})", ""]
    for c in causas:
        partes += [f"* {c['titulo']}", f"  {c['explicacao']}", f"  O que fazer: {c['fazer']}", ""]
    partes += ["== Registros de falha do Android (dropbox)"] + [f"{h} {t}" for h, t in eventos]
    partes += ["", "== Crash", *_limpo(crash), "", "== Log filtrado", *_limpo(log)]
    for k in ("memoria", "termico", "tela", "foco"):
        partes += ["", f"== {k}", *_limpo(r.get(k, ""), 40)]
    return "\n".join(partes) + "\n"
