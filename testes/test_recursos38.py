"""Ponto de restauração, privacidade, alerta de golpe, guia de primeiro uso e perfis."""
from celscan.acoes import golpe, guia, privacidade, restauracao


def foto(**muda):
    s = {"global": "low_power=0\nwifi_on=1\nboot_count=10\nprivate_dns_mode=off\n",
         "secure": "enabled_accessibility_services=com.virus/.A\n", "system": "",
         "todos": "package:com.a\npackage:com.b\npackage:com.android.systemui\n",
         "instalados": "package:com.a\npackage:com.b\npackage:com.android.systemui\n", "desativados": "",
         "baldes": "com.a: 10\n", "netpol": "Restrict background blacklisted UIDs: \n",
         "am": "max_phantom_processes=32\n", "sync": "none",
         "appops": "  Package com.a:\n    RUN_ANY_IN_BACKGROUND (allow):\n"}
    s.update(muda)
    return restauracao.montar(s)


def test_foto_so_guarda_o_que_o_celscan_mexe():
    f = foto()
    assert "low_power" in f["settings"]["global"] and "wifi_on" not in f["settings"]["global"]
    assert f["settings"]["secure"] == {} and f["pacotes"]["com.a"] == "ativo"
    assert f["appops"] == {"com.a": {"RUN_ANY_IN_BACKGROUND": "allow"}}


def test_restaurar_volta_so_o_que_mudou():
    antes = foto()
    agora = foto(**{"global": "low_power=1\nwifi_on=0\nprivate_dns_mode=hostname\nprivate_dns_specifier=x.y\n",
                    "instalados": "package:com.a\npackage:com.android.systemui\n",
                    "desativados": "", "baldes": "com.a: 45\n",
                    "netpol": "Restrict background blacklisted UIDs: 10123\n",
                    "am": "max_phantom_processes=2147483647\n",
                    "sync": "persistent", "appops": "  Package com.a:\n    RUN_ANY_IN_BACKGROUND (ignore):\n"})
    cmds = [c for _, c, _ in restauracao.diferencas(antes, agora)]
    assert "settings put global low_power 0" in cmds and "settings put global private_dns_mode off" in cmds
    assert "settings delete global private_dns_specifier" in cmds
    assert not any("wifi_on" in c for c in cmds)  # nunca mexe no Wi-Fi
    assert any(c.startswith("pm enable --user 0 com.b") for c in cmds)
    assert "appops set com.a RUN_ANY_IN_BACKGROUND allow" in cmds and "am set-standby-bucket com.a active" in cmds
    assert "cmd netpolicy remove restrict-background-blacklist 10123" in cmds
    assert "device_config put activity_manager max_phantom_processes 32" in cmds
    assert "device_config set_sync_disabled_for_tests none" in cmds


DUMP = """  Uid 10200:
    Package com.instagram.android:
      CAMERA (allow):
        null=[
          Access: [fg-s] 2026-11-28 20:00:00.000 (-2h3m4s5ms) duration=+30s
        ]
      RECORD_AUDIO (allow):
        null=[
          Access: [top-s] 2026-11-28 22:00:00.000 (-12s) duration=+3s Running
        ]
      WAKE_LOCK (allow):
          Access: [fg-s] 2026-11-28 22:00:00.000 (-1s)
    Package com.lanterna:
      FINE_LOCATION (allow): time=+3d1h ago; duration=+1s
    Package com.velho:
      CAMERA (allow):
          Access: [fg-s] 2026-10-01 10:00:00.000 (-40d)
"""


def test_privacidade_le_quem_usou_e_quando():
    r = privacidade.relatorio(DUMP, terceiros={"com.instagram.android", "com.lanterna"})
    assert [a["pacote"] for a in r["apps"]] == ["com.instagram.android", "com.lanterna"]
    ig = r["apps"][0]
    assert ig["agora"] and ig["usos"]["microfone"]["s_atras"] == 12 and ig["usos"]["camera"]["s_atras"] == 7384.005
    assert "localizacao" in r["apps"][1]["usos"] and r["agora"] == ["com.instagram.android"]


def test_golpe_pega_phishing_e_ignora_mensagem_normal():
    a = golpe.avaliar("CAIXA: sua conta foi bloqueada. Regularize em caixa-seguranca.online/app", "SMS")
    assert a and a["nivel"] == "ALTO" and any("imita 'caixa'" in m for m in a["motivos"])
    b = golpe.avaliar("Pix devolvido! acesse bit.ly/3xYz para receber", "SMS")
    assert b and any("encurtado" in m for m in b["motivos"])
    assert golpe.avaliar("Seu pedido saiu para entrega: https://www.mercadolivre.com.br/rastreio", "x") is None
    assert golpe.avaliar("Reunião às 15h, levo o internet banking do escritório", "x") is None
    assert golpe.avaliar("Veja a receita do bolo em receitas.com.br", "x") is None


def test_golpe_le_notificacoes():
    dump = ("  NotificationRecord(0x1: pkg=com.google.android.apps.messaging user=UserHandle{0} id=1)\n"
            "      android.title=String (Banco)\n      android.text=String (Seu Pix pendente: nubank-app.xyz/pix)\n"
            "  NotificationRecord(0x2: pkg=com.whatsapp user=UserHandle{0} id=2)\n"
            "      android.text=String (bom dia)\n")
    msgs = golpe._notificacoes(dump)
    assert msgs[0][0] == "com.google.android.apps.messaging" and "nubank-app.xyz" in msgs[0][1]
    assert golpe.avaliar(msgs[0][1])["nivel"] == "ALTO" and golpe.avaliar(msgs[1][1]) is None


def test_guia_xiaomi_sem_chave_de_seguranca():
    g = guia.montar({"marca": "Xiaomi", "escrita": "java.lang.SecurityException\nnull", "appops": "ok",
                     "bateria": "  level: 15", "df": "/dev/x 100000000 90000000 1000000 99% /data"})
    por = {i["id"]: i for i in g["itens"]}
    assert not g["pronto"] and g["faltando"] == 3
    assert not por["escrita"]["ok"] and "Configurações de segurança" in por["escrita"]["como"]
    assert not por["bateria"]["ok"] and not por["espaco"]["ok"] and por["instalar_usb"]["ok"] is None
    ok = guia.montar({"marca": "motorola", "escrita": "7", "appops": "", "bateria": "level: 80",
                      "df": "/dev/x 100000000 10000000 90000000 10% /data"})
    assert ok["pronto"] and "instalar_usb" not in {i["id"] for i in ok["itens"]}


def test_perfis_salvam_ponto_e_normal_volta(tmp_path, monkeypatch):
    from celscan import config
    from celscan.acoes import perfis, turbo

    monkeypatch.setattr(config, "DIR", tmp_path)
    chamadas = []
    monkeypatch.setattr(restauracao, "criar", lambda ap, motivo, p=None: chamadas.append(("criar", motivo))
                        or {"id": "ABC-1700000000"})
    monkeypatch.setattr(restauracao, "restaurar", lambda ap, ident, p=None: chamadas.append(("restaurar", ident))
                        or {"mudancas": 4, "ok": True, "nao_voltaram": []})
    monkeypatch.setattr(turbo, "aplicar_ajustes", lambda ap, ids, desc: {"resultado": [
        {"id": i, "ok": True} for i in ids]})
    monkeypatch.setattr(turbo, "_contexto", lambda ap: {"hz_max": 120})

    class Cel:
        serial = "ABC"

        def sh(self, cmd, **k):
            return "0"

    assert perfis.aplicar(Cel(), "normal")["feitos"] == ["já está no normal (nenhum perfil foi usado)"]
    r = perfis.aplicar(Cel(), "bateria")
    assert r["ok"] and perfis.atual("ABC")["perfil"] == "bateria"
    perfis.aplicar(Cel(), "jogar")
    assert chamadas == [("criar", "antes dos perfis")]  # o ponto é salvo só uma vez
    r = perfis.aplicar(Cel(), "normal")
    assert r["feitos"] == ["4 mudança(s) desfeitas"] and chamadas[-1] == ("restaurar", "ABC-1700000000")
    assert perfis.atual("ABC")["perfil"] == "normal"
