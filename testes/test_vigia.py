"""Vigia contínuo: só avisa do que MUDOU desde a última leitura."""
from celscan.acoes import vigia


def leitura(pacotes="package:com.whatsapp  installer=com.android.vending", acess="null", notif="null", admins="",
            foco="mCurrentFocus=Window{a u0 com.whatsapp/com.whatsapp.Home}"):
    return {"pacotes": pacotes, "acess": acess, "notif": notif, "admins": admins, "foco": foco}


class Cel:
    def __init__(self, leituras):
        self.leituras = list(leituras)

    def script(self, texto, timeout=0):
        return self.leituras.pop(0)


def test_primeira_leitura_e_base_depois_alerta():
    eventos = []
    v = vigia.Vigia(eventos.append, lambda s: False)
    c = Cel([leitura(acess="com.velho/.A"),
             leitura(pacotes="package:com.whatsapp  installer=com.android.vending\n"
                              "package:com.pdf.leitor  installer=com.android.packageinstaller",
                     acess="com.velho/.A:com.pdf.leitor/.Svc", notif="com.pdf.leitor/.N",
                     admins="  admin=ComponentInfo{com.pdf.leitor/com.pdf.leitor.Adm}",
                     foco="mCurrentFocus=Window{b u0 com.pdf.leitor/com.google.android.gms.ads.AdActivity}")])
    assert v.rodada("X", c) == []  # o que já estava lá não vira alerta
    novos = v.rodada("X", c)
    tipos = {a["tipo"]: a for a in novos}
    assert set(tipos) == {"instalado", "acessibilidade", "notificacoes", "admin", "anuncio"}
    assert tipos["instalado"]["nivel"] == "ALTO" and "fora da loja" in tipos["instalado"]["texto"]
    assert len(eventos) == 5 and eventos[0]["tipo"] == "alerta" and v.lista("X")[0]["serial"] == "X"


def test_app_da_loja_e_baixo():
    a = vigia.comparar(vigia.ler(leitura(pacotes="")), vigia.ler(leitura()))
    assert a[0]["nivel"] == "BAIXO" and "pela loja" in a[0]["texto"]
