"""Backend da interface: FastAPI + WebSocket, reaproveitando os módulos do CelScan.

Segurança: só atende 127.0.0.1/localhost e exige o token gerado na abertura do programa
(cabeçalho X-CelScan-Token ou ?t=). Assim, uma página qualquer aberta no navegador não
consegue mandar comandos para o celular pela porta local.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import secrets
import subprocess
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from celscan import __version__, config, servicos
from celscan.acoes import (
    atendimento,
    backup,
    blindagem,
    desenvolvedor,
    destravar,
    evidencias,
    faxina,
    flagrante,
    formatar,
    gastos,
    golpe,
    guia,
    navegacao,
    otimizacao,
    perfis,
    privacidade,
    quarentena,
    recuperacao,
    restauracao,
    sistema,
    turbo,
    whatsapp,
)
from celscan.acoes.espelho import EspelhoErro, Espelhos, OpcoesEspelho
from celscan.acoes.espelho import localizar as localizar_scrcpy
from celscan.api import wifi
from celscan.api.tarefas import Gerenciador, Ocupado
from celscan.api.tarefas import nome as nome_tarefa
from celscan.core import adb, agente, balcao, bases, db, log, preferencias, seguranca

WEB = config.PACOTE / "web" / "dist"
HOSTS = ("127.0.0.1", "localhost", "::1")
HOSTS_TESTE = ("testserver",)  # nome usado pelo TestClient; só vale quando o app é criado para testes
MARCAS: dict[str, Any] = yaml.safe_load((config.DADOS / "conexao.yaml").read_text(encoding="utf-8"))
RESGATE: dict[str, Any] = yaml.safe_load((config.DADOS / "resgate.yaml").read_text(encoding="utf-8"))


def marca_de(fabricante: str | None) -> str:
    f = (fabricante or "").lower()
    for chave, m in MARCAS["marcas"].items():
        if f in m.get("fabricantes", []):
            return chave
    return "generico"


# ---------------------------------------------------------------- modelos de entrada

def _pacote(v: str) -> str:
    if not seguranca.pacote_valido(v):
        raise ValueError("nome de pacote inválido")
    return v


def _id_quarentena(v: str) -> str:
    if not seguranca.id_quarentena_valido(v):
        raise ValueError("ID da quarentena inválido")
    return v


Pacote = Annotated[str, AfterValidator(_pacote)]


def _endereco(v: str) -> str:
    """host:porta do pareamento Wi-Fi. Sem isso, um texto começando com '-' virava opção do adb."""
    if not re.fullmatch(r"(\[[0-9A-Fa-f:.]+\]|[A-Za-z0-9][A-Za-z0-9.\-]{0,252}):\d{1,5}", v.strip()):
        raise ValueError("endereço inválido: use IP:porta, como 192.168.0.10:37123")
    return v.strip()


def _codigo(v: str | None) -> str | None:
    if v is not None and not re.fullmatch(r"\d{6}", v.strip()):
        raise ValueError("o código de pareamento tem 6 dígitos")
    return v.strip() if v else v


def _categorias(validas):
    def checar(v: list[str]) -> list[str]:
        ruins = [c for c in v if c not in validas]
        if ruins:
            raise ValueError(f"categoria desconhecida: {', '.join(ruins)}")
        return list(dict.fromkeys(v))
    return AfterValidator(checar)


class PedidoVarredura(BaseModel):
    serial: str
    modo: str = "rapido"
    sistema: bool = False


class PedidoSerial(BaseModel):
    serial: str


class PedidoReinicio(BaseModel):
    serial: str
    modo: str = "normal"


class PedidoCorrecoes(BaseModel):
    serial: str
    ids: list[str]


class PedidoMtp(BaseModel):
    aparelho: str
    armazenamento: str
    pastas: list[str]


class PedidoOrdem(BaseModel):
    servicos: list[str] = Field(min_length=1)
    serial: str | None = None
    aparelho: str | None = None
    imei: str | None = None
    observacoes: str | None = None
    valor: float | None = Field(default=None, ge=0, le=1_000_000, allow_inf_nan=False)
    cliente_nome: str | None = None
    cliente_telefone: str | None = None
    consentimento: bool = False  # LGPD: só guarda nome/telefone com consentimento


class PedidoStatus(BaseModel):
    status: str
    varredura_id: int | None = None


class PedidoPrecos(BaseModel):
    precos: dict[str, float]


class PedidoEsquecidos(BaseModel):
    serial: str
    dias: int = Field(default=90, ge=7, le=365)


class PedidoDebloat(BaseModel):
    serial: str
    pacotes: list[Pacote] = Field(min_length=1)


class PedidoLimpeza(BaseModel):
    serial: str
    categorias: list[str] = Field(default_factory=lambda: list(otimizacao.LIXO))


class PedidoRemocao(BaseModel):
    serial: str
    varredura_id: int
    pacotes: list[Pacote] = Field(min_length=1)
    ciente_vitima: bool = False  # a pessoa leu o aviso de que remover app espião pode alertar quem instalou
    confirmar_sistema: bool = False  # apps de fábrica só saem com confirmação explícita
    confirmar_sensivel: bool = False  # autenticador, senhas, banco, mensageiro: o dono confirmou que tem acesso


class PedidoEvidencias(BaseModel):
    serial: str
    varredura_id: int
    pacotes: list[Pacote] = Field(min_length=1)
    print_tela: bool = True


class PedidoDesfazer(BaseModel):
    serial: str
    quarentena_id: Annotated[str, AfterValidator(_id_quarentena)]


class PedidoConfig(BaseModel):
    chave_virustotal: str | None = Field(default=None, max_length=128)  # o cofre do Windows limita o tamanho
    abusech_chave: str | None = Field(default=None, max_length=128)
    offline: bool | None = None
    tema: str | None = None
    canal_atualizacao: Literal["estavel", "beta"] | None = None
    usar_agente: bool | None = None
    auto_otimizar: bool | None = None
    vigiar: bool | None = None  # vigia contínuo enquanto conectado
    atualizar_sozinho: bool | None = None  # instala a versão nova sozinho ao abrir (se nada estiver rodando)
    dias_retorno: int | None = Field(default=None, ge=0, le=365)  # 0 = sem lembrete de revisão
    contato_loja: str | None = Field(default=None, max_length=90)  # sai no rodapé do laudo
    nome_loja: str | None = Field(default=None, max_length=60)  # topo do laudo e do relatório
    garantia: str | None = Field(default=None, max_length=600)  # termo de garantia no fim dos PDFs


class PedidoEspelho(BaseModel):
    serial: str | None = None
    modo: str = "controlar"
    tela_desligada: bool = False
    acordado: bool = True
    gravar: bool = False
    compativel: bool = False  # preset para PC fraco / vídeo travando
    tamanho_max: int = 0
    fps_max: int = 0
    bitrate_mbps: int = 0
    buffer_ms: int = 0
    codec: str = ""
    sem_audio: bool = False


class PedidoApp(BaseModel):
    serial: str
    pacote: Pacote


class PedidoConferir(BaseModel):
    serial: str
    pacotes: list[Pacote] = Field(min_length=1, max_length=200)


class PedidoFinalizar(BaseModel):
    serial: str
    desligar_depuracao: bool = True


class PedidoApagarApks(BaseModel):
    serial: str
    caminhos: list[Annotated[str, Field(max_length=512)]] = Field(min_length=1, max_length=50)


class PedidoAjuste(BaseModel):
    serial: str | None = None
    ajuste: str


class PedidoRecuperacao(BaseModel):
    serial: str
    categorias: Annotated[list[str], _categorias({*recuperacao.FONTES, *recuperacao.PASTAS_APP})] = Field(
        default_factory=lambda: list(recuperacao.PADRAO))
    destino: str | None = None
    verificar: bool = False


class PedidoBackup(BaseModel):
    serial: str
    categorias: Annotated[list[str], _categorias(backup.CATEGORIAS)] = Field(
        default_factory=lambda: list(backup.PADRAO))
    destino: str | None = None
    verificar: bool = False


class PedidoPermissoes(BaseModel):
    serial: str
    pacote: Pacote
    acoes: list[str] = Field(default_factory=list)
    revogar: list[str] = Field(default_factory=list)


class PedidoPasta(BaseModel):
    caminho: str


class PedidoWifi(BaseModel):
    endereco: Annotated[str, AfterValidator(_endereco)]
    codigo: Annotated[str | None, AfterValidator(_codigo)] = None


# ---------------------------------------------------------------- Turbo (otimização avançada)
ListaPacotes = Annotated[list[Pacote], Field(min_length=1, max_length=500)]


class PedidoTurboAjustes(BaseModel):
    serial: str
    ids: Annotated[list[str], _categorias(turbo.POR_ID), Field(min_length=1)]


class PedidoTurboPerfil(BaseModel):
    serial: str
    perfil: Literal["bateria", "equilibrio", "maximo"]


class PedidoTurboRam(BaseModel):
    serial: str
    pacotes: ListaPacotes
    modo: Literal["leve", "soneca", "forte"] = "leve"


class PedidoTurboCompilar(BaseModel):
    serial: str
    modo: Literal["rapida", "completa", "extrema"] = "rapida"
    escopo: Literal["usuario", "mais_usados", "sistema", "google", "webview", "todos", "escolhidos"] = "usuario"
    pacotes: list[Pacote] = Field(default_factory=list, max_length=2000)
    excluir: list[Pacote] = Field(default_factory=list, max_length=2000)


class PedidoTurboPacotes(BaseModel):
    serial: str
    pacotes: ListaPacotes


class PedidoTurboDormir(BaseModel):
    serial: str
    pacotes: ListaPacotes
    nivel: Literal["rare", "restricted"] = "rare"


class PedidoTurboSegundoPlano(BaseModel):
    serial: str
    pacotes: ListaPacotes
    permitir: bool = False


class PedidoTurboJogo(BaseModel):
    serial: str
    pacote: Pacote
    modo: Literal["padrao", "desempenho", "bateria"] = "desempenho"
    escala: float | None = None
    fps: int | None = None


class PedidoTurboManutencao(BaseModel):
    serial: str
    id: Literal["dexopt", "art_cleanup", "armazenamento", "cache"]


class PedidoTurboReceita(BaseModel):
    serial: str
    etapas: Annotated[list[str], _categorias(turbo.ETAPAS), Field(min_length=1)]
    medir: bool = True  # nota antes e depois, com o ganho em %


class PedidoTurboConfig(BaseModel):
    serial: str
    ns: Literal["system", "secure", "global"]
    chave: str = Field(min_length=1, max_length=120)
    valor: str | None = Field(default=None, max_length=500)


class PedidoFaxinaApps(BaseModel):
    serial: str
    pacotes: ListaPacotes


class PedidoDns(BaseModel):
    serial: str
    provedor: Literal["adguard", "adguard_familia", "mullvad", "cloudflare_seguro"] | None = None
    servidor: str | None = Field(default=None, max_length=253)


class PedidoConfiavel(BaseModel):
    pacote: Pacote
    cert: str | None = Field(default=None, pattern=r"^[0-9A-Fa-f]{64}$")
    nome: str | None = Field(default=None, max_length=120)


class PedidoBlindagem(BaseModel):
    serial: str
    itens: list[Literal["play_protect", "instaladores", "dns"]] = Field(min_length=1, max_length=3)


class PedidoFlagrante(BaseModel):
    serial: str
    duracao_s: int = Field(default=120, ge=15, le=900)


class PedidoApagar(BaseModel):
    serial: str
    caminhos: list[Annotated[str, Field(min_length=9, max_length=1024)]] = Field(default=[], max_length=5000)
    pasta_velha: Literal["whatsapp", "whatsapp_antigo", "downloads", "telegram"] | None = None
    backup: bool = True


class PedidoPacoteSerial(BaseModel):
    serial: str
    pacote: Pacote


class PedidoTirarSistema(BaseModel):
    serial: str
    pacotes: list[Pacote] = Field(min_length=1, max_length=300)
    pausar: bool = False        # neutralizado + ícone cinza (pm suspend)
    perigoso_ok: bool = False   # tirar mesmo os que a lista UAD marca como perigosos


class PedidoPonto(BaseModel):
    serial: str
    id: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9]{1,24}-\d{6,12}$")


class PedidoRevogar(BaseModel):
    serial: str
    pacote: Pacote
    sensor: Literal["camera", "microfone", "localizacao"]


class PedidoPerfil(BaseModel):
    serial: str
    perfil: Literal["assistir", "jogar", "bateria", "normal"]


class PedidoTela(BaseModel):
    serial: str
    tela: Literal["desenvolvedor", "sobre", "sem_fio"]


class PedidoEndereco(BaseModel):
    endereco: str = Field(pattern=r"^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$")


class PedidoWhatsapp(BaseModel):
    serial: str
    tipos: list[Literal["fotos", "videos", "audios", "voz", "documentos", "figurinhas", "gifs", "status"]] = Field(
        min_length=1)
    dias: int = Field(default=90, ge=0, le=3650)
    backup: bool = True


class PedidoTesteBateria(BaseModel):
    serial: str
    minutos: int = Field(default=10, ge=3, le=60)


class PedidoFormatarBackup(BaseModel):
    serial: str
    max_mb: int = Field(default=1024, ge=10, le=20000)  # apps maiores (jogos) ficam de fora


class PedidoRestaurar(BaseModel):
    serial: str
    pasta: str = Field(min_length=1, max_length=1000)
    arquivos: bool = True
    apps: bool = True
    contatos: bool = True


class PedidoLogo(BaseModel):
    imagem: str = Field(min_length=20, max_length=3_000_000)  # data:image/...;base64,...


class PedidoCameraNova(BaseModel):
    serial: str
    zerar: bool = False  # pm clear na câmera: volta as configurações de fábrica (as fotos ficam)


class PedidoAnalise(BaseModel):
    serial: str
    maximo: bool = False  # "Deixar no máximo": todas as etapas marcadas
    ultra: bool = False  # Modo Ultra: Lite + tela HD, só apps usados rodam escondidos
    lite: bool = False  # Modo Lite: o mais leve possível (faxina forte, sem animação, Full HD)


class PedidoAssinaturas(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    conteudo: str = Field(min_length=64, max_length=20_000_000)


# ---------------------------------------------------------------- aparelhos conectados

class Aparelhos:
    """Lista viva de aparelhos (adb track-devices) com marca/modelo dos que estão autorizados."""

    def __init__(self, gerenciador: Gerenciador):
        self.gerenciador = gerenciador
        self.lista: dict[str, dict[str, Any]] = {}
        self._info: dict[str, dict[str, str]] = {}
        self.parar = threading.Event()
        self.pausa = threading.Event()  # modo mouse OTG: deixa a porta USB livre para o scrcpy
        self.ao_conectar: Any = None  # chamado (em outra thread) quando um aparelho fica pronto
        from celscan.acoes.vigia import Vigia
        self.vigia = Vigia(gerenciador.publicar, lambda s: gerenciador.ocupado(s) is not None)

    def atualizar(self, pares: list[tuple[str, str]]) -> None:
        novos = {}
        for serial, estado in pares:
            item: dict[str, Any] = {"serial": serial, "estado": estado, "wifi": ":" in serial}
            if estado == "device":
                if not self._info.get(serial):  # leitura que falhou ({}) tenta de novo, em vez de ficar sem nome
                    self._info[serial] = self._ler_info(serial)
                item.update(self._info[serial])
            novos[serial] = item
        if novos != self.lista:
            chegaram = [s for s, i in novos.items() if i["estado"] == "device"
                        and (self.lista.get(s) or {}).get("estado") != "device"]
            self.lista = novos
            if self.ao_conectar:
                for s in chegaram:
                    threading.Thread(target=self.ao_conectar, args=(s,), daemon=True).start()
            self.gerenciador.publicar({"tipo": "dispositivos", "dispositivos": list(novos.values())})

    @staticmethod
    def _ler_info(serial: str) -> dict[str, str]:
        ap = adb.Aparelho(serial)
        try:
            props = {k: ap.sh(f"getprop {k}", timeout=15) for k in
                     ("ro.product.manufacturer", "ro.product.model", "ro.build.version.release")}
        except adb.AdbErro:
            return {}
        return {"fabricante": props["ro.product.manufacturer"], "modelo": props["ro.product.model"],
                "android": props["ro.build.version.release"], "marca": marca_de(props["ro.product.manufacturer"])}

    def iniciar(self) -> None:
        def rodar() -> None:
            try:
                self.atualizar(adb.dispositivos())
            except adb.AdbErro:
                pass
            adb.acompanhar(self.atualizar, self.parar, pausa=self.pausa)

        threading.Thread(target=rodar, name="celscan-aparelhos", daemon=True).start()
        # sem fio estável: reconecta sozinho o que caiu (IPs guardados + celulares pareados anunciando na rede)
        from celscan.acoes import desenvolvedor
        def vistos() -> list[str] | None:
            return None if self.pausa.is_set() else list(self.lista)

        # vigia contínuo: avisa na hora app novo, acessibilidade ligada, admin novo e anúncio por cima
        def prontos() -> list[str]:
            return [] if self.pausa.is_set() else [s for s, i in self.lista.items() if i.get("estado") == "device"]
        threading.Thread(target=self.vigia.laco, args=(prontos, self.parar,
                                                       lambda: preferencias.ler().get("vigiar", True)),
                         name="celscan-vigia", daemon=True).start()
        threading.Thread(target=desenvolvedor.vigiar, args=(vistos, self.parar), name="celscan-sem-fio",
                         daemon=True).start()

    def reiniciar(self) -> list[dict[str, Any]]:
        """Reinicia o servidor adb (resolve briga com outro adb) e relista os aparelhos agora."""
        self.parar.set()
        try:
            adb.run(["kill-server"], timeout=15)
        except adb.AdbErro:
            pass
        self._info.clear()
        self.parar = threading.Event()
        try:
            self.atualizar(adb.dispositivos())
        except adb.AdbErro:
            pass
        self.iniciar()
        return list(self.lista.values())

    def pronto(self, serial: str) -> adb.Aparelho:
        item = self.lista.get(serial)
        if not item or item["estado"] != "device":
            # a lista pode estar atrasada: confere direto
            try:
                prontos = [s for s, e in adb.dispositivos() if e == "device"]
            except adb.AdbErro:
                prontos = []
            if serial not in prontos:
                raise HTTPException(409, "Aparelho não conectado ou não autorizado. Reconecte o cabo e aceite a "
                                         "depuração USB no celular.")
        return adb.Aparelho(serial)


# ---------------------------------------------------------------- aplicativo

def criar_app(token: str | None = None, observar: bool = True) -> FastAPI:
    token = token or secrets.token_urlsafe(24)
    tarefas = Gerenciador()
    aparelhos = Aparelhos(tarefas)
    espelhos = Espelhos()
    erros = (adb.AdbErro, servicos.ModoIndisponivel, ValueError)

    @asynccontextmanager
    async def ciclo(_app: FastAPI):
        log.configurar()
        preferencias.aplicar()
        if observar and adb.localizar():
            aparelhos.iniciar()
        yield
        aparelhos.parar.set()
        espelhos.parar_todas()

    app = FastAPI(title="CelScan", version=__version__, lifespan=ciclo, docs_url=None, redoc_url=None)
    app.state.token, app.state.tarefas, app.state.aparelhos = token, tarefas, aparelhos
    app.state.testes = "PYTEST_CURRENT_TEST" in os.environ  # libera o host "testserver" só no pytest

    @app.middleware("http")
    async def proteger(request: Request, chamar):
        bruto = (request.headers.get("host") or "").strip()
        host = bruto[1:bruto.index("]")] if bruto.startswith("[") and "]" in bruto else bruto.rsplit(":", 1)[0]
        if host not in HOSTS and not (app.state.testes and host in HOSTS_TESTE):
            return JSONResponse({"detail": "host não permitido"}, status_code=403)
        if request.url.path.startswith("/api/"):
            recebido = request.headers.get("x-celscan-token") or request.query_params.get("t")
            # bytes: compare_digest com texto não-ASCII levantava TypeError (erro 500)
            if not recebido or not secrets.compare_digest(recebido.encode(), token.encode()):
                return JSONResponse({"detail": "token inválido"}, status_code=401)
        return await chamar(request)

    def livre(serial: str) -> adb.Aparelho:
        """Aparelho pronto E sem operação em andamento: reiniciar ou limpar no meio de um backup/remoção
        cortava o que estava sendo feito."""
        ap = aparelhos.pronto(serial)
        rodando = tarefas.ocupado(serial)
        if rodando:
            raise HTTPException(409, f"Espere terminar: {nome_tarefa(rodando.tipo)} em andamento neste celular "
                                     "(o andamento aparece no topo da tela).")
        return ap

    def retrato_do_aparelho(varredura_id: int, serial: str) -> dict[str, Any]:
        """Retrato da varredura, conferindo que ela é DESTE aparelho. Sem isso, com dois celulares no PC, abrir
        uma análise antiga do celular A e clicar em Remover agia no celular B conectado."""
        con = db.conectar()
        retrato = db.retrato(con, varredura_id)
        if retrato is None:
            raise HTTPException(404, "Varredura não encontrada")
        dono = db.serial_da_varredura(con, varredura_id)
        if dono and dono != serial:
            raise HTTPException(409, "Esta análise é de outro celular. Abra a análise do aparelho conectado "
                                     "ou faça uma nova varredura.")
        return retrato

    def nova_tarefa(tipo: str, serial: str | None, funcao) -> dict[str, Any]:
        try:
            return tarefas.criar(tipo, serial, funcao, erros).publico()
        except Ocupado as e:
            raise HTTPException(409, str(e)) from e

    # ---- estado geral
    @app.get("/api/estado")
    def estado() -> dict[str, Any]:
        return {"versao": __version__, "adb": adb.localizar() is not None, "offline": config.OFFLINE,
                "vt": preferencias.chave_virustotal() is not None, "modos": servicos.MODOS,
                "dispositivos": list(aparelhos.lista.values()),
                "tarefas": [t.publico() for t in tarefas.listar() if t.estado == "executando"]}

    @app.post("/api/adb/reconectar")
    def reconectar() -> dict[str, Any]:
        if not adb.localizar():
            raise HTTPException(503, "ADB não encontrado. Use o botão para baixar.")
        return {"dispositivos": aparelhos.reiniciar()}

    @app.post("/api/adb/instalar")
    def instalar_adb() -> dict[str, Any]:
        def rodar(progresso, _cancelar):
            progresso({"etapa": "adb", "descricao": "Baixando o ADB oficial do Google", "atual": None,
                       "total": None, "detalhe": "", "estimativa_s": 20})
            caminho = adb.instalar_platform_tools()
            aparelhos.iniciar()
            return {"adb": caminho}
        return nova_tarefa("instalar_adb", None, rodar)

    @app.get("/api/ajuda/conexao")
    def ajuda_conexao() -> dict[str, Any]:
        return MARCAS

    @app.get("/api/conexao/driver")
    def diagnostico_driver() -> dict[str, Any]:
        """No Windows, aponta celular com driver USB com problema (causa nº 1 de 'não aparece')."""
        from celscan.core import drivers
        return drivers.diagnosticar()

    # ---- varreduras
    @app.post("/api/varreduras")
    def varrer(p: PedidoVarredura) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        opcoes = servicos.OpcoesVarredura(modo=p.modo, sistema=p.sistema)
        if p.modo == "profundo":
            raise HTTPException(422, "O modo Profundo (AndroidQF + MVT) chega na Etapa B. Use o Completo.")

        def rodar(progresso, cancelar):
            return servicos.executar_varredura(ap, opcoes, progresso, cancelar).como_dict()
        return nova_tarefa("varredura", p.serial, rodar)

    @app.get("/api/varreduras")
    def listar_varreduras(serial: str | None = None, limite: int = 50) -> list[dict[str, Any]]:
        # no SQLite, LIMIT negativo = sem limite: devolvia o histórico inteiro
        return [dict(v) for v in db.varreduras(db.conectar(), serial, max(1, min(limite, 500)))]

    @app.get("/api/varreduras/{vid}")
    def obter_varredura(vid: int) -> dict[str, Any]:
        con = db.conectar()
        retrato = db.retrato(con, vid)
        if retrato is None:
            raise HTTPException(404, "Varredura não encontrada")
        meta = con.execute("SELECT id, serial, data, modo, nota, veredito, duracao_s FROM varreduras WHERE id=?",
                           (vid,)).fetchone()
        from celscan.analise import pontuacao
        decomposicao = pontuacao.decompor(retrato.get("achados_aparelho", []), retrato.get("apps", []))
        return {**dict(meta), **retrato, "decomposicao": decomposicao}

    @app.get("/api/varreduras/{vid}/diferencas")
    def diferencas_varredura(vid: int) -> dict[str, Any]:
        """O que mudou desde a varredura anterior do mesmo aparelho."""
        from celscan.analise import diferencas

        con = db.conectar()
        meta = db.meta_varredura(con, vid)
        if meta is None:
            raise HTTPException(404, "Varredura não encontrada")
        anterior = db.varredura_anterior(con, meta["serial"], vid)
        if anterior is None:
            return {"primeira_visita": True}
        meta_ant = db.meta_varredura(con, anterior)
        dif = diferencas.comparar(db.retrato(con, anterior) or {}, db.retrato(con, vid) or {},
                                  meta_ant.get("nota") if meta_ant else None, meta.get("nota"))
        return {"primeira_visita": False, "anterior_id": anterior,
                "anterior_data": meta_ant.get("data") if meta_ant else None, **dif}

    # ---- ações
    @app.post("/api/remover")
    def remover(p: PedidoRemocao) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        retrato = retrato_do_aparelho(p.varredura_id, p.serial)
        por_pacote = {r["pacote"]: r for r in retrato["apps"]}
        faltando = [x for x in p.pacotes if x not in por_pacote]
        if faltando:
            raise HTTPException(422, f"Apps fora desta varredura: {', '.join(faltando)}")
        alvos = [dict(por_pacote[x]) for x in p.pacotes]
        bloqueados = [a["pacote"] for a in alvos if seguranca.essencial(a["pacote"]) or a.get("essencial")]
        if bloqueados:
            raise HTTPException(422, "Estes apps são essenciais do Android e não podem ser removidos (o celular "
                                     "pode travar ou ficar sem tela inicial/teclado): " + ", ".join(bloqueados))
        de_fabrica = [a["pacote"] for a in alvos if a.get("sistema")]
        if de_fabrica and not p.confirmar_sistema:
            raise HTTPException(409, "SISTEMA: estes apps vieram de fábrica. Remover pode tirar funções do aparelho; "
                                     "confirme (confirmar_sistema) para continuar: " + ", ".join(de_fabrica))
        from celscan.analise.pontuacao import sensivel
        sensiveis = [a["pacote"] for a in alvos if a.get("sensivel") or sensivel(a["pacote"])]
        if sensiveis and not p.confirmar_sensivel:
            raise HTTPException(409, "SENSIVEL: estes apps guardam senhas, códigos de 2 etapas, carteira ou "
                                     "conversas. Confirme com o dono (confirmar_sensivel) antes de remover: "
                                     + ", ".join(sensiveis))
        espioes = [a["pacote"] for a in alvos if evidencias.eh_vigilancia(a)]
        if espioes and not p.ciente_vitima:
            raise HTTPException(409, "MODO_VITIMA: remover app espião pode alertar quem instalou. "
                                     "Mostre o aviso e confirme (ciente_vitima) antes. Apps: " + ", ".join(espioes))

        def rodar(progresso, cancelar):
            return servicos.remover_apps(ap, alvos, progresso, cancelar)
        return nova_tarefa("remocao", p.serial, rodar)

    # ---- proteção à vítima de stalkerware
    @app.get("/api/apoio")
    def apoio() -> dict[str, Any]:
        return evidencias.APOIO

    @app.post("/api/evidencias")
    def documentar(p: PedidoEvidencias) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        retrato = retrato_do_aparelho(p.varredura_id, p.serial)
        por_pacote = {r["pacote"]: r for r in retrato["apps"]}
        achados = [dict(por_pacote[x]) for x in p.pacotes if x in por_pacote]
        if not achados:
            raise HTTPException(422, "Nenhum desses apps está nesta varredura")
        destino = destino_backup(p.serial, None)
        info = {k: v for k, v in aparelhos.lista.get(p.serial, {}).items() if isinstance(v, str)}

        def rodar(progresso, cancelar):
            progresso({"etapa": "evidencias", "descricao": "Guardando as provas (sem mexer no celular)",
                       "detalhe": "", "atual": None, "total": None, "estimativa_s": 15})
            return evidencias.documentar(ap, achados, destino, info, p.print_tela)
        return nova_tarefa("evidencias", p.serial, rodar)

    @app.get("/api/permissoes/acoes")
    def permissoes_acoes() -> dict[str, Any]:
        from celscan.acoes import permissoes
        return {"acoes": permissoes.ACOES, "permissoes": permissoes.PERMISSOES}

    @app.post("/api/permissoes")
    def aplicar_permissoes(p: PedidoPermissoes) -> dict[str, Any]:
        from celscan.acoes import permissoes

        ap = aparelhos.pronto(p.serial)
        if not p.acoes and not p.revogar:
            raise HTTPException(422, "Escolha ao menos uma ação")

        def rodar(progresso, _cancelar):
            progresso({"etapa": "permissoes", "descricao": "Ajustando permissões", "detalhe": p.pacote,
                       "atual": None, "total": None, "estimativa_s": 5})
            r = permissoes.aplicar(ap, p.pacote, p.acoes, p.revogar)
            db.registrar_acao(db.conectar(), p.serial, "permissoes", p.pacote, ", ".join(r["feitas"]),
                              r["quarentena_id"])
            return r
        return nova_tarefa("permissoes", p.serial, rodar)

    @app.post("/api/desfazer")
    def desfazer(p: PedidoDesfazer) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, _cancelar):
            progresso({"etapa": "desfazer", "descricao": "Desfazendo", "detalhe": p.quarentena_id, "atual": None,
                       "total": None, "estimativa_s": 15})
            return servicos.desfazer(ap, p.quarentena_id)
        return nova_tarefa("desfazer", p.serial, rodar)

    @app.get("/api/varreduras/{vid}/laudo.pdf")
    def laudo_pdf(vid: int, versao: str = "cliente", loja: str | None = None) -> Response:
        from celscan.relatorio import pdf

        con = db.conectar()
        meta, retrato = db.meta_varredura(con, vid), db.retrato(con, vid)
        if meta is None or retrato is None:
            raise HTTPException(404, "Varredura não encontrada")
        diag = None
        if versao == "seminovo":  # diagnóstico de hardware na hora, se o aparelho estiver no cabo
            try:
                diag = otimizacao.diagnostico(aparelhos.pronto(meta["serial"]))
            except Exception:  # noqa: BLE001 — desconectado: o laudo diz "não verificado"
                diag = None
        try:
            conteudo, h = pdf.gerar_pdf(meta, retrato, versao, loja, db.acoes_da_varredura(con, vid), diag)
        except ValueError as e:
            raise HTTPException(422, str(e))
        db.registrar_laudo(con, vid, h)
        nome = f"laudo_celscan_{vid}_{versao}.pdf"
        return Response(conteudo, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{nome}"'})

    @app.get("/api/laudos/verificar")
    def verificar_laudo(codigo: str) -> dict[str, Any]:
        achado = db.verificar_laudo(db.conectar(), codigo)
        if not achado:
            raise HTTPException(404, "Código não encontrado neste computador. O laudo pode ser falso ou ter sido "
                                     "emitido em outro computador.")
        return achado

    @app.get("/api/quarentena")
    def listar_quarentena() -> list[dict[str, Any]]:
        return quarentena.listar()

    @app.get("/api/acoes")
    def listar_acoes(serial: str | None = None) -> list[dict[str, Any]]:
        return [dict(a) for a in db.acoes(db.conectar(), serial)]

    # ---- tarefas
    @app.get("/api/tarefas/{ident}")
    def obter_tarefa(ident: str) -> dict[str, Any]:
        t = tarefas.obter(ident)
        if not t:
            raise HTTPException(404, "Tarefa não encontrada")
        return t.publico()

    @app.post("/api/tarefas/{ident}/pular")
    def tarefa_pular(ident: str) -> dict[str, Any]:
        t = tarefas.obter(ident)
        serial = getattr(t, "serial", None) if t else None
        if not serial or not turbo.pular_etapa(serial):
            raise HTTPException(404, "Nada para pular agora.")
        return {"ok": True}

    @app.post("/api/tarefas/{ident}/cancelar")
    def cancelar_tarefa(ident: str) -> dict[str, bool]:
        return {"cancelando": tarefas.cancelar(ident)}

    # ---- configurações
    @app.get("/api/config")
    def ler_config() -> dict[str, Any]:
        c = preferencias.ler()
        chave = preferencias.chave_virustotal()
        return {"chave_virustotal": f"…{chave[-4:]}" if chave else None, "offline": config.OFFLINE,
                "tema": c.get("tema", "sistema"), "pasta_dados": str(config.DIR),
                "canal_atualizacao": c.get("canal_atualizacao", "beta"),
                "usar_agente": preferencias.usar_agente(), "agente_disponivel": agente.disponivel(),
                "auto_otimizar": bool(c.get("auto_otimizar")), "vigiar": bool(c.get("vigiar", True)),
                "atualizar_sozinho": bool(c.get("atualizar_sozinho")),
                "dias_retorno": int(c.get("dias_retorno", balcao.DIAS_RETORNO)),
                "contato_loja": c.get("contato_loja") or "", "nome_loja": c.get("nome_loja") or "",
                "garantia": c.get("garantia") or "", "tem_logo": (config.DIR / "logo_loja.png").exists(),
                "abusech_chave": f"…{ab[-4:]}" if (ab := preferencias.chave_abusech()) else None}

    @app.put("/api/config")
    def salvar_config(p: PedidoConfig) -> dict[str, Any]:
        preferencias.salvar(**p.model_dump())
        return ler_config()

    # ---- Wi-Fi
    @app.post("/api/wifi/qr")
    def wifi_qr() -> dict[str, Any]:
        convite = wifi.novo_convite()
        tarefa = nova_tarefa("wifi", None, lambda progresso, cancelar: wifi.esperar_pareamento(
            convite, progresso, cancelar))
        return {**convite.publico(), "tarefa": tarefa}

    @app.post("/api/wifi/parear")
    def wifi_parear(p: PedidoWifi) -> dict[str, str]:
        if not p.codigo:
            raise HTTPException(422, "Informe o código de 6 dígitos")
        return {"resposta": adb.parear(p.endereco, p.codigo)}

    @app.post("/api/wifi/conectar")
    def wifi_conectar(p: PedidoWifi) -> dict[str, str]:
        return {"resposta": adb.conectar(p.endereco)}

    # ---- proteção Pix: certificados oficiais dos apps de banco
    @app.post("/api/certificados/registrar")
    def registrar_certificados(serial: str) -> dict[str, Any]:
        from celscan.analise import certificados

        alvo = serial
        ap = aparelhos.pronto(alvo)

        def rodar(progresso, _cancelar):
            progresso({"etapa": "certificados", "descricao": "Lendo certificados dos apps de banco", "detalhe": "",
                       "atual": None, "total": None, "estimativa_s": 10})
            return certificados.registrar_do_aparelho(ap)
        return nova_tarefa("certificados", alvo, rodar)

    # ---- tela quebrada: espelhar e copiar dados
    @app.get("/api/resgate")
    def guia_resgate() -> dict[str, Any]:
        return RESGATE

    @app.get("/api/espelho")
    def estado_espelho() -> dict[str, Any]:
        return {"disponivel": localizar_scrcpy() is not None, "ativas": espelhos.ativas()}

    @app.post("/api/espelho")
    def abrir_espelho(p: PedidoEspelho) -> dict[str, Any]:
        if p.modo != "otg":
            if not p.serial:
                raise HTTPException(422, "Escolha o aparelho")
            aparelhos.pronto(p.serial)
        gravacao = None
        if p.gravar and p.modo != "otg":
            nome = backup.nome_seguro(f"tela_{p.serial}_{time.strftime('%Y%m%d_%H%M%S')}.mp4")
            gravacao = str(backup.pasta_padrao() / "Gravações de tela" / nome)
        if p.compativel:
            opcoes = OpcoesEspelho.compativel(p.modo)
            opcoes.tela_desligada, opcoes.acordado, opcoes.gravar = p.tela_desligada, p.acordado, gravacao
        else:
            opcoes = OpcoesEspelho(
                modo=p.modo, tela_desligada=p.tela_desligada, acordado=p.acordado, gravar=gravacao,
                tamanho_max=p.tamanho_max, fps_max=p.fps_max, bitrate_mbps=p.bitrate_mbps,
                buffer_ms=p.buffer_ms, codec=p.codec, sem_audio=p.sem_audio,
            )
        if p.modo == "otg":
            aparelhos.pausa.set()  # o adb precisa soltar o celular para o modo mouse funcionar
            try:
                adb.run(["kill-server"], timeout=15)
            except adb.AdbErro:
                pass
        try:
            sessao = espelhos.abrir(p.serial, opcoes)
        except (EspelhoErro, ValueError) as e:
            aparelhos.pausa.clear()
            raise HTTPException(422, str(e))
        erro = espelhos.erro_inicial(sessao)
        if p.modo == "otg":
            def retomar() -> None:
                sessao.processo.wait()
                aparelhos.pausa.clear()
            threading.Thread(target=retomar, daemon=True).start()
        if erro:
            raise HTTPException(422, f"O espelhamento não abriu: {erro}")
        return {"ok": True, "modo": p.modo, "gravacao": gravacao}

    @app.post("/api/espelho/parar")
    def parar_espelho(p: PedidoEspelho) -> dict[str, bool]:
        return {"parado": espelhos.parar(p.serial if p.modo != "otg" else None)}

    @app.get("/api/ajustes")
    def listar_ajustes() -> dict[str, str]:
        return {k: v[0] for k, v in navegacao.AJUSTES.items()}

    @app.post("/api/ajustes/abrir")
    def abrir_ajuste(p: PedidoAjuste) -> dict[str, str]:
        ap = aparelhos.pronto(p.serial)
        try:
            return {"aberto": navegacao.abrir_ajuste(ap, p.ajuste)}
        except ValueError as e:
            raise HTTPException(422, str(e))

    # ---- atendimento: bateria antes, conferência depois, finalizar
    @app.get("/api/bateria")
    def bateria(serial: str) -> dict[str, Any]:
        return atendimento.bateria(aparelhos.pronto(serial))

    @app.post("/api/abrir-app")
    def abrir_app(p: PedidoApp) -> dict[str, str]:
        return {"aberto": atendimento.abrir_app(aparelhos.pronto(p.serial), p.pacote)}

    @app.post("/api/conferir")
    def conferir(p: PedidoConferir) -> list[dict[str, Any]]:
        return atendimento.conferir(aparelhos.pronto(p.serial), list(p.pacotes))

    @app.post("/api/finalizar")
    def finalizar(p: PedidoFinalizar) -> dict[str, Any]:
        ap = livre(p.serial)
        return {"feito": atendimento.finalizar(ap, p.desligar_depuracao)}

    # ---- balcão: ordens de serviço, pacotes e painel da loja
    @app.get("/api/servicos")
    def servicos_catalogo() -> dict[str, Any]:
        return balcao.catalogo()

    @app.post("/api/servicos/precos")
    def servicos_precos(p: PedidoPrecos) -> dict[str, Any]:
        cat = balcao.catalogo()
        desconhecidos = [k for k in p.precos if k not in cat]
        if desconhecidos or any(v < 0 for v in p.precos.values()):
            raise HTTPException(422, "Preço inválido ou serviço desconhecido")
        atuais = preferencias.ler().get("precos_servicos") or {}
        preferencias.salvar(precos_servicos={**atuais, **p.precos})
        return balcao.catalogo()

    @app.get("/api/ordens")
    def listar_ordens(status: str | None = None) -> list[dict[str, Any]]:
        return balcao.ordens(db.conectar(), status)

    @app.post("/api/ordens")
    def criar_ordem(p: PedidoOrdem) -> dict[str, Any]:
        con = db.conectar()
        cliente_id = None
        if p.cliente_nome:
            try:
                cliente_id = db.criar_cliente(con, p.cliente_nome, p.cliente_telefone, p.consentimento)
            except db.ConsentimentoNecessario as e:
                raise HTTPException(422, str(e))
        try:
            oid = balcao.criar_ordem(con, p.servicos, cliente_id, p.serial, p.aparelho, p.imei, p.observacoes, p.valor)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return balcao.ordem(con, oid) or {}

    @app.post("/api/ordens/{oid}/status")
    def status_ordem(oid: int, p: PedidoStatus) -> dict[str, Any]:
        con = db.conectar()
        try:
            if not balcao.mudar_status(con, oid, p.status, p.varredura_id):
                raise HTTPException(404, "Ordem não encontrada")
        except ValueError as e:
            raise HTTPException(422, str(e))
        return balcao.ordem(con, oid) or {}

    @app.post("/api/ordens/{oid}/retorno-feito")
    def retorno_feito(oid: int) -> dict[str, bool]:
        if not balcao.concluir_retorno(db.conectar(), oid):
            raise HTTPException(404, "Ordem não encontrada")
        return {"ok": True}

    @app.get("/api/historico/apps")
    def buscar_no_historico(q: str = Query(min_length=3, max_length=80)) -> list[dict[str, Any]]:
        return db.buscar_app(db.conectar(), q)

    @app.get("/api/apks-guardados")
    def listar_apks(serial: str) -> list[dict[str, Any]]:
        from celscan.acoes import apks
        from celscan.analise import iocs as iocs_mod
        return apks.listar(aparelhos.pronto(serial), iocs_mod.carregar(avisar=lambda m: None))

    @app.post("/api/apks-guardados/apagar")
    def apagar_apks(p: PedidoApagarApks) -> dict[str, Any]:
        from celscan.acoes import apks
        ap = livre(p.serial)
        try:
            res = apks.apagar(ap, p.caminhos)
        except ValueError as e:
            raise HTTPException(422, str(e))
        except OSError as e:
            raise HTTPException(409, str(e))
        db.registrar_acao(db.conectar(), p.serial, "apks_apagados", None, ", ".join(res["apagados"]),
                          res["quarentena_id"])
        return res

    @app.get("/api/ordens/{oid}/mensagem")
    def mensagem_ordem(oid: int, loja: str | None = None) -> dict[str, str]:
        o = balcao.ordem(db.conectar(), oid)
        if not o:
            raise HTTPException(404, "Ordem não encontrada")
        return balcao.mensagem_whatsapp(o, loja or "nossa loja")

    @app.get("/api/painel")
    def painel_loja() -> dict[str, Any]:
        return balcao.painel(db.conectar())

    @app.get("/api/painel/ordens.csv")
    def painel_csv() -> Response:
        return Response(balcao.csv_ordens(db.conectar()), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="ordens_celscan.csv"'})

    # ---- atualização automática (GitHub Releases, SHA-256 conferido)
    @app.get("/api/atualizacao")
    def atualizacao_verificar() -> dict[str, Any]:
        from celscan.core import atualizacao

        canal = preferencias.ler().get("canal_atualizacao", "beta")
        sozinho = bool(preferencias.ler().get("atualizar_sozinho"))
        try:
            return {"canal": canal, "automatica": sozinho, **atualizacao.verificar(canal)}
        except Exception as e:  # noqa: BLE001 — sem internet etc.: não é erro para o usuário
            return {"canal": canal, "disponivel": False, "motivo": f"não consegui verificar ({e.__class__.__name__})"}

    @app.post("/api/atualizacao/instalar")
    def atualizacao_instalar() -> dict[str, Any]:
        from celscan.core import atualizacao

        canal = preferencias.ler().get("canal_atualizacao", "beta")
        em_andamento = [t for t in tarefas.listar() if t.estado == "executando"]
        if em_andamento:  # o CelScan fecha para instalar: não pode derrubar um backup ou remoção no meio
            raise HTTPException(409, "Espere terminar o que está em andamento (varredura, backup, remoção) "
                                     "antes de atualizar.")
        info = atualizacao.verificar(canal)
        if not info.get("disponivel"):
            raise HTTPException(409, "Você já está na versão mais nova.")

        def rodar(progresso, cancelar):
            progresso({"etapa": "atualizacao", "descricao": f"Baixando a versão {info['versao']}",
                       "detalhe": f"{info.get('tamanho_mb', '?')} MB", "atual": None, "total": None,
                       "estimativa_s": 60})
            try:
                arq = atualizacao.baixar(info)
                atualizacao.instalar(arq)
            except atualizacao.ErroAtualizacao as e:
                raise RuntimeError(str(e)) from e
            threading.Timer(2.0, lambda: os._exit(0)).start()  # fecha para o instalador trocar os arquivos
            return {"instalando": info["versao"]}
        return nova_tarefa("atualizacao", None, rodar)

    # ---- iPhone (leitura por USB via libimobiledevice)
    @app.get("/api/ios/estado")
    def ios_estado() -> dict[str, Any]:
        from celscan.ios import mvt as ios
        if not ios.ferramentas_ok():
            return {"disponivel": False, "aparelhos": [],
                    "aviso": "Para ver iPhones, instale o libimobiledevice (idevice_id, ideviceinfo). "
                             "No Windows ele vem com o iTunes/Apple Devices."}
        try:
            udids = ios.aparelhos()
        except Exception as e:
            return {"disponivel": True, "aparelhos": [], "aviso": str(e)}
        aparelhos_ios = []
        for u in udids:
            try:
                aparelhos_ios.append({"udid": u, **ios.info(u)})
            except Exception as e:
                aparelhos_ios.append({"udid": u, "erro": str(e)})
        return {"disponivel": True, "aparelhos": aparelhos_ios}

    # ---- diagnóstico e limpeza segura
    @app.post("/api/diagnostico")
    def diagnostico(p: PedidoSerial) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            progresso({"etapa": "diagnostico", "descricao": "Lendo bateria, armazenamento, memória e IMEI",
                       "detalhe": "", "atual": None, "total": None, "estimativa_s": 30})
            return otimizacao.diagnostico(ap)
        return nova_tarefa("diagnostico", p.serial, rodar)

    @app.post("/api/desempenho")
    def teste_desempenho(p: PedidoSerial) -> dict[str, Any]:
        from celscan.acoes import desempenho

        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            return desempenho.testar(ap, progresso=progresso)
        return nova_tarefa("desempenho", p.serial, rodar)

    # ---- resgate sem depuração (modo Transferência de arquivos / MTP, só Windows)
    @app.get("/api/mtp/aparelhos")
    def mtp_aparelhos() -> dict[str, Any]:
        from celscan.acoes import mtp

        try:
            return mtp.listar()
        except mtp.MtpErro as e:
            raise HTTPException(504, str(e)) from e

    @app.post("/api/mtp/copiar")
    def mtp_copiar(p: PedidoMtp) -> dict[str, Any]:
        from celscan.acoes import mtp

        if not mtp.disponivel():
            raise HTTPException(409, "A cópia por Transferência de arquivos só funciona no Windows.")
        invalidas = [x for x in p.pastas if x not in mtp.PASTAS]
        if invalidas or not p.pastas:
            raise HTTPException(422, "Escolha ao menos uma das pastas listadas.")
        destino = backup.pasta_padrao() / backup.nome_seguro(f"{p.aparelho} (Transferência de arquivos)")

        def rodar(progresso, cancelar):
            progresso({"etapa": "mtp", "descricao": "Contando os arquivos no celular", "detalhe": "",
                       "atual": None, "total": None, "estimativa_s": None})
            try:
                return mtp.copiar(p.aparelho, p.armazenamento, p.pastas, destino, progresso, cancelar)
            except mtp.MtpErro as e:
                raise ValueError(str(e)) from e  # erro esperado: a mensagem aparece limpa para o usuário
        return nova_tarefa("mtp", None, rodar)

    @app.post("/api/correcoes/verificar")
    def correcoes_verificar(p: PedidoSerial) -> dict[str, Any]:
        from celscan.acoes import correcoes

        return correcoes.verificar(aparelhos.pronto(p.serial))

    @app.post("/api/correcoes/aplicar")
    def correcoes_aplicar(p: PedidoCorrecoes) -> dict[str, Any]:
        from celscan.acoes import correcoes

        ap = livre(p.serial)
        if not p.ids:
            raise HTTPException(422, "Escolha ao menos uma correção.")
        try:
            return correcoes.corrigir(ap, p.ids)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    # ---- Turbo: otimização avançada pelo PC (tudo reversível pelo Histórico)
    def _turbo(funcao, *args, **kw):
        try:
            return funcao(*args, **kw)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        except adb.AdbErro as e:
            raise HTTPException(502, f"O celular não respondeu: {e}") from e

    def _registrar_turbo(serial: str, texto: str, desfazer_id: str | None = None) -> None:
        db.registrar_acao(db.conectar(), serial, "otimizacao", None, texto, desfazer_id)

    @app.get("/api/turbo/ficha")
    def turbo_ficha(serial: str) -> dict[str, Any]:
        return _turbo(turbo.ficha, aparelhos.pronto(serial))

    @app.get("/api/turbo/calor")
    def turbo_calor(serial: str) -> dict[str, Any]:
        return _turbo(turbo.calor, aparelhos.pronto(serial))

    @app.post("/api/turbo/nota")
    def turbo_nota(p: PedidoSerial) -> dict[str, Any]:
        ap = livre(p.serial)
        return nova_tarefa("turbo_nota", p.serial, lambda progresso, _c: turbo.nota(ap, progresso))

    @app.get("/api/turbo/rede")
    def turbo_rede(serial: str) -> dict[str, Any]:
        return _turbo(turbo.rede, aparelhos.pronto(serial))

    @app.get("/api/turbo/ajustes")
    def turbo_ajustes(serial: str) -> dict[str, Any]:
        return _turbo(turbo.listar_ajustes, aparelhos.pronto(serial))

    @app.post("/api/turbo/ajustes")
    def turbo_aplicar(p: PedidoTurboAjustes) -> dict[str, Any]:
        r = _turbo(turbo.aplicar_ajustes, livre(p.serial), p.ids)
        ok = [x["titulo"] for x in r["resultado"] if x["ok"]]
        if ok:
            _registrar_turbo(p.serial, f"Turbo: {', '.join(ok)}", r["desfazer_id"])
        return r

    @app.post("/api/turbo/perfil")
    def turbo_perfil(p: PedidoTurboPerfil) -> dict[str, Any]:
        r = _turbo(turbo.aplicar_perfil, livre(p.serial), p.perfil)
        _registrar_turbo(p.serial, f"Perfil {turbo.PERFIS[p.perfil]['titulo']} aplicado", r["desfazer_id"])
        return r

    @app.get("/api/turbo/ram")
    def turbo_ram(serial: str) -> dict[str, Any]:
        return {**_turbo(turbo.comiloes, aparelhos.pronto(serial)), "modos": turbo.MODOS_RAM}

    @app.post("/api/turbo/ram/liberar")
    def turbo_ram_liberar(p: PedidoTurboRam) -> dict[str, Any]:
        r = _turbo(turbo.liberar_ram, livre(p.serial), p.pacotes, p.modo)
        _registrar_turbo(p.serial, f"RAM ({p.modo}): {len(p.pacotes)} app(s), liberou {r['liberou_mb'] or 0} MB",
                         r["desfazer_id"])
        return r

    @app.get("/api/turbo/compilacao")
    def turbo_compilacao_info(serial: str) -> dict[str, Any]:
        aparelhos.pronto(serial)
        return {"modos": {k: v[1] for k, v in turbo.MODOS_COMPILACAO.items()}, "escopos": turbo.ESCOPOS}

    @app.post("/api/turbo/compilar")
    def turbo_compilar(p: PedidoTurboCompilar) -> dict[str, Any]:
        ap = livre(p.serial)
        if p.escopo == "escolhidos":
            if not p.pacotes:
                raise HTTPException(422, "Escolha ao menos um app.")
            alvos = list(dict.fromkeys(p.pacotes))
        else:
            alvos = _turbo(turbo.alvos_compilacao, ap, p.escopo)
        alvos = [a for a in alvos if a not in set(p.excluir)]
        if not alvos:
            raise HTTPException(422, "Nenhum app para otimizar nesse grupo.")

        def rodar(progresso, cancelar):
            r = turbo.compilar_apps(ap, p.modo, alvos, progresso, cancelar)
            _registrar_turbo(p.serial, f"Otimização {p.modo}: {len(r['ok'])} de {r['total']} app(s) compilados")
            return r
        return nova_tarefa("turbo_compilar", p.serial, rodar)

    @app.post("/api/turbo/compilar/reset")
    def turbo_compilar_reset(p: PedidoTurboPacotes) -> dict[str, Any]:
        ap = livre(p.serial)
        return nova_tarefa("turbo_reset", p.serial, lambda _p, _c: turbo.resetar_compilacao(ap, p.pacotes))

    @app.get("/api/turbo/esquecidos")
    def turbo_esquecidos(serial: str, dias: int = Query(30, ge=3, le=365)) -> dict[str, Any]:
        return {"apps": _turbo(turbo.esquecidos, aparelhos.pronto(serial), dias), "dias": dias}

    @app.post("/api/turbo/dormir")
    def turbo_dormir(p: PedidoTurboDormir) -> dict[str, Any]:
        r = _turbo(turbo.dormir, livre(p.serial), p.pacotes, p.nivel)
        _registrar_turbo(p.serial, f"{sum(x['ok'] for x in r['apps'])} app(s) dormindo", r["desfazer_id"])
        return r

    @app.post("/api/turbo/segundo-plano")
    def turbo_segundo_plano(p: PedidoTurboSegundoPlano) -> dict[str, Any]:
        r = _turbo(turbo.segundo_plano, livre(p.serial), p.pacotes, p.permitir)
        acao = "liberados" if p.permitir else "proibidos"
        _registrar_turbo(p.serial, f"{len(p.pacotes)} app(s) {acao} em segundo plano", r["desfazer_id"])
        return r

    @app.get("/api/turbo/monitor")
    def turbo_monitor(serial: str, pacote: str | None = Query(None, max_length=200)) -> dict[str, Any]:
        return _turbo(turbo.monitor, aparelhos.pronto(serial), pacote or None)

    @app.get("/api/turbo/jogo")
    def turbo_jogo_info(serial: str, pacote: str) -> dict[str, Any]:
        return _turbo(turbo.jogo_info, aparelhos.pronto(serial), pacote)

    @app.post("/api/turbo/jogo")
    def turbo_jogo(p: PedidoTurboJogo) -> dict[str, Any]:
        r = _turbo(turbo.ajustar_jogo, livre(p.serial), p.pacote, p.modo, p.escala, p.fps)
        _registrar_turbo(p.serial, f"Modo de jogo ({p.modo}) em {p.pacote}", r["desfazer_id"])
        return r

    @app.post("/api/turbo/manutencao")
    def turbo_manutencao(p: PedidoTurboManutencao) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, _cancelar):
            titulo, desc, *_ = turbo.MANUTENCOES[p.id]
            progresso({"etapa": "manutencao", "descricao": titulo, "detalhe": desc, "atual": None, "total": None,
                       "estimativa_s": 120})
            r = turbo.manutencao(ap, p.id)
            if r["ok"]:
                _registrar_turbo(p.serial, titulo)
            return r
        return nova_tarefa("turbo_manutencao", p.serial, rodar)

    @app.get("/api/turbo/receita")
    def turbo_receita(serial: str) -> dict[str, Any]:
        return _turbo(turbo.receita, aparelhos.pronto(serial))

    @app.post("/api/turbo/receita/analisar")
    def turbo_analisar(p: PedidoAnalise) -> dict[str, Any]:
        """Mesma análise do GET, mas como tarefa: o andamento aparece em tempo real e não se perde ao trocar de
        tela (a análise lê a compilação de todos os apps e pode levar 1 minuto)."""
        ap = livre(p.serial)
        return nova_tarefa("turbo_analise", p.serial,
                           lambda progresso, _c: turbo.receita(ap, progresso, p.maximo, p.lite, p.ultra))

    @app.post("/api/turbo/receita")
    def turbo_aplicar_receita(p: PedidoTurboReceita) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, cancelar):
            r = turbo.aplicar_receita(ap, p.etapas, progresso, cancelar, medir=p.medir)
            ad = (r.get("antes_depois") or {}).get("total")
            ganho = f" · nota {ad['antes']} → {ad['depois']}" if ad else ""
            _registrar_turbo(p.serial, f"Receita sob medida: {sum(e['ok'] for e in r['etapas'])} etapa(s){ganho}")
            return r
        return nova_tarefa("turbo_receita", p.serial, rodar)

    @app.get("/api/turbo/config")
    def turbo_config(serial: str, ns: Literal["system", "secure", "global"] = "global",
                     filtro: str = Query("", max_length=60)) -> dict[str, Any]:
        return {"itens": _turbo(turbo.listar_config, aparelhos.pronto(serial), ns, filtro), "ns": ns}

    @app.post("/api/turbo/config")
    def turbo_config_editar(p: PedidoTurboConfig) -> dict[str, Any]:
        r = _turbo(turbo.editar_config, livre(p.serial), p.ns, p.chave, p.valor)
        _registrar_turbo(p.serial, f"Configuração {p.ns}/{p.chave}: {r['anterior']} → {r['atual']}", r["desfazer_id"])
        return r

    # ---- Faxina geral: apps inúteis da marca, anúncios, DNS e câmera
    @app.get("/api/faxina/apps")
    def faxina_apps(serial: str) -> dict[str, Any]:
        return _turbo(faxina.apps_da_marca, aparelhos.pronto(serial))

    @app.post("/api/faxina/apps")
    def faxina_remover(p: PedidoFaxinaApps) -> dict[str, Any]:
        ap = livre(p.serial)
        conhecidos = {a.pacote for lista in faxina.LISTAS.values() for a in lista}
        fora = [x for x in p.pacotes if x not in conhecidos]
        if fora:
            raise HTTPException(422, f"Fora da lista de apps seguros: {', '.join(fora[:5])}")

        def rodar(progresso, cancelar):
            r = faxina.remover_apps(ap, p.pacotes, progresso, cancelar)
            ok = sum(x["ok"] for x in r["apps"])
            if ok:
                _registrar_turbo(p.serial, f"Faxina: {ok} app(s) inúteis desativados")
            return r
        return nova_tarefa("faxina_apps", p.serial, rodar)

    @app.get("/api/faxina/dns")
    def faxina_dns(serial: str) -> dict[str, Any]:
        return _turbo(faxina.dns_atual, aparelhos.pronto(serial))

    @app.post("/api/faxina/dns")
    def faxina_definir_dns(p: PedidoDns) -> dict[str, Any]:
        if p.provedor and p.servidor:
            raise HTTPException(422, "Escolha um provedor da lista OU digite um servidor, não os dois.")
        r = _turbo(faxina.definir_dns, livre(p.serial), p.provedor, p.servidor)
        _registrar_turbo(p.serial, f"DNS privado: {r['servidor'] or 'automático'}", r["desfazer_id"])
        return r

    def auto_otimizar(serial: str) -> None:
        """Opcional (Configurações): otimiza sozinho quando o celular conecta, no máximo 1x a cada 20 h."""
        if not preferencias.ler().get("auto_otimizar"):
            return
        arq = config.DIR / "auto_otimizar.json"
        try:
            ultimos = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ultimos = {}
        if time.time() - float(ultimos.get(serial, 0)) < 20 * 3600:
            return
        time.sleep(4)  # deixa o aparelho terminar de subir a conexão
        if tarefas.ocupado(serial):
            return
        ap = adb.Aparelho(serial)

        def rodar(progresso, cancelar):
            rec = turbo.receita(ap, progresso)
            ids = [e["id"] for e in rec["etapas"] if e["marcada"] and e["id"] != "aviso_calor"]
            r = turbo.aplicar_receita(ap, ids, progresso, cancelar, medir=False)
            r["titulos"] = {e["id"]: e["titulo"] for e in rec["etapas"]}
            r["automatica"] = True
            ok = sum(e["ok"] for e in r["etapas"])
            _registrar_turbo(serial, f"Otimização automática ao conectar: {ok} de {len(r['etapas'])} etapa(s)")
            return r
        try:
            nova_tarefa("turbo_receita", serial, rodar)
        except HTTPException:
            return
        ultimos[serial] = time.time()
        try:
            arq.write_text(json.dumps(ultimos), encoding="utf-8")
        except OSError:
            pass

    aparelhos.ao_conectar = auto_otimizar

    @app.get("/api/vigia")
    def vigia_alertas(serial: str) -> dict[str, Any]:
        return {"alertas": aparelhos.vigia.lista(serial), "ligado": bool(preferencias.ler().get("vigiar", True))}

    # ---- marca da loja nos PDFs
    @app.post("/api/loja/logo")
    def loja_logo(p: PedidoLogo) -> dict[str, Any]:
        import base64

        from PIL import Image as PILImage
        try:
            dados = base64.b64decode(p.imagem.split(",", 1)[-1], validate=False)
            with PILImage.open(io.BytesIO(dados)) as im:
                im = im.convert("RGBA")
                im.thumbnail((600, 240))
                config.DIR.mkdir(parents=True, exist_ok=True)
                im.save(config.DIR / "logo_loja.png", "PNG")  # regravado: nunca guarda o arquivo enviado como veio
        except Exception as e:  # noqa: BLE001
            raise HTTPException(422, "Imagem inválida (use PNG ou JPG).") from e
        return {"ok": True}

    @app.delete("/api/loja/logo")
    def loja_logo_apagar() -> dict[str, Any]:
        (config.DIR / "logo_loja.png").unlink(missing_ok=True)
        return {"ok": True}

    # ---- modo desenvolvedor e conexão sem fio estável
    @app.get("/api/desenvolvedor/passos")
    def dev_passos(marca: str | None = None) -> dict[str, Any]:
        return {"passos": desenvolvedor.passos(marca)}

    @app.post("/api/desenvolvedor/abrir")
    def dev_abrir(p: PedidoTela) -> dict[str, Any]:
        return _turbo(desenvolvedor.abrir, aparelhos.pronto(p.serial), p.tela)

    @app.post("/api/desenvolvedor/ligar")
    def dev_ligar(p: PedidoSerial) -> dict[str, Any]:
        return _turbo(desenvolvedor.ligar, aparelhos.pronto(p.serial))

    @app.get("/api/sem-fio")
    def sem_fio_lista() -> dict[str, Any]:
        return {"conhecidos": [{"endereco": k, **v} for k, v in desenvolvedor.conhecidos().items()]}

    @app.post("/api/sem-fio/fixar")
    def sem_fio_fixar(p: PedidoSerial) -> dict[str, Any]:
        info = aparelhos.lista.get(p.serial) or {}
        return _turbo(desenvolvedor.deixar_sem_fio, aparelhos.pronto(p.serial),
                      f"{info.get('fabricante', '')} {info.get('modelo', '')}".strip())

    @app.post("/api/sem-fio/esquecer")
    def sem_fio_esquecer(p: PedidoEndereco) -> dict[str, Any]:
        desenvolvedor.esquecer(p.endereco)
        return {"ok": True}

    # ---- limpeza do WhatsApp
    @app.get("/api/whatsapp")
    def whatsapp_resumo(serial: str) -> dict[str, Any]:
        return _turbo(whatsapp.resumo, aparelhos.pronto(serial))

    @app.post("/api/whatsapp/limpar")
    def whatsapp_limpar(p: PedidoWhatsapp) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, _c):
            destino = backup.pasta_padrao() / f"{p.serial}-whatsapp-{time.strftime('%Y%m%d-%H%M%S')}" \
                if p.backup else None
            r = whatsapp.limpar(ap, p.tipos, p.dias, destino, progresso)
            _registrar_turbo(p.serial, f"WhatsApp: {len(r['apagados'])} arquivo(s) apagados"
                             + (f", cópia em {destino}" if destino else ""))
            return r
        return nova_tarefa("whatsapp", p.serial, rodar)

    # ---- antes e depois de formatar
    @app.get("/api/formatar/backups")
    def formatar_backups() -> dict[str, Any]:
        return {"backups": formatar.backups(), "pasta": str(backup.pasta_padrao())}

    @app.post("/api/formatar/backup")
    def formatar_backup(p: PedidoFormatarBackup) -> dict[str, Any]:
        ap = livre(p.serial)
        raiz = destino_backup(p.serial, None)

        def rodar(progresso, cancelar):
            raiz.mkdir(parents=True, exist_ok=True)
            progresso({"etapa": "listar", "descricao": "Procurando arquivos no celular", "detalhe": "", "atual": None,
                       "total": None, "estimativa_s": 20})
            arquivos = backup.listar(ap, list(backup.PADRAO))
            info = {k: v for k, v in aparelhos.lista.get(p.serial, {}).items() if isinstance(v, str)}
            r_arq = backup.copiar(ap, arquivos, raiz, progresso, cancelar, False, info)
            r_apps = formatar.backup_apps(ap, raiz, progresso, cancelar, p.max_mb)
            r_cont = formatar.backup_contatos(ap, raiz)
            (raiz / "apps_instalados.txt").write_text(backup.lista_de_apps(ap), encoding="utf-8")
            _registrar_turbo(p.serial, f"Backup para formatar: {r_arq.copiados + r_arq.pulados} arquivo(s), "
                                       f"{r_apps['apps']} app(s), {r_cont['contatos']} contato(s)")
            return {"pasta": str(raiz), "arquivos": r_arq.copiados + r_arq.pulados,
                    "falhas_arquivos": len(r_arq.falhas), **r_apps, **r_cont}
        return nova_tarefa("backup", p.serial, rodar)

    @app.post("/api/formatar/restaurar")
    def formatar_restaurar(p: PedidoRestaurar) -> dict[str, Any]:
        raiz = Path(p.pasta).expanduser().resolve()
        permitidas = [backup.pasta_padrao().resolve(), *pastas_liberadas]
        if not any(raiz == r or r in raiz.parents for r in permitidas) or not raiz.is_dir():
            raise HTTPException(403, "Escolha um backup feito pelo CelScan.")
        ap = livre(p.serial)

        def rodar(progresso, cancelar):
            r = formatar.restaurar(ap, raiz, p.arquivos, p.apps, p.contatos, progresso, cancelar)
            _registrar_turbo(p.serial, f"Restauração depois de formatar: {r['arquivos']} arquivo(s), "
                                       f"{r['apps']} app(s)")
            return r
        return nova_tarefa("restaurar_backup", p.serial, rodar)

    # ---- ponto de restauração
    @app.get("/api/pontos")
    def pontos_listar(serial: str) -> dict[str, Any]:
        return {"pontos": restauracao.listar(serial)}

    @app.post("/api/pontos")
    def pontos_criar(p: PedidoSerial) -> dict[str, Any]:
        ap = livre(p.serial)
        return nova_tarefa("ponto", p.serial, lambda progresso, _c: restauracao.criar(ap, "manual", progresso))

    @app.post("/api/pontos/restaurar")
    def pontos_restaurar(p: PedidoPonto) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, _c):
            r = restauracao.restaurar(ap, p.id, progresso)
            _registrar_turbo(p.serial, f"Ponto de restauração: {r['mudancas']} mudança(s) desfeitas")
            return r
        return nova_tarefa("restaurar", p.serial, rodar)

    # ---- primeiro uso guiado
    @app.get("/api/guia")
    def guia_conferir(serial: str) -> dict[str, Any]:
        return _turbo(guia.conferir, aparelhos.pronto(serial))

    # ---- privacidade: câmera, microfone e localização
    @app.get("/api/privacidade")
    def privacidade_ler(serial: str) -> dict[str, Any]:
        return _turbo(privacidade.ler_celular, aparelhos.pronto(serial))

    @app.post("/api/privacidade/revogar")
    def privacidade_revogar(p: PedidoRevogar) -> dict[str, Any]:
        r = _turbo(privacidade.revogar, livre(p.serial), p.pacote, p.sensor)
        if r.get("desfazer_id"):
            _registrar_turbo(p.serial, f"Privacidade: sem {p.sensor} para {p.pacote}", r["desfazer_id"])
        return r

    # ---- alerta de golpe (notificações e SMS)
    @app.get("/api/golpe")
    def golpe_verificar(serial: str) -> dict[str, Any]:
        from celscan.analise import iocs as iocs_mod
        try:
            base = iocs_mod.carregar(avisar=lambda *_a: None)
        except Exception:  # noqa: BLE001 - sem a lista, o resto da análise vale igual
            base = None
        return _turbo(golpe.verificar, aparelhos.pronto(serial), base)

    # ---- perfis de um toque
    @app.get("/api/perfis")
    def perfis_estado(serial: str) -> dict[str, Any]:
        return perfis.atual(serial)

    @app.post("/api/perfis")
    def perfis_aplicar(p: PedidoPerfil) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, cancelar):
            r = perfis.aplicar(ap, p.perfil, progresso, cancelar)
            _registrar_turbo(p.serial, f"Perfil {perfis.PERFIS[p.perfil]['titulo']} ligado")
            return r
        return nova_tarefa("perfil", p.serial, rodar)

    # ---- todos os apps do sistema (modo especialista): tirar, neutralizar, devolver
    @app.get("/api/sistema/apps")
    def sistema_apps(serial: str) -> dict[str, Any]:
        return _turbo(sistema.listar, aparelhos.pronto(serial))

    @app.post("/api/sistema/tirar")
    def sistema_tirar(p: PedidoTirarSistema) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, cancelar):
            res = []
            for n, pkg in enumerate(p.pacotes, 1):
                if cancelar.is_set():
                    break
                progresso({"etapa": "sistema", "descricao": "Tirando apps do sistema", "detalhe": pkg, "atual": n - 1,
                           "total": len(p.pacotes), "estimativa_s": 4 * (len(p.pacotes) - n + 1)})
                try:
                    res.append(sistema.tirar(ap, pkg, pausar=p.pausar, perigoso_ok=p.perigoso_ok))
                except (adb.AdbErro, ValueError) as e:
                    res.append({"pacote": pkg, "ok": False, "resultado": "falhou", "detalhe": str(e)[:150]})
            ok = sum(r["ok"] for r in res)
            _registrar_turbo(p.serial, f"Apps do sistema: {ok} de {len(res)} tirados/neutralizados")
            return {"apps": res}
        return nova_tarefa("sistema_tirar", p.serial, rodar)

    @app.post("/api/sistema/devolver")
    def sistema_devolver(p: PedidoPacoteSerial) -> dict[str, Any]:
        return _turbo(sistema.devolver, livre(p.serial), p.pacote)

    # ---- memória por modelo, relatórios da otimização e otimizar ao conectar
    @app.get("/api/compatibilidade")
    def compatibilidade() -> dict[str, Any]:
        from celscan.acoes import compat
        return {"modelos": compat.tabela()}

    @app.get("/api/turbo/relatorios")
    def turbo_relatorios(serial: str | None = None) -> dict[str, Any]:
        from celscan.relatorio import otimizacao_pdf
        return {"relatorios": otimizacao_pdf.listar(serial)}

    @app.get("/api/turbo/relatorio/{ident}.pdf")
    def turbo_relatorio_pdf(ident: str) -> Response:
        from celscan.relatorio import otimizacao_pdf
        try:
            d = otimizacao_pdf.ler(ident)
        except (ValueError, OSError) as e:
            raise HTTPException(404, "Relatório não encontrado.") from e
        return Response(otimizacao_pdf.gerar(d), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="otimizacao_{ident}.pdf"'})

    # ---- destravar app / reiniciar / devolver app de fábrica
    @app.post("/api/turbo/camera-nova")
    def turbo_camera_nova(p: PedidoCameraNova) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, _c):
            progresso({"etapa": "camera", "descricao": "Deixando a câmera como nova", "detalhe": "câmera e galeria",
                       "atual": None, "total": None, "estimativa_s": 180})
            r = faxina.camera_nova(ap, p.zerar)
            _registrar_turbo(p.serial, "Câmera como nova" + (" (configurações zeradas)" if p.zerar else ""))
            return r

        return nova_tarefa("camera_nova", p.serial, rodar)

    @app.post("/api/turbo/destravar-app")
    def turbo_destravar_app(p: PedidoPacoteSerial) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, _c):
            progresso({"etapa": "destravar", "descricao": "Destravando o app", "detalhe": p.pacote, "atual": None,
                       "total": None, "estimativa_s": 90})
            r = destravar.destravar_app(ap, p.pacote)
            if r["desfazer_id"]:
                _registrar_turbo(p.serial, f"Destravar {p.pacote}", r["desfazer_id"])
            return r
        return nova_tarefa("destravar", p.serial, rodar)

    @app.post("/api/caixa-preta/comecar")
    def caixa_comecar(p: PedidoSerial) -> dict[str, Any]:
        from celscan.acoes import caixa_preta

        return _turbo(caixa_preta.comecar, livre(p.serial))

    @app.post("/api/caixa-preta/terminar")
    def caixa_terminar(p: PedidoSerial) -> dict[str, Any]:
        from celscan.acoes import caixa_preta

        return _turbo(caixa_preta.terminar, livre(p.serial))

    @app.post("/api/turbo/reiniciar")
    def turbo_reiniciar(p: PedidoSerial) -> dict[str, Any]:
        _turbo(destravar.reiniciar, livre(p.serial))
        return {"ok": True}

    @app.post("/api/faxina/devolver")
    def faxina_devolver(p: PedidoPacoteSerial) -> dict[str, Any]:
        return _turbo(faxina.devolver, livre(p.serial), p.pacote)

    # ---- quem gasta a bateria / quem ocupa o espaço
    @app.get("/api/gastos/bateria")
    def gastos_bateria(serial: str) -> dict[str, Any]:
        return _turbo(gastos.bateria, aparelhos.pronto(serial))

    @app.post("/api/gastos/espaco")
    def gastos_espaco(p: PedidoSerial) -> dict[str, Any]:
        ap = livre(p.serial)
        return nova_tarefa("espaco", p.serial, lambda progresso, _c: gastos.espaco(ap, progresso))

    @app.post("/api/gastos/teste-bateria")
    def gastos_teste_bateria(p: PedidoTesteBateria) -> dict[str, Any]:
        ap = livre(p.serial)
        return nova_tarefa("teste_bateria", p.serial,
                           lambda progresso, cancelar: gastos.teste_descarga(ap, p.minutos, progresso, cancelar))

    @app.post("/api/gastos/apagar")
    def gastos_apagar(p: PedidoApagar) -> dict[str, Any]:
        ap = livre(p.serial)
        if not p.caminhos and not p.pasta_velha:
            raise HTTPException(422, "Nada escolhido para apagar.")
        if any(not gastos.seguro(c) for c in p.caminhos):
            raise HTTPException(422, "Só dá para apagar arquivos das pastas do usuário.")

        def rodar(progresso, _c):
            caminhos = list(p.caminhos) + (gastos.listar_velhos(ap, p.pasta_velha) if p.pasta_velha else [])
            destino = None
            if p.backup:
                from celscan.acoes import backup as bk
                destino = bk.pasta_padrao() / f"{p.serial}-espaco-{time.strftime('%Y%m%d-%H%M%S')}"
            r = gastos.apagar(ap, caminhos, destino, progresso)
            _registrar_turbo(p.serial, f"Espaço: {len(r['apagados'])} arquivo(s) apagado(s)"
                             + (f", cópia em {destino}" if destino else ""))
            return r
        return nova_tarefa("apagar", p.serial, rodar)

    # ---- modo flagrante (observa o celular em uso e pega quem age escondido)
    @app.post("/api/flagrante")
    def flagrante_iniciar(p: PedidoFlagrante) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, cancelar):
            r = flagrante.observar(ap, p.duracao_s, progresso, cancelar)
            _registrar_turbo(p.serial, f"Modo flagrante: {len(r['apps'])} app(s) apontado(s)")
            return r
        return nova_tarefa("flagrante", p.serial, rodar)

    # ---- blindagem pós-limpeza
    @app.get("/api/blindagem")
    def blindagem_estado(serial: str) -> dict[str, Any]:
        return _turbo(blindagem.estado, aparelhos.pronto(serial))

    @app.post("/api/blindagem")
    def blindagem_aplicar(p: PedidoBlindagem) -> dict[str, Any]:
        r = _turbo(blindagem.aplicar, livre(p.serial), p.itens)
        if r["desfazer_id"]:
            _registrar_turbo(p.serial, "Blindagem pós-limpeza", r["desfazer_id"])
        if r.get("desfazer_dns_id"):
            _registrar_turbo(p.serial, "DNS contra golpes", r["desfazer_dns_id"])
        return r

    @app.post("/api/faxina/camera")
    def faxina_camera(p: PedidoSerial) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, _cancelar):
            progresso({"etapa": "camera", "descricao": "Deixando a câmera mais rápida",
                       "detalhe": "compilando câmera e galeria", "atual": None, "total": None, "estimativa_s": 90})
            r = faxina.camera_rapida(ap)
            _registrar_turbo(p.serial, f"Câmera mais rápida ({len(r['apps'])} app(s))")
            return r
        return nova_tarefa("faxina_camera", p.serial, rodar)

    # ---- "é falso alarme": apps confiáveis marcados pelo técnico (presos à assinatura do app)
    @app.get("/api/confiaveis")
    def confiaveis_listar() -> dict[str, Any]:
        from celscan.analise import confianca
        return {"apps": [{"pacote": k, **v} for k, v in sorted(confianca.ler().items())]}

    @app.post("/api/confiaveis")
    def confiaveis_marcar(p: PedidoConfiavel) -> dict[str, Any]:
        from celscan.analise import confianca
        return {"pacote": p.pacote, **confianca.marcar(p.pacote, p.cert, p.nome)}

    @app.delete("/api/confiaveis/{pacote}")
    def confiaveis_desmarcar(pacote: str) -> dict[str, Any]:
        from celscan.analise import confianca
        if not confianca.desmarcar(pacote):
            raise HTTPException(404, "Esse app não estava marcado.")
        return {"ok": True}

    # ---- assinaturas de vírus offline (MalwareBazaar + listas próprias)
    @app.get("/api/assinaturas")
    def assinaturas_resumo() -> dict[str, Any]:
        from celscan.analise import assinaturas
        return assinaturas.resumo()

    @app.post("/api/assinaturas/atualizar")
    def assinaturas_atualizar() -> dict[str, Any]:
        from celscan.analise import assinaturas
        if not preferencias.chave_abusech():
            raise HTTPException(409, "Cadastre a chave gratuita do abuse.ch primeiro.")
        ok, msg = bases.atualizar("assinaturas", forcar=True)
        return {"ok": ok, "mensagem": msg, **assinaturas.resumo()}

    @app.post("/api/assinaturas/importar")
    def assinaturas_importar(p: PedidoAssinaturas) -> dict[str, Any]:
        from celscan.analise import assinaturas
        try:
            n = assinaturas.importar(p.nome, p.conteudo)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return {"importadas": n, **assinaturas.resumo()}

    @app.post("/api/otimizar-apps")
    def otimizar_apps(p: PedidoSerial) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            progresso({"etapa": "otimizar", "descricao": "Otimizando os apps (o Android recompila cada um)",
                       "detalhe": "pode levar de 5 a 30 minutos; o celular pode esquentar um pouco",
                       "atual": None, "total": None, "estimativa_s": 600})
            saida = otimizacao.compilar(ap)
            return {"saida": saida[-400:], "ok": "fail" not in saida.lower() and "error" not in saida.lower()}
        return nova_tarefa("otimizar_apps", p.serial, rodar)

    @app.get("/api/energia/modos")
    def energia_modos() -> list[dict[str, str]]:
        from celscan.acoes import energia

        return energia.modos()

    @app.post("/api/energia/reiniciar")
    def energia_reiniciar(p: PedidoReinicio) -> dict[str, Any]:
        from celscan.acoes import energia

        ap = livre(p.serial)
        try:
            return energia.reiniciar(ap, p.modo)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.post("/api/captura")
    def capturar_tela(p: PedidoSerial) -> dict[str, Any]:
        from celscan.acoes import captura

        ap = aparelhos.pronto(p.serial)
        try:
            return captura.capturar(ap, destino_backup(p.serial, None) / "Prints")
        except captura.CapturaErro as e:
            raise HTTPException(422, str(e)) from e
        except adb.AdbErro as e:
            raise HTTPException(502, f"Não foi possível tirar o print: {e}") from e

    @app.get("/api/autodiagnostico")
    def autodiagnostico() -> dict[str, Any]:
        """Confere a instalação do CelScan (ADB, componentes, pasta, banco, bases)."""
        from celscan.core import autodiagnostico as ad

        itens = ad.verificar()
        return {"itens": itens, "resumo": ad.resumo(itens)}

    @app.post("/api/na-tela")
    def app_na_tela(p: PedidoSerial) -> dict[str, Any]:
        """Qual app está na tela agora (para pegar no flagra quem abriu o pop-up)."""
        from celscan.acoes import na_tela

        ap = aparelhos.pronto(p.serial)
        try:
            x = na_tela.ler(ap)
        except adb.AdbErro as e:
            raise HTTPException(502, f"Não consegui ler a tela: {e}") from e
        if not x:
            raise HTTPException(422, "Não deu para identificar o app na tela. Desbloqueie o celular e tente de novo.")
        return x

    @app.post("/api/consumo")
    def consumo_dados(p: PedidoSerial) -> dict[str, Any]:
        """Internet gasta por app (móvel e Wi-Fi) desde a última carga completa."""
        from celscan.acoes import consumo

        ap = aparelhos.pronto(p.serial)
        try:
            return consumo.ler(ap)
        except adb.AdbErro as e:
            raise HTTPException(502, f"Não consegui ler o consumo: {e}") from e

    @app.post("/api/limpeza/cache")
    def limpar_cache(p: PedidoSerial) -> dict[str, Any]:
        ap = livre(p.serial)

        def rodar(progresso, cancelar):
            progresso({"etapa": "limpeza", "descricao": "Limpando o cache dos apps", "detalhe": "",
                       "atual": None, "total": None, "estimativa_s": 40})
            return {"liberado_mb": otimizacao.limpar_cache(ap)}
        return nova_tarefa("limpeza_cache", p.serial, rodar)

    # ---- apps esquecidos (CelScan Agente: instalado só durante a leitura)
    @app.post("/api/apps-esquecidos")
    def apps_esquecidos(p: PedidoEsquecidos) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        if not agente.disponivel():
            raise HTTPException(409, "O CelScan Agente não veio nesta instalação.")

        def rodar(progresso, cancelar):
            progresso({"etapa": "agente", "descricao": "Instalando o Agente temporário e lendo o uso dos apps",
                       "detalhe": "ele é removido no fim", "atual": None, "total": None, "estimativa_s": 20})
            try:
                return agente.apps_esquecidos(ap, p.dias)
            except agente.AgenteIndisponivel as e:
                raise RuntimeError(str(e)) from e
        return nova_tarefa("apps_esquecidos", p.serial, rodar)

    @app.post("/api/apps-esquecidos/remover")
    def remover_esquecidos(p: PedidoDebloat) -> dict[str, Any]:
        from celscan.acoes import remocao

        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            from celscan.config import LOJAS
            from celscan.core import parsers

            # quem instalou cada app: antes ia tudo como "de fora da loja" e o WhatsApp esquecido era
            # desinstalado DE VEZ, apagando as conversas. Agora app esquecido sai sempre mantendo os dados.
            instaladores = parsers.pacotes(ap.sh("pm list packages -i -3", timeout=60))
            con = db.conectar()
            feitos = []
            for i, pkg in enumerate(p.pacotes, 1):
                if cancelar.is_set():
                    break
                progresso({"etapa": "remocao", "descricao": "Removendo apps esquecidos (cópia na quarentena)",
                           "detalhe": pkg, "atual": i, "total": len(p.pacotes),
                           "estimativa_s": 5 * (len(p.pacotes) - i)})
                inst = (instaladores.get(pkg) or ("", None))[1]
                r = {"pacote": pkg, "motivos": ["app esquecido (não usado há muito tempo)"],
                     "loja": LOJAS.get(inst or ""), "manter_dados": True, "admins": []}
                ok, msg = remocao.remover(ap, r)
                if ok:
                    db.registrar_acao(con, p.serial, "remocao", pkg, f"app esquecido: {msg}", r.get("quarentena_id"))
                feitos.append({"pacote": pkg, "ok": ok, "mensagem": msg, "quarentena_id": r.get("quarentena_id")})
            return feitos
        return nova_tarefa("remocao", p.serial, rodar)

    @app.get("/api/debloat")
    def debloat_sugestoes(serial: str, nivel: str = "recomendado") -> dict[str, Any]:
        ap = aparelhos.pronto(serial)
        try:
            itens = otimizacao.sugestoes_debloat(ap, nivel)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"niveis": {k: v[2] for k, v in otimizacao.NIVEIS_DEBLOAT.items()}, "itens": itens}

    @app.post("/api/debloat")
    def debloat_desativar(p: PedidoDebloat) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            feitos = []
            for i, pkg in enumerate(p.pacotes, 1):
                if cancelar.is_set():
                    break
                progresso({"etapa": "debloat", "descricao": "Desativando apps pré-instalados", "detalhe": pkg,
                           "atual": i, "total": len(p.pacotes), "estimativa_s": 2 * (len(p.pacotes) - i)})
                r = sistema.tirar(ap, pkg)
                feitos.append({"pacote": pkg, "ok": r["ok"], "motivo": r["detalhe"], "resultado": r["resultado"]})
            con = db.conectar()
            ok = [f["pacote"] for f in feitos if f["ok"]]
            if ok:
                db.registrar_acao(con, p.serial, "otimizacao", None, f"{len(ok)} app(s) pré-instalados desativados")
            return feitos
        return nova_tarefa("debloat", p.serial, rodar)

    @app.post("/api/limpeza/lixo")
    def medir_lixo(p: PedidoSerial) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        itens = otimizacao.medir_lixo(ap)
        return {"itens": itens, "total_mb": sum(i["kb"] for i in itens) / 1024}

    @app.post("/api/limpeza/lixo/apagar")
    def apagar_lixo(p: PedidoLimpeza) -> dict[str, Any]:
        ap = livre(p.serial)
        try:
            return {"liberado_mb": otimizacao.limpar_lixo(ap, p.categorias)}
        except ValueError as e:
            raise HTTPException(422, str(e))

    # ---- recuperação de sobras (lixeira, miniaturas, mídia deixada nos apps) — sem root
    @app.get("/api/recuperacao/categorias")
    def categorias_recuperacao() -> dict[str, Any]:
        cats = {c: recuperacao.nome_categoria(c) for c in (*recuperacao.FONTES, *recuperacao.PASTAS_APP)}
        return {"categorias": cats, "padrao": list(recuperacao.PADRAO),
                "aviso": "Sem root não há recuperação de arquivos realmente apagados nem de mensagens do "
                         "WhatsApp. O CelScan resgata o que ainda está no aparelho: lixeira da galeria, "
                         "miniaturas e mídia que sobrou dentro dos apps."}

    @app.post("/api/recuperacao/procurar")
    def procurar_recuperacao(p: PedidoRecuperacao) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            progresso({"etapa": "listar", "descricao": "Procurando o que dá para recuperar", "detalhe": "",
                       "atual": None, "total": None, "estimativa_s": 25})
            arquivos = recuperacao.procurar(ap, p.categorias)
            return {"categorias": recuperacao.resumo(arquivos), "total_arquivos": len(arquivos),
                    "total_bytes": sum(a.tamanho for a in arquivos)}
        return nova_tarefa("recuperacao_procurar", p.serial, rodar)

    @app.post("/api/recuperacao/recuperar")
    def recuperar(p: PedidoRecuperacao) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        raiz = destino_backup(p.serial, p.destino)

        def rodar(progresso, cancelar):
            from dataclasses import asdict

            progresso({"etapa": "listar", "descricao": "Procurando o que dá para recuperar", "detalhe": "",
                       "atual": None, "total": None, "estimativa_s": 25})
            arquivos = recuperacao.procurar(ap, p.categorias)
            raiz.mkdir(parents=True, exist_ok=True)
            info = {k: v for k, v in aparelhos.lista.get(p.serial, {}).items() if isinstance(v, str)}
            return asdict(backup.copiar(ap, arquivos, raiz, progresso, cancelar, p.verificar, info,
                                        destino_de=recuperacao.destino_recuperado))
        return nova_tarefa("recuperacao", p.serial, rodar)

    pastas_liberadas: set[Path] = set()  # destinos escolhidos pelo técnico nesta sessão (para "Abrir pasta")

    def destino_backup(serial: str, destino: str | None) -> Path:
        if destino:
            escolhido = Path(destino).expanduser()
            pastas_liberadas.add(escolhido.resolve())
            return escolhido
        d = aparelhos.lista.get(serial, {})
        nome = backup.nome_seguro(f"{d.get('fabricante', '')} {d.get('modelo', '')} ({serial})".strip())
        return backup.pasta_padrao() / nome  # mesmo nome sempre: rodar de novo continua de onde parou

    @app.get("/api/backup/categorias")
    def categorias_backup(serial: str | None = None) -> dict[str, Any]:
        return {"categorias": {k: v[0] for k, v in backup.CATEGORIAS.items()}, "padrao": list(backup.PADRAO),
                "destino": str(destino_backup(serial, None)) if serial else str(backup.pasta_padrao())}

    @app.post("/api/backup/listar")
    def listar_backup(p: PedidoBackup) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)

        def rodar(progresso, cancelar):
            progresso({"etapa": "listar", "descricao": "Procurando arquivos no celular", "detalhe": "", "atual": None,
                       "total": None, "estimativa_s": 20})
            arquivos = backup.listar(ap, p.categorias)
            return {"categorias": backup.resumo_listagem(arquivos), "total_arquivos": len(arquivos),
                    "total_bytes": sum(a.tamanho for a in arquivos),
                    "destino": str(destino_backup(p.serial, p.destino))}
        return nova_tarefa("backup_listar", p.serial, rodar)

    @app.post("/api/backup/copiar")
    def copiar_backup(p: PedidoBackup) -> dict[str, Any]:
        ap = aparelhos.pronto(p.serial)
        raiz = destino_backup(p.serial, p.destino)

        def rodar(progresso, cancelar):
            from dataclasses import asdict

            progresso({"etapa": "listar", "descricao": "Procurando arquivos no celular", "detalhe": "", "atual": None,
                       "total": None, "estimativa_s": 20})
            arquivos = backup.listar(ap, p.categorias)
            raiz.mkdir(parents=True, exist_ok=True)
            (raiz / "apps_instalados.txt").write_text(backup.lista_de_apps(ap), encoding="utf-8")
            info = {k: v for k, v in aparelhos.lista.get(p.serial, {}).items() if isinstance(v, str)}
            return asdict(backup.copiar(ap, arquivos, raiz, progresso, cancelar, p.verificar, info))
        return nova_tarefa("backup", p.serial, rodar)

    @app.post("/api/abrir-pasta")
    def abrir_pasta(p: PedidoPasta) -> dict[str, bool]:
        alvo = Path(p.caminho).expanduser().resolve()
        permitidas = [backup.pasta_padrao().resolve(), config.DIR.resolve(), *pastas_liberadas]
        if not any(alvo == r or r in alvo.parents for r in permitidas):
            raise HTTPException(403, "Só abro pastas do CelScan")
        if alvo.exists() and not alvo.is_dir():
            # nunca "abrir" um arquivo: no Windows isso EXECUTA (ex.: um .exe vindo do backup da pasta Download)
            raise HTTPException(422, "Isso é um arquivo, não uma pasta")
        alvo.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(alvo)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(alvo)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"aberta": True}

    # ---- tempo real
    @app.websocket("/api/ws")
    async def tempo_real(ws: WebSocket) -> None:
        recebido = ws.query_params.get("t") or ""
        if not secrets.compare_digest(recebido.encode(), token.encode()):
            await ws.close(code=4401)
            return
        await ws.accept()
        fila: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def ouvinte(msg: dict[str, Any]) -> None:
            loop.call_soon_threadsafe(fila.put_nowait, msg)

        async def receber() -> None:  # percebe na hora quando a aba fecha
            try:
                while True:
                    await ws.receive_text()
            except (WebSocketDisconnect, RuntimeError):
                pass

        tarefas.ouvir(ouvinte)
        rx = asyncio.create_task(receber())
        try:
            await ws.send_json({"tipo": "estado", **estado()})
            # antes o laço só notava a desconexão na PRÓXIMA mensagem: abas fechadas ficavam penduradas
            # (ouvinte + fila crescendo) até alguma tarefa publicar algo
            while not rx.done():
                pegar = asyncio.ensure_future(fila.get())
                feito, _ = await asyncio.wait({pegar, rx}, return_when=asyncio.FIRST_COMPLETED)
                if pegar in feito:
                    await ws.send_json(pegar.result())
                else:
                    pegar.cancel()
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            rx.cancel()
            tarefas.parar_de_ouvir(ouvinte)

    # ---- interface (arquivos do React já compilados)
    if (WEB / "index.html").exists():
        # Injeta o token direto na página, para não depender de query-string nem sessionStorage
        # (em algumas versões do WebView2 do Windows o ?t= não chega ao JavaScript).
        @app.get("/", response_class=HTMLResponse)
        def raiz() -> str:
            html = (WEB / "index.html").read_text(encoding="utf-8")
            return html.replace("<head>", f'<head><script>window.__CELSCAN_TOKEN__="{token}";</script>', 1)

        app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    else:
        @app.get("/", response_class=HTMLResponse)
        def sem_interface() -> str:
            return ("<h1>CelScan</h1><p>A interface ainda não foi compilada. Rode <code>npm install && npm run "
                    "build</code> em <code>celscan/web</code>.</p>")

    @app.exception_handler(adb.AdbAusente)
    async def sem_adb(_r: Request, e: Exception) -> Response:
        return JSONResponse({"detail": "ADB não encontrado. Use o botão para baixar."}, status_code=503)

    return app


def pasta_web() -> Path:
    return WEB
