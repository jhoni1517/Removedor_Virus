"""Alerta de golpe: procura links de phishing e falso Pix nas notificações e SMS que chegaram no celular.

Lê as notificações recentes (dumpsys notification --noredact) e, quando o Android deixa, a caixa de SMS. Cada
mensagem com link ou com "isca" de golpe é avaliada por sinais objetivos:
- link encurtado ou de site gratuito (bit.ly, encurtadores, *.vercel.app...), IP no lugar de site;
- domínio que imita banco/loja (caixa-seguranca.com, nubank-app.xyz...) sem ser o oficial;
- domínio da lista de ameaças (IOC) usada na verificação de vírus;
- isca: "conta bloqueada", "atualize seus dados", "Pix devolvido", "taxa", "código"...
"""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import urlparse

RX_URL = re.compile(r"(?:https?://|www\.)[^\s\"'<>)]+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|xyz|top|online|"
                    r"site|info|link|live|click|app|me|io|br|com\.br|shop|vip|cc|ly|gl|co)(?:/[^\s\"'<>)]*)?", re.I)
ENCURTADORES = {"bit.ly", "tinyurl.com", "cutt.ly", "t.co", "is.gd", "rb.gy", "encurtador.com.br", "shorturl.at",
                "tiny.cc", "s.id", "goo.gl", "ow.ly", "abre.ai", "encr.pw", "l1nk.dev", "linktr.ee"}
GRATUITOS = ("vercel.app", "netlify.app", "github.io", "000webhostapp.com", "web.app", "firebaseapp.com",
             "glitch.me", "herokuapp.com", "pages.dev", "workers.dev", "ngrok.io", "blogspot.com", "wixsite.com",
             "weebly.com", "sites.google.com")
MARCAS = {"caixa": "caixa.gov.br", "nubank": "nubank.com.br", "itau": "itau.com.br", "bradesco": "bradesco.com.br",
          "santander": "santander.com.br", "bancodobrasil": "bb.com.br", "inter": "bancointer.com.br",
          "mercadopago": "mercadopago.com.br", "mercadolivre": "mercadolivre.com.br", "picpay": "picpay.com",
          "correios": "correios.com.br", "receitafederal": "gov.br", "detran": "gov.br", "serasa": "serasa.com.br",
          "whatsapp": "whatsapp.com", "netflix": "netflix.com", "shopee": "shopee.com.br",
          "magalu": "magazineluiza.com.br",
          "inss": "gov.br", "c6bank": "c6bank.com.br", "pagbank": "pagbank.com.br"}
SUFIXOS_BARATOS = {"xyz", "top", "online", "site", "info", "click", "shop", "vip", "cc", "live", "link", "icu",
                   "buzz", "rest", "monster", "sbs", "cfd"}
ISCAS = re.compile(r"conta (?:foi )?(?:bloquead|suspens)|atualiz\w* (?:seus )?dados|regulariz|pix (?:devolvid|"
                   r"estornad|pendente)|taxa de (?:entrega|libera)|encomenda (?:retida|taxad)|cpf (?:irregular|"
                   r"bloquead|cancelad)|valor a receber|resgat|premi|sorte|seu c[oó]digo|token|acesse (?:agora|o link)"
                   r"|evite (?:o )?bloqueio|ultim[oa] aviso|multa|d[eé]bito pendente|limite (?:liberado|aprovado)|"
                   r"clique|toque no link", re.I)


def _host(url: str) -> str:
    u = url if "://" in url else "http://" + url
    return (urlparse(u).hostname or "").lower().strip(".")


def _oficial(host: str, dominio: str) -> bool:
    return host == dominio or host.endswith("." + dominio)


def avaliar(texto: str, origem: str = "", iocs: Any = None) -> dict[str, Any] | None:
    """Uma mensagem: devolve o alerta (com motivos e nota 0–100) ou None se não tem nada suspeito."""
    motivos: list[str] = []
    pontos = 0
    links = []
    for url in RX_URL.findall(texto or ""):
        h = _host(url)
        if not h or "." not in h:
            continue
        links.append(h)
        if h in ENCURTADORES:
            motivos.append(f"link encurtado ({h}) esconde o site de verdade")
            pontos += 30
        if h.endswith(GRATUITOS):
            motivos.append(f"site gratuito ({h}): banco e loja de verdade não usam")
            pontos += 35
        if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", h):
            motivos.append("link aponta para um número (IP) em vez de site")
            pontos += 40
        partes = [t for t in re.split(r"[.-]", h) if t]
        for marca, oficial in MARCAS.items():
            imita = marca in partes or (len(marca) >= 5 and any(t.startswith(marca) for t in partes))
            if imita and not _oficial(h, oficial):
                motivos.append(f"imita '{marca}' mas o site não é o oficial ({oficial})")
                pontos += 35
                break
        if h.rsplit(".", 1)[-1] in SUFIXOS_BARATOS:
            motivos.append(f"terminação barata e muito usada em golpe (.{h.rsplit('.', 1)[-1]})")
            pontos += 20
        if iocs is not None and getattr(iocs, "checar_dominio", None):
            ameaca = iocs.checar_dominio(h)
            if ameaca:
                motivos.append(f"domínio na lista de ameaças ({ameaca})")
                pontos += 70
    isca = ISCAS.search(texto or "")
    if isca and (links or "pix" in (texto or "").lower()):
        motivos.append(f"isca de golpe: \"{isca.group(0)}\"")
        pontos += 25 if links else 15
    if pontos < 30:
        return None
    return {"origem": origem, "texto": (texto or "")[:300], "links": links[:5], "motivos": motivos,
            "nota": min(100, pontos), "nivel": "ALTO" if pontos >= 60 else "MÉDIO"}


def _notificacoes(texto: str) -> list[tuple[str, str]]:
    """(app, texto) de cada notificação: junta android.title/text/bigText."""
    res = []
    pkg, partes = None, []
    for linha in texto.splitlines():
        m = re.search(r"NotificationRecord\(.*?pkg=([\w.]+)", linha)
        if m:
            if pkg and partes:
                res.append((pkg, " ".join(partes)))
            pkg, partes = m.group(1), []
            continue
        m = re.search(r"android\.(?:title|text|bigText|subText|summaryText)=(?:String|SpannableString)?\s*"
                      r"\((.*)\)\s*$", linha)
        if m and pkg:
            partes.append(m.group(1))
    if pkg and partes:
        res.append((pkg, " ".join(partes)))
    return res


def _sms(texto: str) -> list[tuple[str, str]]:
    res = []
    for linha in texto.splitlines():
        m = re.search(r"address=([^,]*), body=(.*?), date=", linha)
        if m:
            res.append((f"SMS de {m.group(1).strip()}", m.group(2)))
    return res


def verificar(ap, iocs: Any = None) -> dict[str, Any]:
    notif = ap.sh("dumpsys notification --noredact 2>/dev/null | grep -E 'NotificationRecord|android\\.(title|text|"
                  "bigText|subText|summaryText)='", timeout=60, erro=True)
    sms_txt = ap.sh("content query --uri content://sms/inbox --projection address:body:date --sort 'date DESC' "
                    "2>&1 | head -n 300", timeout=60, erro=True)
    sms_ok = "Row:" in sms_txt
    mensagens = [(f"notificação de {p}", t) for p, t in _notificacoes(notif)] + (_sms(sms_txt) if sms_ok else [])
    alertas, vistos = [], set()
    for origem, texto in mensagens:
        chave = texto.strip()[:120]
        if chave in vistos:
            continue
        vistos.add(chave)
        a = avaliar(texto, origem, iocs)
        if a:
            alertas.append(a)
    alertas.sort(key=lambda a: -a["nota"])
    return {"alertas": alertas, "lidas": len(vistos), "sms_disponivel": sms_ok, "quando": time.time(),
            "obs": None if sms_ok else "Este Android não deixa ler os SMS pelo cabo: foram conferidas só as "
                                       "notificações (onde o SMS também aparece quando chega)."}
