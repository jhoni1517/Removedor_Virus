import { ArrowLeft, ClipboardList, FileSearch, ScanLine, Settings, Smartphone } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, obterVarredura, type Tarefa, type Varredura } from "./api";
import ModoCliente from "./telas/ModoCliente";
import { useApp } from "./estado";
import Configuracoes from "./telas/Configuracoes";
import Balcao from "./telas/Balcao";
import Conectar from "./telas/Conectar";
import Fila from "./telas/Fila";
import Formatar from "./telas/Formatar";
import Historico from "./telas/Historico";
import Inicio from "./telas/Inicio";
import Modo from "./telas/Modo";
import Recuperar from "./telas/Recuperar";
import Resgate from "./telas/Resgate";
import Resultado from "./telas/Resultado";
import Turbo from "./telas/Turbo";
import Varrendo, { porcentagem } from "./telas/Varrendo";
import { Avisos } from "./ui";

const ATALHOS: [string, string][] = [
  ["Alt + 1…5", "Trocar de seção"], ["Ctrl + K", "Procurar um app no resultado"], ["Ctrl + Enter", "Iniciar a varredura"], ["?", "Mostrar esta lista"],
  ["Esc", "Fechar janelas e diálogos"], ["Tab / Shift + Tab", "Andar pelos botões"],
  ["Alt + D", "Abrir as Opções do desenvolvedor no celular"], ["Alt + M", "Modo compacto liga/desliga"],
  ["Alt + V", "Vários celulares (balcão)"],
];

function Atalhos({ fechar }: { fechar: () => void }) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") fechar(); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [fechar]);
  return (
    <div className="fixed inset-0 z-40 grid place-items-center bg-black/40 p-4" onMouseDown={(e) => { if (e.target === e.currentTarget) fechar(); }}>
      <div role="dialog" aria-modal="true" aria-labelledby="atalhos-titulo" className="entrar w-full max-w-sm rounded-xl border border-linha bg-superficie p-5 shadow-2xl">
        <h2 id="atalhos-titulo" className="mb-3 font-semibold">Atalhos do teclado</h2>
        <dl className="space-y-2 text-sm">
          {ATALHOS.map(([k, o]) => <div key={k} className="flex justify-between gap-4"><dt><kbd className="font-mono">{k}</kbd></dt><dd className="text-fraco">{o}</dd></div>)}
        </dl>
        <button autoFocus className="mt-4 w-full rounded-md border border-linha py-1.5 text-sm hover:bg-superficie-2" onClick={fechar}>Fechar</button>
      </div>
    </div>
  );
}

/** Aviso de fim da varredura: bipe curto (se ligado em Configurações) e título piscando com a janela em segundo plano. */
export function avisarFim(texto: string) {
  let som = false;
  try { som = localStorage.getItem("celscan-som") === "1"; } catch { /* sem storage */ }
  if (som) {
    try {
      const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (Ctx) {
        const ctx = new Ctx(), osc = ctx.createOscillator(), vol = ctx.createGain();
        osc.frequency.value = 880; vol.gain.setValueAtTime(0.15, ctx.currentTime);
        vol.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
        osc.connect(vol).connect(ctx.destination); osc.start(); osc.stop(ctx.currentTime + 0.35);
        osc.onended = () => { ctx.close().catch(() => undefined); };
      }
    } catch { /* sem áudio */ }
  }
  if (document.hidden) {
    const original = document.title;
    let n = 0;
    const id = window.setInterval(() => {
      document.title = n++ % 2 ? original : `✔ ${texto}`;
      if (!document.hidden || n > 40) { window.clearInterval(id); document.title = original; }
    }, 900);
  }
}

type Fluxo =
  | { tela: "conectar" }
  | { tela: "modo"; serial: string }
  | { tela: "varrendo"; tarefa: Tarefa<Varredura>; modo: string }
  | { tela: "resultado"; v: Varredura };
type Secao = "inicio" | "varredura" | "otimizar" | "recuperar" | "atendimentos" | "config";

// 4.0: começa pelo celular. As ferramentas técnicas ficam em "Ferramentas avançadas", fora do menu.
const SECOES: { id: Secao; nome: string; icone: typeof ScanLine }[] = [
  { id: "inicio", nome: "Celular", icone: Smartphone },
  { id: "varredura", nome: "Vírus", icone: ScanLine },
  { id: "recuperar", nome: "Arquivos", icone: FileSearch },
  { id: "atendimentos", nome: "Loja", icone: ClipboardList },
  { id: "config", nome: "Ajustes", icone: Settings },
];
const ABAS: Partial<Record<Secao, [string, string][]>> = {
  recuperar: [["apagados", "Fotos e arquivos apagados"], ["formatar", "Formatar sem perder nada"], ["quebrada", "Celular com tela quebrada"]],
  atendimentos: [["balcao", "Balcão"], ["fila", "Vários celulares"], ["historico", "Histórico"]],
};

function Abas({ secao, aba, mudar }: { secao: Secao; aba: string; mudar: (a: string) => void }) {
  const abas = ABAS[secao];
  if (!abas) return null;
  return (
    <div className="abas-secao" role="tablist">
      {abas.map(([id, nome]) => (
        <button key={id} role="tab" aria-selected={aba === id} onClick={() => mudar(id)}>{nome}</button>
      ))}
    </div>
  );
}

function Marca() {
  return (
    <div className="marca">
      <svg viewBox="0 0 24 24" className="h-6 w-6 shrink-0" aria-hidden>
        <rect x="5" y="1.5" width="14" height="21" rx="3.5" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="M9 13.5l2.2 2.2L15.5 10" fill="none" stroke="var(--acao)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="marca-nome nav-texto">CelScan</span>
    </div>
  );
}

function AvisoAtualizacao() {
  const { esperar, avisar } = useApp();
  const [info, setInfo] = useState<{ disponivel: boolean; versao?: string; tamanho_mb?: number; beta?: boolean; automatica?: boolean } | null>(null);
  const [baixando, setBaixando] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => api<typeof info>("/atualizacao").then(setInfo).catch(() => undefined), 3000);
    return () => clearTimeout(t);
  }, []);
  const { tarefas } = useApp();
  const rodando = Object.values(tarefas).some((t) => t.estado === "executando");
  useEffect(() => {
    // "Atualizar sozinho" (Configurações): instala ao abrir, mas nunca no meio de uma verificação/backup
    if (info?.disponivel && info.automatica && !rodando && !baixando) {
      avisar({ tipo: "info", texto: `Atualizando sozinho para a versão ${info.versao}...`, duracao: 8000 });
      atualizar();
    }
  }, [info?.disponivel, info?.automatica]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!info?.disponivel) return null;
  async function atualizar() {
    setBaixando(true);
    try {
      const t = await esperar(await api<Tarefa>("/atualizacao/instalar", { corpo: {} }));
      if (t.estado === "concluida") avisar({ tipo: "info", texto: "Instalando a nova versão. O CelScan vai fechar e abrir de novo.", duracao: 15000 });
      else avisar({ tipo: "erro", texto: t.erro ?? "Não consegui atualizar." });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setBaixando(false); }
  }
  return (
    <div className="rounded-md border border-destaque/40 bg-destaque-suave p-2 text-tinta" role="status">
      <p className="font-semibold">Versão {info.versao} disponível{info.beta ? " (beta)" : ""}</p>
      <button className="mt-1 underline disabled:opacity-50" onClick={atualizar} disabled={baixando}>
        {baixando ? "Baixando..." : `Atualizar (${info.tamanho_mb ?? "?"} MB)`}
      </button>
    </div>
  );
}

function Passos({ fluxo }: { fluxo: Fluxo }) {
  const atual = fluxo.tela === "conectar" ? 0 : fluxo.tela === "modo" ? 1 : fluxo.tela === "varrendo" ? 1 : 2;
  return (
    <ol className="passos" aria-label="Etapas">
      {["Conectar o celular", "Analisar", "Resolver e entregar o laudo"].map((n, i) => (
        <li key={n} className={i < atual ? "feito" : i === atual ? "atual" : ""} aria-current={i === atual ? "step" : undefined}>{n}</li>
      ))}
    </ol>
  );
}

export default function App() {
  const { estado, online, dispositivos, avisar, erroBackend, modelo, mudarModelo } = useApp();
  const dispositivosRef = useRef(dispositivos);
  dispositivosRef.current = dispositivos;
  useEffect(() => { try { document.documentElement.dataset.compacto = localStorage.getItem("celscan-compacto") ?? "0"; } catch { /* nada */ } }, []);
  const [secao, setSecaoBruta] = useState<Secao>("inicio");
  const [abas, setAbas] = useState<Record<string, string>>({ otimizar: "turbo", recuperar: "apagados", atendimentos: "balcao" });
  const setSecao = useCallback((s: Secao) => setSecaoBruta(s), []);
  const aba = abas[secao] ?? "";
  const mudarAba = (a: string) => setAbas((x) => ({ ...x, [secao]: a }));
  const [fluxo, setFluxo] = useState<Fluxo>({ tela: "conectar" });
  const [atalhos, setAtalhos] = useState(false);

  // Alt+1..5 muda de seção; "?" mostra os atalhos (fora de campos de texto)
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement | null;
      const digitando = alvo && (alvo.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(alvo.tagName));
      if (e.key === "?" && !digitando && !e.ctrlKey && !e.altKey) { e.preventDefault(); setAtalhos(true); return; }
      if (!e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "m") {
        e.preventDefault();
        const ligado = document.documentElement.dataset.compacto !== "1";
        document.documentElement.dataset.compacto = ligado ? "1" : "0";
        try { localStorage.setItem("celscan-compacto", ligado ? "1" : "0"); } catch { /* sem storage */ }
        return;
      }
      if (k === "d") {
        const d = dispositivosRef.current.find((x) => x.estado === "device");
        if (d) { e.preventDefault(); api("/desenvolvedor/abrir", { corpo: { serial: d.serial, tela: "desenvolvedor" } }).catch(() => undefined); }
        return;
      }
      if (k === "v") { e.preventDefault(); setSecao("atendimentos"); setAbas((a) => ({ ...a, atendimentos: "fila" })); return; }
      const i = Number(e.key) - 1;
      if (SECOES[i]) { e.preventDefault(); setSecao(SECOES[i].id); }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [setSecao]);

  const iniciar = useCallback(async (serial: string, modo: string) => {
    try {
      const t = await api<Tarefa<Varredura>>("/varreduras", { corpo: { serial, modo } });
      setFluxo({ tela: "varrendo", tarefa: t, modo });
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    }
  }, [avisar]);
  const aoTerminar = useCallback((v: Varredura) => {
    setFluxo({ tela: "resultado", v });
    avisarFim(`Análise pronta: nota ${v.nota}`);
  }, []);
  const aoCancelar = useCallback((erro: string) => {
    avisar({ tipo: "erro", texto: erro });
    setFluxo({ tela: "conectar" });
  }, [avisar]);
  const abrirHistorico = useCallback(async (id: number) => {
    try {
      setFluxo({ tela: "resultado", v: await obterVarredura(id) });
      setSecao("varredura");
    } catch (e) {
      avisar({ tipo: "erro", texto: `Não consegui abrir a varredura ${id}: ${(e as Error).message}` });
    }
  }, [avisar, setSecao]);

  const prontos = dispositivos.filter((d) => d.estado === "device");
  const { tarefas } = useApp();
  const varrendo = fluxo.tela === "varrendo"
    ? Math.max(1, porcentagem((tarefas[fluxo.tarefa.id] ?? fluxo.tarefa).progresso ?? {}, fluxo.modo, !!estado?.vt)) : 0;

  const telaVarredura = (
    fluxo.tela === "conectar" ? <Conectar onEscolher={(serial) => setFluxo({ tela: "modo", serial })} /> :
    fluxo.tela === "modo" ? <Modo serial={fluxo.serial} onIniciar={(m) => iniciar(fluxo.serial, m)}
      onVoltar={() => setFluxo({ tela: "conectar" })} onConfig={() => setSecao("config")} /> :
    fluxo.tela === "varrendo" ? <Varrendo tarefa={fluxo.tarefa} modo={fluxo.modo} onFim={aoTerminar} onCancelado={aoCancelar} /> :
    <Resultado v={fluxo.v} onNova={() => setFluxo({ tela: "conectar" })} />
  );
  const erro = erroBackend && (
    <div className="mb-4 rounded-lg border border-perigo/50 bg-perigo-suave p-3 text-sm text-perigo" role="alert">
      Não consegui falar com o CelScan ({erroBackend}). Feche e abra o programa. Se continuar, me mande o
      arquivo celscan.log da pasta .celscan\logs.
    </div>
  );
  const voltarPainel = (
    <button className="sair-modelo" onClick={() => mudarModelo("estudio")}>Voltar ao modo completo</button>
  );

  // Modo cliente: segunda tela, sem menus nem botões de ação.
  if (modelo === "cliente") {
    return (
      <div className="h-full overflow-auto">
        <main id="conteudo" className="bancada min-h-full px-6 py-8" tabIndex={-1}><ModoCliente /></main>
        {voltarPainel}
        <Avisos />{atalhos && <Atalhos fechar={() => setAtalhos(false)} />}
      </div>
    );
  }
  // Assistente: um passo por vez, só a varredura, botões grandes.
  if (modelo === "assistente") {
    return (
      <div className="h-full overflow-auto">
        <a href="#conteudo" className="pular-link">Pular para o conteúdo</a>
        <header className="assistente-topo"><Marca /><Passos fluxo={fluxo} /></header>
        <main id="conteudo" className="bancada assistente-corpo" tabIndex={-1}>{erro}{telaVarredura}</main>
        {voltarPainel}
        <Avisos />{atalhos && <Atalhos fechar={() => setAtalhos(false)} />}
      </div>
    );
  }

  const conteudo = (
    <>
      {erro}
      <Abas secao={secao} aba={aba} mudar={mudarAba} />
      {secao === "atendimentos" && aba === "balcao" && <Balcao />}
      {secao === "atendimentos" && aba === "fila" && <Fila />}
      {secao === "recuperar" && aba === "formatar" && <Formatar />}
      {secao === "atendimentos" && aba === "historico" && <Historico onAbrir={abrirHistorico} />}
      {secao === "otimizar" && (<>
        <button className="voltar-inicio" onClick={() => setSecao("inicio")}><ArrowLeft size={16} aria-hidden /> Voltar ao celular</button>
        <Turbo />
      </>)}
      {secao === "inicio" && <Inicio irPara={setSecao} />}
      {secao === "recuperar" && aba === "apagados" && <Recuperar />}
      {secao === "recuperar" && aba === "quebrada" && <Resgate />}
      {secao === "config" && <Configuracoes />}
      {secao === "varredura" && telaVarredura}
    </>
  );
  const status = (
    <p className="flex items-center gap-2">
      <span className={`inline-block h-2 w-2 rounded-full ${online ? "bg-ok" : "pulsar bg-atencao"}`} aria-hidden />
      {online ? (estado?.offline ? "Pronto (sem internet)" : "Pronto") : "Reconectando..."}
    </p>
  );

  // Revista (menu no topo) e Toque (barra embaixo): navegação horizontal.
  if (modelo === "revista" || modelo === "toque") {
    const barra = (
      <nav className={modelo === "revista" ? "nav-topo" : "nav-baixo"} aria-label="Seções">
        {modelo === "revista" && <Marca />}
        <ul>
          {SECOES.map((s) => {
            const Icone = s.icone;
            return (
              <li key={s.id}>
                <button onClick={() => setSecao(s.id)} aria-current={secao === s.id ? "page" : undefined}>
                  <Icone size={modelo === "toque" ? 24 : 16} aria-hidden /><span>{s.nome}</span>
                </button>
              </li>
            );
          })}
        </ul>
        {modelo === "revista" && <div className="nav-topo-status">{status}<AvisoAtualizacao /></div>}
      </nav>
    );
    return (
      <div className={`casca-${modelo} h-full`}>
        <a href="#conteudo" className="pular-link">Pular para o conteúdo</a>
        {modelo === "revista" && barra}
        <main id="conteudo" className="bancada" tabIndex={-1}>{conteudo}</main>
        {modelo === "toque" && barra}
        <Avisos />{atalhos && <Atalhos fechar={() => setAtalhos(false)} />}
      </div>
    );
  }

  return (
    <div className="casca">
      <a href="#conteudo" className="pular-link">Pular para o conteúdo</a>
      <header className="topo">
        <Marca />
        <nav aria-label="Seções">
          <ul>
            {SECOES.map((s) => (
              <li key={s.id}>
                <button onClick={() => setSecao(s.id)} aria-current={secao === s.id || (s.id === "inicio" && secao === "otimizar") ? "page" : undefined}>{s.nome}</button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="topo-status">
          {varrendo > 0 && secao !== "varredura" && (
            <button className="topo-andamento" onClick={() => setSecao("varredura")}>Vírus: {varrendo}%</button>
          )}
          <span className={`ponto ${online ? "ponto-ok" : "pulsar ponto-espera"}`} aria-hidden />
          <span>{prontos.length ? (prontos[0].fabricante ? `${prontos[0].fabricante} ${prontos[0].modelo}` : prontos[0].serial) + (prontos.length > 1 ? ` +${prontos.length - 1}` : "") : online ? "Sem celular" : "Reconectando…"}</span>
        </div>
      </header>
      <div className="topo-aviso"><AvisoAtualizacao /></div>
      <main id="conteudo" className="palco" tabIndex={-1}><div className="mx-auto max-w-5xl">{conteudo}</div></main>
      <footer className="rodape">versão {estado?.versao}</footer>
      <Avisos />{atalhos && <Atalhos fechar={() => setAtalhos(false)} />}
    </div>
  );
}
