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
    apps = [{"pacote": p, "ativo": True} for p in ("com.miui.msa.global", "com.miui.notes", "com.miui.weather2")]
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
