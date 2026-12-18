"""Backup completo para formatar e devolução no celular limpo."""
import json

from celscan.acoes import formatar


def test_vcf_dos_contatos():
    saida = ("Row: 0 contact_id=1, display_name=Ana Souza, mimetype=vnd.android.cursor.item/phone_v2, "
             "data1=+55 41 99999-0000\n"
             "Row: 1 contact_id=1, display_name=Ana Souza, mimetype=vnd.android.cursor.item/email_v2, data1=ana@x.com\n"
             "Row: 2 contact_id=2, display_name=Sem número, mimetype=vnd.android.cursor.item/name, data1=Sem número\n")
    texto, n = formatar._vcf(saida)
    assert n == 1 and "FN:Ana Souza" in texto and "TEL;TYPE=CELL:+55 41 99999-0000" in texto
    assert "EMAIL:ana@x.com" in texto and "Sem número" not in texto


class Cel:
    def __init__(self):
        self.cmds, self.adbs = [], []

    def sh(self, cmd, timeout=120, erro=False):
        self.cmds.append(cmd)
        return ""

    def adb(self, *a, timeout=0, erro=False):
        self.adbs.append(a)
        return "Success"


def test_restaurar_devolve_para_o_mesmo_lugar(tmp_path):
    (tmp_path / "Fotos e vídeos" / "Camera").mkdir(parents=True)
    (tmp_path / "Fotos e vídeos" / "Camera" / "IMG.jpg").write_bytes(b"x")
    (tmp_path / "mapa_celular.json").write_text(json.dumps({
        "Fotos e vídeos/Camera/IMG.jpg": "/sdcard/DCIM/Camera/IMG.jpg",
        "x/ruim.txt": "/data/data/x/ruim.txt"}))
    (tmp_path / "Apps (APK)" / "com.app.bom").mkdir(parents=True)
    for n in ("base.apk", "split_config.arm64_v8a.apk"):
        (tmp_path / "Apps (APK)" / "com.app.bom" / n).write_bytes(b"PK")
    (tmp_path / "contatos.vcf").write_text("BEGIN:VCARD\r\nEND:VCARD\r\n")
    c = Cel()
    r = formatar.restaurar(c, tmp_path)
    assert r["arquivos"] == 1 and r["apps"] == 1 and r["contatos"].endswith("contatos-celscan.vcf")
    assert ("push", str(tmp_path / "Fotos e vídeos" / "Camera" / "IMG.jpg"), "/sdcard/DCIM/Camera/IMG.jpg") in c.adbs
    assert any(a[0] == "install-multiple" and len(a) == 4 for a in c.adbs)
    assert not any("/data/data" in str(a) for a in c.adbs)  # nunca escreve fora das pastas do usuário
    lista = formatar.backups(tmp_path.parent)
    assert lista[0]["arquivos"] == 2 and lista[0]["contatos"]
