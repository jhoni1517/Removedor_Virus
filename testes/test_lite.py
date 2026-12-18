"""Modo Lite: resolução Full HD reversível, faxina forte e apps pesados sem rodar escondidos."""
import re

from celscan.acoes import destravar, faxina, quarentena, turbo


class Tela:
    serial = "LITE"

    def __init__(self, tam="1220x2712", dens="440"):
        self.tam, self.dens, self.forc_tam, self.forc_dens = tam, dens, None, None

    def sh(self, cmd, timeout=120, erro=False):
        if cmd == "wm size":
            return f"Physical size: {self.tam}" + (f"\nOverride size: {self.forc_tam}" if self.forc_tam else "")
        if cmd == "wm density":
            extra = f"\nOverride density: {self.forc_dens}" if self.forc_dens else ""
            return f"Physical density: {self.dens}" + extra
        m = re.match(r"wm (size|density) (\S+)", cmd)
        if m:
            v = None if m[2] == "reset" else m[2]
            setattr(self, "forc_tam" if m[1] == "size" else "forc_dens", v)
        return ""


def test_resolucao_fhd_e_desfazer():
    ap = Tela()
    r = turbo.resolucao_fhd(ap)
    assert r["ok"] and ap.forc_tam == "1080x2400" and ap.forc_dens == "389"
    quarentena.restaurar(ap, r["desfazer_id"])
    assert ap.forc_tam is None and ap.forc_dens is None


def test_resolucao_ja_full_hd():
    ap = Tela("1080x2400", "400")
    assert turbo.resolucao_fhd(ap)["ok"] and ap.forc_tam is None


def test_lite_nao_tira_o_que_guarda_dados(monkeypatch):
    nomes = ("com.miui.msa.global", "com.miui.notes", "com.miui.weather2")
    apps = [{"pacote": p, "ativo": True, "grupo": "x"} for p in nomes]
    monkeypatch.setattr(faxina, "apps_da_marca", lambda ap: {"apps": apps})
    assert faxina.alvos_lite(None) == ["com.miui.msa.global", "com.miui.weather2"]


class Pesados:
    serial = "PES"

    def __init__(self):
        self.ops = {}

    def sh(self, cmd, timeout=120, erro=False):
        if cmd == "pm list packages -e":
            return "package:com.instagram.android\npackage:com.whatsapp"
        m = re.match(r"appops set (\S+) RUN_ANY_IN_BACKGROUND (\w+)", cmd)
        if m:
            self.ops[m[1]] = m[2]
            return ""
        m = re.match(r"appops get (\S+) RUN_ANY_IN_BACKGROUND", cmd)
        if m:
            return f"RUN_ANY_IN_BACKGROUND: {self.ops.get(m[1], 'allow')}"
        if cmd.startswith("am get-standby-bucket"):
            return "10"
        return ""


def test_domar_pesados_so_redes_e_lojas():
    ap = Pesados()
    r = destravar.domar_pesados(ap)
    assert r["domados"] == ["Instagram"] and "com.whatsapp" not in ap.ops and r["desfazer_id"]


def test_resolucao_hd():
    ap = Tela()
    assert turbo.resolucao_fhd(ap, 720)["ok"] and ap.forc_tam == "720x1600"


def test_ultra_nao_segura_mensagens_nem_banco(monkeypatch):
    monkeypatch.setattr(turbo, "esquecidos", lambda ap, dias: [{"pacote": p} for p in (
        "com.whatsapp", "com.nu.production", "br.com.itau", "com.jogo.qualquer", "com.google.android.deskclock")])
    pegos = []
    monkeypatch.setattr(turbo, "segundo_plano", lambda ap, ps: pegos.extend(ps) or
                        {"apps": [{"pacote": p, "ok": True} for p in ps], "desfazer_id": "x"})
    monkeypatch.setattr(turbo, "dormir", lambda ap, ps, nivel: {"apps": [], "desfazer_id": None})
    turbo.so_usados(None)
    assert pegos == ["com.jogo.qualquer"]


def test_lite_sem_ultra_nao_tira_app_google(monkeypatch):
    apps = [{"pacote": "com.google.android.googlequicksearchbox", "ativo": True, "grupo": "ultra"},
            {"pacote": "com.miui.msa.global", "ativo": True, "grupo": "anuncios"}]
    monkeypatch.setattr(faxina, "apps_da_marca", lambda ap: {"apps": apps})
    assert faxina.alvos_lite(None) == ["com.miui.msa.global"]
    assert len(faxina.alvos_lite(None, ultra=True)) == 2


def test_pular_interrompe_comando_longo():
    import threading
    import time

    class Lento:
        serial = "L"
        abortado = False

        def sh(self, cmd, timeout=120, erro=False):
            if cmd.startswith("cmd package cancel"):
                Lento.abortado = True
                return ""
            time.sleep(5)
            return "ok"

    ev = threading.Event()
    threading.Timer(0.3, ev.set).start()
    t0 = time.time()
    r = turbo.manutencao.__wrapped__ if hasattr(turbo.manutencao, "__wrapped__") else None
    saida = turbo.rodar_interrompivel(Lento(), "cmd package bg-dexopt-job", 60, ev, turbo.ABORTAR["dexopt"])
    assert saida is None and Lento.abortado and time.time() - t0 < 2 and r is None
