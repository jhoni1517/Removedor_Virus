"""Atalhos do modo desenvolvedor e conexão sem fio que reconecta sozinha."""
from celscan import config
from celscan.acoes import desenvolvedor as dev


class Cel:
    def __init__(self):
        self.s, self.cmds, self.adbs = {}, [], []

    def sh(self, cmd, timeout=120, erro=False):
        self.cmds.append(cmd)
        if cmd.startswith("settings put global "):
            _, _, _, k, v = cmd.split()
            self.s[k] = v
            return ""
        if cmd.startswith("settings get global "):
            return self.s.get(cmd.split()[-1], "null")
        if cmd.startswith("ip -f inet"):
            return "3: wlan0: <UP>\n    inet 192.168.0.42/24 brd 192.168.0.255 scope global wlan0"
        if "DEVELOPMENT_SETTINGS" in cmd:
            return "Starting: Intent { act=android.settings.APPLICATION_DEVELOPMENT_SETTINGS }"
        return ""

    def adb(self, *a, timeout=0, erro=False):
        self.adbs.append(a)
        return "restarting in TCP mode port: 5555"


def test_ligar_e_abrir():
    c = Cel()
    r = dev.ligar(c)
    assert r["ok"] and c.s == {"development_settings_enabled": "1", "stay_on_while_plugged_in": "7"}
    assert dev.abrir(c, "desenvolvedor")["ok"] and "input keyevent KEYCODE_WAKEUP" in c.cmds
    assert "xiaomi" in dev.passos("Xiaomi") and len(dev.passos(None)) == 4
    assert any("Configurações de segurança" in p for p in dev.passos("Redmi")["xiaomi"])


def test_deixar_sem_fio_guarda_e_reconecta(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DIR", tmp_path)
    monkeypatch.setattr(dev.time, "sleep", lambda s: None)
    conectados = []
    monkeypatch.setattr(dev.adb, "conectar", lambda e: conectados.append(e) or f"connected to {e}")

    class R:
        stdout = "List of discovered mdns services\nadb-XYZ\t_adb-tls-connect._tcp\t192.168.0.50:37123\n"
    monkeypatch.setattr(dev.adb, "run", lambda *a, **k: R())
    c = Cel()
    r = dev.deixar_sem_fio(c, "Redmi")
    assert r["ok"] and r["endereco"] == "192.168.0.42:5555" and c.adbs[0] == ("tcpip", "5555")
    assert "192.168.0.42:5555" in dev.conhecidos()
    conectados.clear()
    assert set(dev.reconectar(set())) == {"192.168.0.42:5555", "192.168.0.50:37123"}
    assert dev.reconectar({"192.168.0.42:5555", "192.168.0.50:37123"}) == []
    dev.esquecer("192.168.0.42:5555")
    assert dev.conhecidos() == {} or "192.168.0.42:5555" not in dev.conhecidos()
