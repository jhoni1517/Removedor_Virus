import { Camera, Cpu, Flame, Gamepad2, Gauge, MemoryStick, Moon, Rocket, Settings2, SlidersHorizontal, Sparkles, Trash2, Wifi, Wrench } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { api, urlApi, type Dispositivo, type Tarefa } from "../api";
import { useApp } from "../estado";
import Diagnostico, { PainelDebloat, PainelIPhone } from "./Diagnostico";
import { PainelBlindagem } from "./Blindagem";
import { PainelFlagrante } from "./Flagrante";
import { PainelBateria, PainelEspaco, PainelWhatsapp } from "./Gastos";
import { MonitorJogo } from "./Monitor";
import { EmAndamento, ProgressoTarefa, useUltimaTarefa } from "./Andamento";
import { PainelAtalhos, PainelGolpe, PainelGuia, PainelPerfis, PainelPontos, PainelPrivacidade, PainelVigia } from "./Extras";
import { num } from "../nomes";
import { Barra, Botao, Cartao, corNota, Miniatura, nomeApp, Titulo } from "../ui";

/* ---------------------------------------------------------------- tipos (espelham celscan/acoes/turbo.py) */
interface Ficha {
  nome?: string; fabricante?: string; android?: string; interface?: string | null; patch?: string; abi?: string;
  chip?: string; gpu?: string; vulkan?: string | null; kernel?: string; selinux?: string; nucleos?: number;
  ghz_max?: number; ram_gb?: number; ram_livre_gb?: number; ram_virtual_gb?: number | null; classe: string;
  tela: { resolucao?: string; hz_atual?: number; hz_max?: number; hdr: boolean };
  termico: { status?: number; status_nome?: string; cpu_c?: number | null }; bateria_c?: number | null;
  bateria_saude?: string; ligado_h?: number | null;
}
interface Nota { total: number | null; categorias: Record<string, { nota: number | null; detalhe: string }>; obs: string }
interface Calor {
  nivel: "normal" | "quente" | "travando"; texto: string; causas: string[]; dicas: string[]; bateria_c?: number | null;
  clusters: { cluster: string; atual_ghz: number; limite_ghz: number; maximo_ghz: number; limite_pct: number | null }[];
  top: { processo: string; cpu_pct: number }[];
}
interface Ajuste { id: string; grupo: string; titulo: string; descricao: string; aviso: string; reiniciar: boolean; suportado: boolean; motivo: string; ligado: boolean }
interface Perfil { id: string; titulo: string; descricao: string; ajustes: string[] }
interface Resultado { id: string; titulo: string; ok: boolean; motivo?: string; reiniciar?: boolean }
interface AppRam { pacote: string; mb: number; estado: string; protegido: boolean; liberavel: boolean }
interface Ram { apps: AppRam[]; livre_mb: number | null; total_gb: number | null; liberavel_mb: number; modos: Record<string, string> }
interface Esquecido { pacote: string; dias: number | null }
interface Rede {
  conectado: boolean; banda?: string; rssi_dbm?: number; sinal?: string; velocidade_mbps?: number; padrao?: string;
  ping_ms?: number; oscilacao_ms?: number; perda_pct?: number; dicas: string[];
}
interface Etapa { id: string; titulo: string; detalhe: string; marcada: boolean; recusada?: string }
interface Config { chave: string; valor: string; bloqueada: boolean }

const q = encodeURIComponent;
const NOMES_CAT: Record<string, string> = {
  fluidez: "Fluidez", processador: "Processador", memoria: "Memória", temperatura: "Temperatura",
  armazenamento: "Armazenamento", conexao: "Conexão com o PC",
};
const COR_CALOR = { normal: "border-ok/40 bg-ok-suave", quente: "border-atencao/40 bg-atencao-suave", travando: "border-perigo/40 bg-perigo-suave" };

function useAcao() {
  const { avisar } = useApp();
  const [ocupado, setOcupado] = useState("");
  async function rodar<T>(nome: string, f: () => Promise<T>): Promise<T | undefined> {
    setOcupado(nome);
    try { return await f(); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); return undefined; }
    finally { setOcupado(""); }
  }
  return { ocupado, rodar };
}

function Linha({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return <div className="flex justify-between gap-4 border-b border-linha/60 py-1.5 text-sm last:border-0">
    <span className="text-fraco">{rotulo}</span><span className="numeros text-right font-medium">{children}</span></div>;
}

function Cabeca({ icone, titulo, children }: { icone: ReactNode; titulo: string; children?: ReactNode }) {
  return (<>
    <h3 className="flex items-center gap-2 font-semibold">{icone} {titulo}</h3>
    {children && <p className="mt-1 text-sm text-fraco">{children}</p>}
  </>);
}

function Escolha<T extends string>({ opcoes, valor, mudar, rotulo }: { opcoes: [T, string][]; valor: T; mudar: (v: T) => void; rotulo: string }) {
  return (
    <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={rotulo}>
      {opcoes.map(([k, nome]) => (
        <button key={k} role="radio" aria-checked={valor === k} onClick={() => mudar(k)}
          className={`rounded-full border px-3 py-1 text-sm ${valor === k ? "border-destaque bg-destaque-suave text-destaque" : "border-linha"}`}>{nome}</button>
      ))}
    </div>
  );
}

function Marcador({ marcado, mudar, children, desativado = false }: { marcado: boolean; mudar: () => void; children: ReactNode; desativado?: boolean }) {
  return (
    <label className={`flex items-start gap-3 rounded-lg border border-linha p-3 text-sm ${desativado ? "opacity-50" : "cursor-pointer hover:bg-superficie-2"}`}>
      <input type="checkbox" className="mt-0.5" checked={marcado} disabled={desativado} onChange={mudar} />
      <span className="min-w-0 flex-1">{children}</span>
    </label>
  );
}

function alternar(s: Set<string>, id: string): Set<string> {
  const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n;
}

/* ---------------------------------------------------------------- ficha + nota */
function PainelFicha({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [f, setF] = useState<Ficha | null>(null);
  const [nota, setNota] = useState<Nota | null>(null);
  const [anterior, setAnterior] = useState<number | null>(null);
  useEffect(() => { setF(null); setNota(null); rodar("ficha", async () => setF(await api<Ficha>(`/turbo/ficha?serial=${q(d.serial)}`))); }, [d.serial]); // eslint-disable-line react-hooks/exhaustive-deps

  async function examinar() {
    await rodar("nota", async () => {
      const t = await esperar(await api<Tarefa<Nota>>("/turbo/nota", { corpo: { serial: d.serial } }));
      if (!t.resultado) return;
      if (nota?.total != null) setAnterior(nota.total);
      setNota(t.resultado);
      avisar({ tipo: "ok", texto: `Nota do celular: ${t.resultado.total ?? "?"} de 100.` });
    });
  }

  return (
    <Cartao className="p-5">
      <Cabeca icone={<Cpu size={18} aria-hidden />} titulo="Ficha do aparelho e nota">
        Tudo lido do próprio sistema. A nota é medida agora (processador, memória, fluidez, armazenamento): rode antes e depois de otimizar para comparar.
      </Cabeca>
      {!f && <p className="mt-3 text-sm text-fraco">{ocupado === "ficha" ? "Conferindo com o sistema..." : "Não foi possível ler a ficha."}</p>}
      {f && (
        <div className="mt-4 grid gap-6 md:grid-cols-2">
          <div>
            <Linha rotulo="Classe">{f.classe}</Linha>
            <Linha rotulo="Chip">{[f.chip, f.gpu].filter(Boolean).join(" · ") || "—"}</Linha>
            <Linha rotulo="Processador">{f.nucleos ? `${f.nucleos} núcleos` : "—"}{f.ghz_max ? ` · até ${num(f.ghz_max, 2)} GHz` : ""}</Linha>
            <Linha rotulo="RAM">{f.ram_gb ? `${num(f.ram_gb, 1)} GB` : "—"}{f.ram_livre_gb != null ? ` (${num(f.ram_livre_gb, 1)} livres)` : ""}{f.ram_virtual_gb ? ` + ${num(f.ram_virtual_gb, 1)} GB virtual` : ""}</Linha>
            <Linha rotulo="Tela">{f.tela.resolucao ?? "—"}{f.tela.hz_atual ? ` · ${f.tela.hz_atual} Hz` : ""}{f.tela.hz_max ? ` (máx ${f.tela.hz_max} Hz)` : ""}{f.tela.hdr ? " · HDR" : ""}</Linha>
            <Linha rotulo="Vulkan">{f.vulkan ?? "—"}</Linha>
            <Linha rotulo="Android">{f.android ?? "—"}{f.interface ? ` · ${f.interface}` : ""}</Linha>
          </div>
          <div>
            <Linha rotulo="Temperatura da CPU">{f.termico.cpu_c != null ? `${num(f.termico.cpu_c, 0)} °C` : "—"}</Linha>
            <Linha rotulo="Calor (Android)">{f.termico.status_nome ?? "—"}</Linha>
            <Linha rotulo="Bateria">{[f.bateria_saude, f.bateria_c != null ? `${num(f.bateria_c, 1)} °C` : null].filter(Boolean).join(" · ") || "—"}</Linha>
            <Linha rotulo="Kernel">{f.kernel ?? "—"}</Linha>
            <Linha rotulo="Patch de segurança">{f.patch ?? "—"}</Linha>
            <Linha rotulo="ABI · SELinux">{f.abi ?? "—"} · {f.selinux ?? "—"}</Linha>
            <Linha rotulo="Ligado há">{f.ligado_h != null ? (f.ligado_h >= 24 ? `${Math.floor(f.ligado_h / 24)} d ${Math.round(f.ligado_h % 24)} h` : `${num(f.ligado_h, 1)} h`) : "—"}</Linha>
          </div>
        </div>
      )}
      <div className="mt-4"><Botao onClick={examinar} disabled={!!ocupado}><Gauge size={15} aria-hidden /> {ocupado === "nota" ? "Examinando (≈30 s)..." : "Examinar meu celular"}</Botao></div>
      {nota && (
        <div className="mt-4">
          <p className="text-4xl font-bold numeros" style={{ color: nota.total != null ? corNota(nota.total) : undefined }}>
            {nota.total ?? "—"}<span className="text-base font-normal text-fraco"> de 100</span>
            {anterior != null && nota.total != null && <span className="ml-3 text-base font-medium text-fraco">antes: {anterior} ({nota.total - anterior >= 0 ? "+" : ""}{nota.total - anterior})</span>}
          </p>
          <div className="mt-3 space-y-3">
            {Object.entries(nota.categorias).map(([k, c]) => (
              <div key={k}>
                <div className="flex justify-between text-sm"><span className="font-medium">{NOMES_CAT[k] ?? k}</span><span className="numeros">{c.nota ?? "—"}</span></div>
                <Barra valor={c.nota ?? 0} total={100} />
                <p className="text-xs text-fraco">{c.detalhe}</p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-fraco">{nota.obs}</p>
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- faxina geral */
interface AppMarca { pacote: string; nome: string; grupo: string; explicacao: string; perde: string; ativo: boolean; marcado: boolean; neutralizado?: boolean }
interface Dns { modo: string; servidor: string | null; provedor: string | null; opcoes: { id: string; nome: string; servidor: string; descricao: string }[] }

function PainelFaxina({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [dns, setDns] = useState<Dns | null>(null);
  const [proprio, setProprio] = useState("");

  useEffect(() => { setDns(null); api<Dns>(`/faxina/dns?serial=${q(d.serial)}`).then(setDns).catch(() => undefined); }, [d.serial]);

  async function mudarDns(provedor: string | null, servidor?: string) {
    await rodar("dns", async () => {
      const r = await api<{ ok: boolean; servidor: string | null; obs: string }>("/faxina/dns", { corpo: { serial: d.serial, provedor, servidor: servidor ?? null } });
      avisar({ tipo: r.ok ? "ok" : "erro", texto: r.ok ? (r.servidor ? `Bloqueio de anúncios ligado (${r.servidor}). ${r.obs}` : "DNS de volta ao automático.") : "O Android não aceitou o DNS." });
      setDns(await api<Dns>(`/faxina/dns?serial=${q(d.serial)}`));
    });
  }
  async function camera() {
    await rodar("camera", async () => {
      const t = await esperar(await api<Tarefa<{ apps: { pacote: string }[]; dica: string | null; obs: string }>>("/faxina/camera", { corpo: { serial: d.serial } }));
      const r = t.resultado;
      if (r) avisar({ tipo: "ok", texto: `${r.apps.length} app(s) de câmera/galeria otimizados. ${r.dica ?? r.obs}` });
    });
  }

  return (
    <Cartao className="p-5">
      <Cabeca icone={<Trash2 size={18} aria-hidden />} titulo="Anúncios e câmera">
        Bloqueio de propaganda em todos os apps (sem instalar nada) e conserto da câmera travando. Os apps de fábrica ficam na aba Apps do sistema.
      </Cabeca>
      {dns && (
        <div className="mt-4">
          <p className="text-sm font-semibold">Bloqueio de anúncios (DNS privado, sem app e sem VPN)</p>
          <p className="text-sm text-fraco">Agora: {dns.servidor ? <b>{dns.servidor}</b> : "automático (sem bloqueio)"}. Vale no Wi-Fi e nos dados móveis, não gasta bateria. Não bloqueia anúncio do YouTube.</p>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {dns.opcoes.map((o) => (
              <button key={o.id} onClick={() => mudarDns(o.id)} disabled={!!ocupado}
                className={`rounded-lg border p-3 text-left text-sm disabled:opacity-50 ${dns.provedor === o.id ? "border-ok bg-ok-suave" : "border-linha hover:bg-superficie-2"}`}>
                <span className="block font-semibold">{o.nome}{dns.provedor === o.id ? " · ligado" : ""}</span><span className="text-fraco">{o.descricao}</span>
              </button>
            ))}
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            <input value={proprio} onChange={(e) => setProprio(e.target.value)} placeholder="servidor próprio (ex.: abc123.dns.nextdns.io)" aria-label="Servidor DNS próprio"
              className="min-w-56 flex-1 rounded-md border border-linha bg-superficie px-3 py-1.5 font-mono text-sm" />
            <Botao onClick={() => mudarDns(null, proprio.trim())} disabled={!!ocupado || !proprio.trim()}>Usar este</Botao>
            <Botao variante="fantasma" onClick={() => mudarDns(null)} disabled={!!ocupado || !dns.servidor}>Voltar ao automático</Botao>
          </div>
        </div>
      )}
      <div className="mt-6">
        <p className="text-sm font-semibold">Câmera travando</p>
        <p className="text-sm text-fraco">Compila câmera e galeria por completo, limpa o cache delas e reinicia a câmera. Também avisa se o armazenamento cheio é a causa.</p>
        <Botao className="mt-2" onClick={camera} disabled={!!ocupado}><Camera size={15} aria-hidden /> {ocupado === "camera" ? "Otimizando a câmera..." : "Deixar a câmera mais rápida"}</Botao>
      </div>
    </Cartao>
  );
}

/* ---------------------------------------------------------------- apps do sistema (debloat) */
function PainelAppsSistema({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [dados, setDados] = useState<{ marca: string; grupos: Record<string, string>; apps: AppMarca[] } | null>(null);
  const [escolhidos, setEscolhidos] = useState<Set<string>>(new Set());
  const [feito, setFeito] = useState(false);
  const [falhas, setFalhas] = useState<{ nome: string; motivo: string }[]>([]);

  async function carregar() {
    await rodar("carregar", async () => {
      const a = await api<{ marca: string; grupos: Record<string, string>; apps: AppMarca[] }>(`/faxina/apps?serial=${q(d.serial)}`);
      setDados(a); setEscolhidos(new Set(a.apps.filter((x) => x.marcado && x.ativo).map((x) => x.pacote)));
    });
  }
  useEffect(() => { setDados(null); setFeito(false); carregar(); }, [d.serial]); // eslint-disable-line react-hooks/exhaustive-deps

  async function remover() {
    await rodar("remover", async () => {
      const t = await esperar(await api<Tarefa<{ apps: { pacote: string; ok: boolean; motivo: string; resultado?: string }[] }>>("/faxina/apps", { corpo: { serial: d.serial, pacotes: [...escolhidos] } }));
      if (t.estado !== "concluida") throw new Error(t.erro ?? "A remoção não terminou.");
      const lista = t.resultado?.apps ?? [];
      const ok = lista.filter((x) => x.ok).length;
      const nomes = Object.fromEntries((dados?.apps ?? []).map((a) => [a.pacote, a.nome]));
      setFalhas(lista.filter((x) => !x.ok).map((x) => ({ nome: nomes[x.pacote] ?? x.pacote, motivo: x.motivo })));
      const neutros = lista.filter((x) => x.resultado === "neutralizado").length;
      avisar({ tipo: ok === lista.length ? "ok" : "erro", duracao: 10000, texto: ok === lista.length
        ? `${ok - neutros} app(s) removidos${neutros ? ` e ${neutros} neutralizado(s) (o sistema não deixou tirar, mas não rodam, não notificam e não usam internet escondido)` : ""}. Tudo conferido no celular.`
        : `${ok} de ${lista.length} app(s) resolvidos. Veja abaixo por que os outros não saíram.` });
      setFeito(true);
    });
    await carregar();
  }
  async function devolver(a: AppMarca) {
    await rodar(a.pacote, async () => {
      const r = await api<{ ok: boolean }>("/sistema/devolver", { corpo: { serial: d.serial, pacote: a.pacote } });
      avisar({ tipo: r.ok ? "ok" : "erro", texto: r.ok ? `${a.nome} voltou.` : `O Android não devolveu ${a.nome}. Tente pelo Histórico.` });
    });
    await carregar();
  }
  async function reiniciar() {
    if (!window.confirm("Reiniciar o celular agora?")) return;
    await rodar("reiniciar", async () => { await api("/turbo/reiniciar", { corpo: { serial: d.serial } }); avisar({ tipo: "ok", texto: "Reiniciando. Ele volta para a lista em cerca de 1 minuto." }); });
  }

  const ativos = dados?.apps.filter((a) => a.ativo) ?? [];
  const fora = dados?.apps.filter((a) => !a.ativo) ?? [];
  const grupos = dados ? Object.keys(dados.grupos).filter((g) => ativos.some((a) => a.grupo === g)) : [];
  const marcarGrupo = (g: string, sim: boolean) => setEscolhidos((s) => {
    const n = new Set(s);
    ativos.filter((a) => a.grupo === g).forEach((a) => (sim ? n.add(a.pacote) : n.delete(a.pacote)));
    return n;
  });
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Trash2 size={18} aria-hidden />} titulo="Apps do sistema">
        Tira a propaganda e os apps que vieram de fábrica. Nada é apagado de verdade: cada app volta com um clique aqui embaixo.
      </Cabeca>
      {!dados && <p className="mt-3 text-sm text-fraco">{ocupado ? "Lendo os apps do celular..." : "Não foi possível ler os apps."}</p>}
      {dados && (<>
        <p className="mt-3 text-sm"><b>{ativos.length}</b> app(s) de fábrica podem sair{fora.length ? ` · ${fora.length} já removido(s)` : ""}.</p>
        {ativos.length === 0 && <p className="mt-2 text-sm text-ok">A interface já está limpa.</p>}
        {grupos.map((g) => {
          const doGrupo = ativos.filter((a) => a.grupo === g);
          const todos = doGrupo.every((a) => escolhidos.has(a.pacote));
          return (
            <div key={g} className="mt-5">
              <div className="mb-2 flex items-center justify-between gap-3">
                <p className="text-sm font-semibold">{dados.grupos[g]} <span className="font-normal text-fraco">({doGrupo.length})</span></p>
                <button className="text-sm text-destaque" onClick={() => marcarGrupo(g, !todos)}>{todos ? "Desmarcar" : "Marcar todos"}</button>
              </div>
              <div className="space-y-2">
                {doGrupo.map((a) => (
                  <Marcador key={a.pacote} marcado={escolhidos.has(a.pacote)} mudar={() => setEscolhidos(alternar(escolhidos, a.pacote))}>
                    <span className="font-medium">{a.nome}</span>
                    <span className="block text-fraco">{a.explicacao}</span>
                    {a.perde && <span className="block text-xs text-atencao">Você perde: {a.perde}</span>}
                  </Marcador>
                ))}
              </div>
            </div>
          );
        })}
        {ativos.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            <Botao variante="primario" onClick={remover} disabled={!!ocupado || escolhidos.size === 0}>{ocupado === "remover" ? "Removendo..." : `Remover ${escolhidos.size} app(s)`}</Botao>
            {feito && <Botao onClick={reiniciar} disabled={!!ocupado}>Reiniciar o celular</Botao>}
          </div>
        )}
        {falhas.length > 0 && (
          <div className="mt-4 rounded-md border border-perigo/50 p-3 text-sm">
            <p className="font-semibold text-perigo">Não saíram ({falhas.length})</p>
            <ul className="mt-1 space-y-1">{falhas.map((f) => <li key={f.nome}><b>{f.nome}</b>: <span className="text-fraco">{f.motivo}</span></li>)}</ul>
          </div>
        )}
        <OutrosDeFabrica d={d} curados={new Set(dados.apps.map((a) => a.pacote))} aoMudar={carregar} />
        <TodosDoSistema d={d} aoMudar={carregar} />
        {fora.length > 0 && (
          <div className="mt-6">
            <p className="mb-2 text-sm font-semibold">Já removidos</p>
            <ul className="divide-y divide-linha text-sm">
              {fora.map((a) => (
                <li key={a.pacote} className="flex items-center justify-between gap-3 py-1.5">
                  <span>{a.nome}{a.neutralizado ? <span className="ml-2 text-xs text-atencao">neutralizado</span> : null}</span>
                  <Botao variante="fantasma" onClick={() => devolver(a)} disabled={!!ocupado}>{ocupado === a.pacote ? "..." : "Devolver"}</Botao>
                </li>
              ))}
            </ul>
          </div>
        )}
      </>)}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- calor */
function PainelCalor({ d }: { d: Dispositivo }) {
  const { ocupado, rodar } = useAcao();
  const [c, setC] = useState<Calor | null>(null);
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Flame size={18} aria-hidden />} titulo="Calor e lentidão">Descobre o que está esquentando ou travando o celular agora.</Cabeca>
      <Botao className="mt-3" onClick={() => rodar("calor", async () => setC(await api<Calor>(`/turbo/calor?serial=${q(d.serial)}`)))} disabled={!!ocupado}>
        {ocupado ? "Analisando..." : c ? "Analisar de novo" : "Analisar"}
      </Botao>
      {c && (
        <div className="mt-4 space-y-3">
          <p className={`rounded-lg border p-3 text-sm font-medium ${COR_CALOR[c.nivel]}`}>{c.texto}</p>
          {c.causas.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">{c.causas.map((x) => <li key={x}>{x}</li>)}</ul>}
          {c.clusters.length > 0 && (
            <div className="grid gap-2 sm:grid-cols-3">
              {c.clusters.map((k) => (
                <div key={k.cluster} className="rounded-lg border border-linha p-2 text-xs">
                  <p className="font-mono text-fraco">{k.cluster}</p>
                  <p className="numeros">agora {num(k.atual_ghz, 2)} GHz</p>
                  <p className="numeros">limite {num(k.limite_ghz, 2)} de {num(k.maximo_ghz, 2)} GHz {k.limite_pct != null && k.limite_pct < 90 && <span className="text-atencao">({k.limite_pct}%)</span>}</p>
                </div>
              ))}
            </div>
          )}
          {c.dicas.length > 0 && <div className="text-sm"><p className="font-medium">O que fazer</p><ul className="list-disc pl-5 text-fraco">{c.dicas.map((x) => <li key={x}>{x}</li>)}</ul></div>}
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- receita */
interface Analise { etapas: Etapa[]; problemas?: Problema[]; bons?: string[]; reiniciar?: boolean }
interface EtapaFeita { id: string; ok: boolean; detalhe?: string }
interface Aplicacao { etapas: EtapaFeita[]; antes_depois?: AntesDepois; depois?: { problemas: Problema[]; bons: string[] }; relatorio_id?: string; titulos?: Record<string, string>; automatica?: boolean }
const GRAV: Record<string, [string, string]> = { critica: ["crítico", "text-perigo"], alta: ["alto", "text-perigo"], media: ["médio", "text-atencao"], baixa: ["baixo", "text-fraco"] };

function ItemProblema({ p }: { p: Problema }) {
  const [rotulo, cor] = GRAV[p.gravidade] ?? ["", "text-fraco"];
  return (
    <li className={`rounded-md border p-3 text-sm ${p.gravidade === "critica" ? "border-perigo/60" : "border-linha"}`}>
      <span className={`mr-2 text-xs font-semibold uppercase ${cor}`}>{rotulo}</span>
      <span className="font-medium">{p.titulo}</span>
      <span className="block numeros text-fraco">{p.prova}</span>
      <span className="block">{p.conserto}</span>
    </li>
  );
}
interface Problema { id: string; gravidade: "critica" | "alta" | "media" | "baixa"; titulo: string; prova: string; conserto: string; etapas: string[]; marcar: boolean }
interface Diferenca { antes: number; depois: number; pontos: number; ganho_pct: number | null }
interface AntesDepois { total: Diferenca | null; categorias: Record<string, Diferenca>; obs: string }

function PainelReceita({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  // análise e otimização são tarefas do programa: continuam rodando e o resultado aparece mesmo trocando de tela
  const analise = useUltimaTarefa<Analise>(d.serial, "turbo_analise");
  const aplicacao = useUltimaTarefa<Aplicacao>(d.serial, "turbo_receita");
  const res = analise?.estado === "concluida" ? analise.resultado : null;
  const etapas = res?.etapas ?? null;
  const problemas = res?.problemas ?? [];
  const reiniciar = !!res?.reiniciar;
  const analisando = analise?.estado === "executando";
  const otimizando = aplicacao?.estado === "executando";
  const aplicado = aplicacao?.estado === "concluida" && (aplicacao.criada ?? 0) > (analise?.criada ?? 0);
  const ad = aplicado ? aplicacao?.resultado?.antes_depois ?? null : null;
  const feito = aplicado ? aplicacao?.resultado ?? null : null;
  const titulos: Record<string, string> = { ...(feito?.titulos ?? {}), ...Object.fromEntries((etapas ?? []).map((e) => [e.id, e.titulo])) };
  const depois = feito?.depois;
  const resolvidos = depois ? problemas.filter((p) => !depois.problemas.some((q) => q.id === p.id)) : [];
  const [marcadas, setMarcadas] = useState<Set<string>>(new Set());
  useEffect(() => { if (res) setMarcadas(new Set(res.etapas.filter((e) => e.marcada).map((e) => e.id))); }, [analise?.id, res]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (analise?.estado === "erro") avisar({ tipo: "erro", texto: analise.erro ?? "A análise falhou." }); }, [analise?.id, analise?.estado]); // eslint-disable-line react-hooks/exhaustive-deps

  async function montar(nivel: "normal" | "lite" | "ultra" = "normal") {
    await rodar("montar", async () => { await api<Tarefa<Analise>>("/turbo/receita/analisar", { corpo: { serial: d.serial, lite: nivel === "lite", ultra: nivel === "ultra" } }).then(esperar); });
  }
  async function reiniciarAgora() {
    if (!window.confirm("Reiniciar o celular agora? Vários ajustes só valem depois disso. Quando ele voltar, o CelScan analisa de novo sozinho.")) return;
    await rodar("reiniciar", async () => {
      await api("/turbo/reiniciar", { corpo: { serial: d.serial } });
      try { localStorage.setItem(`celscan-reanalisar-${d.serial}`, String(Date.now())); } catch { /* sem armazenamento */ }
      avisar({ tipo: "ok", texto: "Reiniciando. Quando ele voltar, a análise roda sozinha para conferir." });
    });
  }
  // voltou do reinício: analisa de novo sozinho (o "reiniciar" pendente some e os ajustes que dependiam disso aparecem)
  useEffect(() => {
    let marca: string | null = null;
    try { marca = localStorage.getItem(`celscan-reanalisar-${d.serial}`); } catch { marca = null; }
    if (!marca || d.estado !== "device" || analisando || otimizando) return;
    if (Date.now() - Number(marca) > 30 * 60 * 1000) { try { localStorage.removeItem(`celscan-reanalisar-${d.serial}`); } catch { /* nada */ } return; }
    if (Date.now() - Number(marca) < 20000) return; // ainda reiniciando
    try { localStorage.removeItem(`celscan-reanalisar-${d.serial}`); } catch { /* nada */ }
    montar();
  }, [d.serial, d.estado]); // eslint-disable-line react-hooks/exhaustive-deps
  async function aplicar() {
    await rodar("aplicar", async () => {
      const t = await esperar(await api<Tarefa<Aplicacao>>("/turbo/receita", { corpo: { serial: d.serial, etapas: [...marcadas].filter((x) => x !== "aviso_calor") } }));
      const ok = (t.resultado?.etapas ?? []).filter((e) => e.ok).length;
      const total = t.resultado?.etapas.length ?? 0;
      if (t.estado === "concluida") avisar({ tipo: ok === total ? "ok" : "info", texto: ok === total ? `Otimização concluída e conferida: ${ok} etapa(s).` : `${ok} de ${total} etapa(s) funcionaram. Veja o que falhou e por quê.` });
      else if (t.estado === "erro") avisar({ tipo: "erro", texto: t.erro ?? "A otimização falhou." });
    });
  }

  return (
    <Cartao className="p-5">
      <Cabeca icone={<Sparkles size={18} aria-hidden />} titulo="Otimização completa">Mede por que este celular trava e monta o conserto de cada causa. Confira as etapas e aplique tudo de uma vez.</Cabeca>
      {!analisando && !otimizando && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Botao variante={etapas ? "secundario" : "primario"} onClick={() => montar()} disabled={!!ocupado}>{etapas ? "Analisar de novo" : "Ver o que dá para otimizar"}</Botao>
          <Botao variante="secundario" onClick={() => montar("lite")} disabled={!!ocupado}>Nível Lite</Botao>
          <Botao variante="secundario" onClick={() => montar("ultra")} disabled={!!ocupado}>Nível Ultra</Botao>
        </div>
      )}
      {analisando && analise && <div className="mt-4"><ProgressoTarefa tarefa={analise} /></div>}
      {otimizando && aplicacao && <div className="mt-4"><ProgressoTarefa tarefa={aplicacao} /></div>}
      {etapas && !feito && problemas.length > 0 && (
        <div className="mt-4">
          <p className="text-sm font-semibold">Por que está travando</p>
          <ul className="mt-2 space-y-2">{problemas.map((p) => <ItemProblema key={p.id} p={p} />)}</ul>
          {(res?.bons ?? []).length > 0 && <p className="mt-3 text-sm text-ok">Já está bom: {res?.bons?.join(" · ")}</p>}
          <p className="mt-3 text-sm font-semibold">O que vai ser feito</p>
        </div>
      )}
      {feito && (
        <div className="mt-4 space-y-4 text-sm">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{feito.automatica ? "Otimização automática (ao conectar)" : "O que foi feito"}</p>
              {feito.relatorio_id && <a className="text-sm text-destaque underline" href={urlApi(`/turbo/relatorio/${feito.relatorio_id}.pdf`)} download>Baixar relatório (PDF)</a>}
            </div>
            <ul className="mt-2 space-y-1.5">
              {feito.etapas.map((e) => (
                <li key={e.id} className="flex gap-2">
                  <span className={e.ok ? "text-ok" : "text-perigo"} aria-label={e.ok ? "funcionou" : "falhou"}>{e.ok ? "✓" : "✗"}</span>
                  <span><span className="font-medium">{titulos[e.id] ?? e.id}</span>{e.detalhe ? <span className="text-fraco"> · {e.detalhe}</span> : null}</span>
                </li>
              ))}
            </ul>
          </div>
          {depois && (
            <div>
              <p className="font-semibold">Conferido depois (medido de novo)</p>
              {resolvidos.length > 0 && <p className="mt-1 text-ok">Resolvidos ({resolvidos.length}): {resolvidos.map((p) => p.titulo).join(" · ")}</p>}
              {depois.problemas.length === 0
                ? <p className="mt-1 text-ok">Nenhum problema restante.</p>
                : (<>
                  <p className="mt-2">Ainda pendente ({depois.problemas.length}):</p>
                  <ul className="mt-2 space-y-2">{depois.problemas.map((p) => <ItemProblema key={p.id} p={p} />)}</ul>
                </>)}
            </div>
          )}
        </div>
      )}
      {etapas && !feito && problemas.length === 0 && <p className="mt-4 text-sm text-ok">Nenhuma causa de travamento encontrada. Dá para aplicar a manutenção abaixo mesmo assim.</p>}
      {etapas && !feito && (
        <div className="mt-3 space-y-2">
          {etapas.map((e) => (
            <Marcador key={e.id} marcado={marcadas.has(e.id)} mudar={() => setMarcadas(alternar(marcadas, e.id))} desativado={e.id === "aviso_calor"}>
              <span className="font-medium">{e.titulo}</span><span className="block text-fraco">{e.detalhe}</span>
              {e.recusada && <span className="block text-xs text-atencao">Este modelo recusou da última vez ({e.recusada}). Desmarcado.</span>}
            </Marcador>
          ))}
          <Botao variante="primario" onClick={aplicar} disabled={!!ocupado || otimizando || analisando || marcadas.size === 0}>
            <Rocket size={15} aria-hidden /> {otimizando ? "Otimizando..." : `Otimizar agora (${[...marcadas].filter((x) => x !== "aviso_calor").length} etapas)`}
          </Botao>
        </div>
      )}
      {aplicado && reiniciar && (
        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-md border border-linha p-3 text-sm">
          <span>Alguns ajustes só valem depois de reiniciar.</span>
          <Botao onClick={reiniciarAgora} disabled={!!ocupado}>Reiniciar o celular</Botao>
        </div>
      )}
      {ad?.total && (
        <div className="mt-4 rounded-md border border-linha p-3 text-sm">
          <p className="text-base">Nota <b className="numeros">{ad.total.antes}</b> → <b className="numeros">{ad.total.depois}</b>
            <span className={ad.total.pontos >= 0 ? "ml-2 text-ok" : "ml-2 text-atencao"}>{ad.total.pontos >= 0 ? "+" : ""}{ad.total.pontos} pontos{ad.total.ganho_pct != null ? ` (${ad.total.ganho_pct >= 0 ? "+" : ""}${ad.total.ganho_pct}%)` : ""}</span></p>
          <ul className="mt-2 space-y-0.5">
            {Object.entries(ad.categorias).map(([k, c]) => (
              <li key={k} className="flex justify-between gap-4"><span className="capitalize">{k}</span><span className="numeros">{c.antes} → {c.depois}</span></li>
            ))}
          </ul>
          <p className="mt-2 text-fraco">{ad.obs}</p>
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- ajustes e perfis */
function PainelAjustes({ d }: { d: Dispositivo }) {
  const { avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [dados, setDados] = useState<{ ajustes: Ajuste[]; perfis: Perfil[] } | null>(null);
  const [marcados, setMarcados] = useState<Set<string>>(new Set());

  async function carregar() {
    await rodar("carregar", async () => setDados(await api<{ ajustes: Ajuste[]; perfis: Perfil[] }>(`/turbo/ajustes?serial=${q(d.serial)}`)));
  }
  useEffect(() => { setDados(null); setMarcados(new Set()); carregar(); }, [d.serial]); // eslint-disable-line react-hooks/exhaustive-deps

  function relatar(r: { resultado: Resultado[] }) {
    const ok = r.resultado.filter((x) => x.ok), falhou = r.resultado.filter((x) => !x.ok);
    const reiniciar = ok.some((x) => x.reiniciar) ? " Reinicie o celular para valer tudo." : "";
    avisar({ tipo: falhou.length && !ok.length ? "erro" : "ok",
      texto: `${ok.length} ajuste(s) aplicado(s).${falhou.length ? ` Não aceitos: ${falhou.map((x) => x.titulo).join(", ")}.` : ""}${reiniciar} Dá para desfazer no Histórico.` });
  }
  async function aplicar() {
    await rodar("aplicar", async () => { relatar(await api<{ resultado: Resultado[] }>("/turbo/ajustes", { corpo: { serial: d.serial, ids: [...marcados] } })); setMarcados(new Set()); });
    await carregar();
  }
  async function perfil(id: string) {
    await rodar(`perfil-${id}`, async () => relatar(await api<{ resultado: Resultado[] }>("/turbo/perfil", { corpo: { serial: d.serial, perfil: id } })));
    await carregar();
  }

  const grupos = dados ? [...new Set(dados.ajustes.map((a) => a.grupo))] : [];
  return (
    <Cartao className="p-5">
      <Cabeca icone={<SlidersHorizontal size={18} aria-hidden />} titulo="Perfis prontos e ajustes">Cada ajuste guarda o valor de antes: o Histórico desfaz com um clique.</Cabeca>
      {dados && (<>
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          {dados.perfis.map((p) => (
            <button key={p.id} onClick={() => perfil(p.id)} disabled={!!ocupado} className="rounded-lg border border-linha p-3 text-left text-sm hover:bg-superficie-2 disabled:opacity-50">
              <span className="block font-semibold">{p.titulo}</span><span className="text-fraco">{p.descricao}</span>
              <span className="mt-1 block text-xs text-fraco">{p.ajustes.length} ajustes</span>
            </button>
          ))}
        </div>
        {grupos.map((g) => (
          <div key={g} className="mt-4">
            <p className="mb-2 text-sm font-semibold">{g}</p>
            <div className="space-y-2">
              {dados.ajustes.filter((a) => a.grupo === g).map((a) => (
                <Marcador key={a.id} marcado={marcados.has(a.id)} mudar={() => setMarcados(alternar(marcados, a.id))} desativado={!a.suportado || a.ligado}>
                  <span className="font-medium">{a.titulo}</span>
                  {a.ligado && <span className="ml-2 rounded-full bg-ok-suave px-2 text-xs text-ok">ligado</span>}
                  <span className="block text-fraco">{a.descricao}</span>
                  {!a.suportado && <span className="block text-xs text-atencao">{a.motivo}</span>}
                  {a.aviso && a.suportado && <span className="block text-xs text-atencao">{a.aviso}</span>}
                </Marcador>
              ))}
            </div>
          </div>
        ))}
        <Botao className="mt-4" variante="primario" onClick={aplicar} disabled={!!ocupado || marcados.size === 0}>
          {ocupado === "aplicar" ? "Aplicando..." : `Aplicar ${marcados.size} ajuste(s)`}
        </Botao>
      </>)}
      {!dados && <p className="mt-3 text-sm text-fraco">{ocupado ? "Lendo os ajustes..." : "Não foi possível ler os ajustes."}</p>}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- compilação */
const MODOS: [string, string][] = [["rapida", "Rápida"], ["completa", "Completa"], ["extrema", "Extrema"]];
const ESCOPOS: [string, string][] = [["mais_usados", "5 mais usados"], ["usuario", "Meus apps"], ["sistema", "Sistema"], ["google", "Google"], ["webview", "WebView"], ["todos", "Todos"]];
const DESC_MODO: Record<string, string> = {
  rapida: "Compila o que você mais usa de cada app. Equilibrado, rápido de fazer.",
  completa: "Compila o app inteiro: abre e roda mais liso, ocupa um pouco mais de espaço.",
  extrema: "Compila absolutamente tudo. A mais demorada e a que mais ocupa espaço.",
};

function PainelCompilacao({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [modo, setModo] = useState("completa");
  const [escopo, setEscopo] = useState("mais_usados");
  async function compilar() {
    await rodar("compilar", async () => {
      const t = await esperar(await api<Tarefa<{ ok: string[]; falhas: unknown[]; total: number; minutos: number; cancelado: boolean }>>("/turbo/compilar", { corpo: { serial: d.serial, modo, escopo } }));
      const r = t.resultado;
      if (r) avisar({ tipo: r.falhas.length ? "info" : "ok", texto: `${r.ok.length} de ${r.total} app(s) otimizados em ${num(r.minutos, 1)} min${r.falhas.length ? ` (${r.falhas.length} não aceitaram)` : ""}${r.cancelado ? " — cancelado" : ""}.` });
    });
  }
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Rocket size={18} aria-hidden />} titulo="Otimização dos apps (compilação)">
        O Android recompila os apps no modo escolhido: abrem mais rápido e travam menos. A tela fica acesa enquanto compila; o celular pode esquentar um pouco.
      </Cabeca>
      <div className="mt-3 space-y-3">
        <Escolha rotulo="Modo" opcoes={MODOS as [string, string][]} valor={modo} mudar={setModo} />
        <p className="text-sm text-fraco">{DESC_MODO[modo]}</p>
        <Escolha rotulo="Quais apps" opcoes={ESCOPOS} valor={escopo} mudar={setEscopo} />
        <Botao variante="primario" onClick={compilar} disabled={!!ocupado}>{ocupado ? "Otimizando..." : "Iniciar otimização"}</Botao>
      </div>
    </Cartao>
  );
}

/* ---------------------------------------------------------------- RAM */
const ESTADO_RAM: Record<string, string> = { rodando: "rodando", segundo_plano: "em segundo plano", tela_inicial: "tela inicial", sistema: "sistema" };

function PainelRam({ d }: { d: Dispositivo }) {
  const { avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [ram, setRam] = useState<Ram | null>(null);
  const [modo, setModo] = useState<"leve" | "soneca" | "forte">("leve");
  const [escolhidos, setEscolhidos] = useState<Set<string>>(new Set());
  async function medir() {
    await rodar("medir", async () => {
      const r = await api<Ram>(`/turbo/ram?serial=${q(d.serial)}`);
      setRam(r); setEscolhidos(new Set(r.apps.filter((a) => a.liberavel).map((a) => a.pacote)));
    });
  }
  async function liberar() {
    await rodar("liberar", async () => {
      const r = await api<{ liberou_mb: number | null }>("/turbo/ram/liberar", { corpo: { serial: d.serial, pacotes: [...escolhidos], modo } });
      avisar({ tipo: "ok", texto: r.liberou_mb != null ? `Liberou ${num(r.liberou_mb)} MB de RAM.` : "Apps fechados." });
    });
    await medir();
  }
  return (
    <Cartao className="p-5">
      <Cabeca icone={<MemoryStick size={18} aria-hidden />} titulo="Comilões de RAM">Quanto cada app ocupa agora. Teclado e tela inicial nunca são fechados.</Cabeca>
      <Botao className="mt-3" onClick={medir} disabled={!!ocupado}>{ocupado === "medir" ? "Lendo a RAM..." : ram ? "Medir de novo" : "Medir"}</Botao>
      {ram && (
        <div className="mt-4 space-y-3">
          <p className="text-sm">Livre agora: <b className="numeros">{ram.livre_mb != null ? `${num(ram.livre_mb / 1024, 1)} GB` : "—"}</b>{ram.total_gb ? ` de ${num(ram.total_gb, 1)} GB` : ""} · dá para liberar ~<b className="numeros">{num(ram.liberavel_mb)} MB</b></p>
          <Escolha rotulo="Força" opcoes={[["leve", "Leve"], ["soneca", "Soneca"], ["forte", "Forte"]]} valor={modo} mudar={setModo} />
          <p className={`text-xs ${modo === "forte" ? "text-atencao" : "text-fraco"}`}>{ram.modos[modo]}</p>
          <div className="max-h-80 space-y-1 overflow-auto">
            {ram.apps.map((a) => (
              <Marcador key={a.pacote} marcado={escolhidos.has(a.pacote)} mudar={() => setEscolhidos(alternar(escolhidos, a.pacote))} desativado={a.protegido || (modo !== "forte" && !a.liberavel)}>
                <span className="flex justify-between gap-2"><span className="font-medium">{nomeApp(a)}</span><span className="numeros">{num(a.mb)} MB</span></span>
                <span className="text-xs text-fraco">{a.protegido ? "protegido" : ESTADO_RAM[a.estado] ?? a.estado} · {a.pacote}</span>
              </Marcador>
            ))}
          </div>
          <Botao variante="primario" onClick={liberar} disabled={!!ocupado || escolhidos.size === 0}>{ocupado === "liberar" ? "Liberando..." : `Liberar ${escolhidos.size} app(s)`}</Botao>
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- apps esquecidos */
function PainelEsquecidosTurbo({ d }: { d: Dispositivo }) {
  const { avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [dias, setDias] = useState<"7" | "30">("30");
  const [apps, setApps] = useState<Esquecido[] | null>(null);
  const [escolhidos, setEscolhidos] = useState<Set<string>>(new Set());
  async function procurar(n = dias) {
    await rodar("procurar", async () => {
      const r = await api<{ apps: Esquecido[] }>(`/turbo/esquecidos?serial=${q(d.serial)}&dias=${n}`);
      setApps(r.apps); setEscolhidos(new Set(r.apps.map((a) => a.pacote)));
    });
  }
  async function dormir(nivel: "rare" | "restricted") {
    await rodar("dormir", async () => {
      const r = await api<{ apps: { ok: boolean }[] }>("/turbo/dormir", { corpo: { serial: d.serial, pacotes: [...escolhidos], nivel } });
      avisar({ tipo: "ok", texto: `${r.apps.filter((a) => a.ok).length} app(s) dormindo. Abrir o app acorda ele sozinho.` });
    });
  }
  async function proibir() {
    await rodar("proibir", async () => {
      await api("/turbo/segundo-plano", { corpo: { serial: d.serial, pacotes: [...escolhidos] } });
      avisar({ tipo: "ok", texto: `${escolhidos.size} app(s) só rodam quando abertos. Desfaça no Histórico se algum parar de notificar.` });
    });
  }
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Moon size={18} aria-hidden />} titulo="Apps parados dormindo">Apps sem uso param de acordar o celular escondidos. Nada é desinstalado.</Cabeca>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Escolha rotulo="Sem uso há" opcoes={[["7", "7 dias"], ["30", "30 dias"]]} valor={dias} mudar={(v) => { setDias(v); if (apps) procurar(v); }} />
        <Botao onClick={() => procurar()} disabled={!!ocupado}>{ocupado === "procurar" ? "Procurando..." : "Procurar"}</Botao>
      </div>
      {apps && (apps.length === 0 ? <p className="mt-3 text-sm text-fraco">Nenhum app parado há {dias} dias.</p> : (
        <div className="mt-3 space-y-2">
          <div className="max-h-64 space-y-1 overflow-auto">
            {apps.map((a) => (
              <Marcador key={a.pacote} marcado={escolhidos.has(a.pacote)} mudar={() => setEscolhidos(alternar(escolhidos, a.pacote))}>
                <span className="font-medium">{nomeApp(a)}</span><span className="block text-xs text-fraco">{a.dias != null ? `sem uso há ${a.dias} dias` : "sem uso registrado"} · {a.pacote}</span>
              </Marcador>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <Botao onClick={() => dormir("rare")} disabled={!!ocupado || !escolhidos.size}>Quase não acorda</Botao>
            <Botao onClick={() => dormir("restricted")} disabled={!!ocupado || !escolhidos.size}>Parado de vez</Botao>
            <Botao onClick={proibir} disabled={!!ocupado || !escolhidos.size}>Proibir em segundo plano</Botao>
          </div>
        </div>
      ))}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- jogo */
function PainelJogo({ d }: { d: Dispositivo }) {
  const { avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [pacote, setPacote] = useState("");
  const [modo, setModo] = useState<"desempenho" | "bateria" | "padrao">("desempenho");
  const [escala, setEscala] = useState("1");
  const [fps, setFps] = useState("auto");
  async function aplicar() {
    await rodar("jogo", async () => {
      const r = await api<{ ok: boolean; obs: string; passos: { passo: string; ok: boolean; saida: string }[] }>("/turbo/jogo", {
        corpo: { serial: d.serial, pacote: pacote.trim(), modo, escala: escala === "1" ? null : Number(escala), fps: fps === "auto" ? null : Number(fps) },
      });
      avisar({ tipo: r.ok ? "ok" : "info", texto: r.ok ? "Modo de jogo aplicado. Feche e abra o jogo." : `${r.passos.filter((p) => !p.ok).map((p) => p.passo).join(", ")}: o aparelho não aceitou. ${r.obs}` });
    });
  }
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Gamepad2 size={18} aria-hidden />} titulo="Modo de jogo">Modo desempenho do Android, resolução e FPS por jogo (Android 12/13+). Desfaz no Histórico.</Cabeca>
      <div className="mt-3 space-y-3">
        <input value={pacote} onChange={(e) => setPacote(e.target.value)} placeholder="Pacote do jogo (ex.: com.dts.freefireth)" aria-label="Pacote do jogo"
          className="w-full rounded-md border border-linha bg-superficie px-3 py-2 font-mono text-sm" />
        <Escolha rotulo="Modo" opcoes={[["desempenho", "Desempenho"], ["padrao", "Padrão"], ["bateria", "Bateria"]]} valor={modo} mudar={setModo} />
        <div><p className="mb-1 text-sm font-medium">Resolução do jogo</p><Escolha rotulo="Resolução" opcoes={[["1", "100%"], ["0.9", "90%"], ["0.8", "80%"], ["0.7", "70%"], ["0.6", "60%"]]} valor={escala} mudar={setEscala} /></div>
        <div><p className="mb-1 text-sm font-medium">FPS do jogo</p><Escolha rotulo="FPS" opcoes={[["auto", "Auto"], ["30", "30"], ["45", "45"], ["60", "60"], ["90", "90"], ["120", "120"]]} valor={fps} mudar={setFps} /></div>
        <Botao variante="primario" onClick={aplicar} disabled={!!ocupado || !/^[\w.]+\.[\w.]+$/.test(pacote.trim())}>{ocupado ? "Aplicando..." : "Aplicar no jogo"}</Botao>
      </div>
      <MonitorJogo serial={d.serial} pacote={/^[\w.]+\.[\w.]+$/.test(pacote.trim()) ? pacote.trim() : ""} />
    </Cartao>
  );
}

/* ---------------------------------------------------------------- rede */
function PainelRede({ d }: { d: Dispositivo }) {
  const { ocupado, rodar } = useAcao();
  const [r, setR] = useState<Rede | null>(null);
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Wifi size={18} aria-hidden />} titulo="Rede da partida">Banda do Wi-Fi, sinal, ping e oscilação medidos no celular.</Cabeca>
      <Botao className="mt-3" onClick={() => rodar("rede", async () => setR(await api<Rede>(`/turbo/rede?serial=${q(d.serial)}`)))} disabled={!!ocupado}>{ocupado ? "Medindo (≈5 s)..." : "Medir a rede"}</Botao>
      {r && (
        <div className="mt-3">
          {!r.conectado ? <p className="text-sm text-fraco">O celular não está no Wi-Fi.</p> : (<>
            <Linha rotulo="Banda">{r.banda ?? "—"}{r.padrao ? ` · Wi-Fi ${r.padrao}` : ""}</Linha>
            <Linha rotulo="Sinal">{r.sinal ?? "—"}{r.rssi_dbm != null ? ` (${r.rssi_dbm} dBm)` : ""}</Linha>
            <Linha rotulo="Velocidade do link">{r.velocidade_mbps != null ? `${r.velocidade_mbps} Mbps` : "—"}</Linha>
          </>)}
          <Linha rotulo="Ping (8.8.8.8)">{r.ping_ms != null ? `${num(r.ping_ms)} ms` : "sem resposta"}{r.oscilacao_ms != null ? ` · oscila ${num(r.oscilacao_ms)} ms` : ""}{r.perda_pct ? ` · ${num(r.perda_pct)}% perdido` : ""}</Linha>
          {r.dicas.length > 0 && <ul className="mt-2 list-disc pl-5 text-sm text-fraco">{r.dicas.map((x) => <li key={x}>{x}</li>)}</ul>}
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- manutenção */
const MANUT: [string, string, string][] = [
  ["dexopt", "Manutenção antecipada", "A faxina de compilação que o Android faria de madrugada."],
  ["art_cleanup", "Limpar código velho", "Apaga a otimização que sobrou de apps já desinstalados ou atualizados (Android 14+)."],
  ["armazenamento", "Armazenamento rápido", "Manutenção da memória interna: volta a gravar rápido em celular cheio."],
  ["cache", "Limpar cache geral", "Apaga o cache de todos os apps."],
];

function PainelManutencao({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  async function executar(id: string) {
    await rodar(id, async () => {
      const t = await esperar(await api<Tarefa<{ ok: boolean; titulo: string; saida: string }>>("/turbo/manutencao", { corpo: { serial: d.serial, id } }));
      const r = t.resultado;
      if (r) avisar({ tipo: r.ok ? "ok" : "info", texto: r.ok ? `${r.titulo}: feito.` : `${r.titulo}: ${r.saida || "o aparelho não aceitou."}` });
    });
  }
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Wrench size={18} aria-hidden />} titulo="Manutenção do sistema">Rotinas do próprio Android, rodadas agora em vez de esperar a madrugada.</Cabeca>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {MANUT.map(([id, titulo, desc]) => (
          <button key={id} onClick={() => executar(id)} disabled={!!ocupado} className="rounded-lg border border-linha p-3 text-left text-sm hover:bg-superficie-2 disabled:opacity-50">
            <span className="block font-semibold">{ocupado === id ? "Rodando..." : titulo}</span><span className="text-fraco">{desc}</span>
          </button>
        ))}
      </div>
    </Cartao>
  );
}

/* ---------------------------------------------------------------- editor de configurações */
function PainelEditor({ d }: { d: Dispositivo }) {
  const { avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [ns, setNs] = useState<"global" | "system" | "secure">("global");
  const [filtro, setFiltro] = useState("");
  const [itens, setItens] = useState<Config[] | null>(null);
  const [editando, setEditando] = useState<{ chave: string; valor: string } | null>(null);
  async function buscar() {
    await rodar("buscar", async () => setItens((await api<{ itens: Config[] }>(`/turbo/config?serial=${q(d.serial)}&ns=${ns}&filtro=${q(filtro)}`)).itens));
  }
  async function salvar() {
    if (!editando) return;
    await rodar("salvar", async () => {
      const r = await api<{ ok: boolean; anterior: string | null; atual: string | null }>("/turbo/config", { corpo: { serial: d.serial, ns, chave: editando.chave, valor: editando.valor } });
      avisar({ tipo: r.ok ? "ok" : "info", texto: r.ok ? `${editando.chave}: ${r.anterior ?? "(vazio)"} → ${r.atual}. Valor antigo guardado no Histórico.` : "O Android não aceitou o valor." });
      setEditando(null);
    });
    await buscar();
  }
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Settings2 size={18} aria-hidden />} titulo="Editor de configurações (técnico)">
        Lê e edita as configurações system, secure e global do Android. Todo valor original fica guardado para desfazer. Opções que derrubariam a conexão com o PC ficam bloqueadas.
      </Cabeca>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Escolha rotulo="Grupo" opcoes={[["global", "global"], ["system", "system"], ["secure", "secure"]]} valor={ns} mudar={setNs} />
        <input value={filtro} onChange={(e) => setFiltro(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") buscar(); }} placeholder="filtrar (ex.: refresh)" aria-label="Filtro"
          className="min-w-40 flex-1 rounded-md border border-linha bg-superficie px-3 py-1.5 font-mono text-sm" />
        <Botao onClick={buscar} disabled={!!ocupado}>{ocupado === "buscar" ? "Lendo..." : "Listar"}</Botao>
      </div>
      {itens && (
        <div className="mt-3 max-h-80 overflow-auto rounded-lg border border-linha font-mono text-xs">
          {itens.length === 0 && <p className="p-3 text-fraco">Nada encontrado.</p>}
          {itens.map((i) => (
            <div key={i.chave} className="flex items-center gap-2 border-b border-linha/60 px-3 py-1.5 last:border-0">
              <span className="min-w-0 flex-1 truncate" title={i.chave}>{i.chave}</span>
              {editando?.chave === i.chave ? (<>
                <input autoFocus value={editando.valor} onChange={(e) => setEditando({ ...editando, valor: e.target.value })} aria-label={`Valor de ${i.chave}`}
                  className="w-32 rounded border border-linha bg-superficie px-1" />
                <button className="text-destaque" onClick={salvar} disabled={!!ocupado}>salvar</button>
                <button className="text-fraco" onClick={() => setEditando(null)}>cancelar</button>
              </>) : (<>
                <span className="max-w-[40%] truncate text-fraco" title={i.valor}>{i.valor}</span>
                <button className="text-destaque disabled:opacity-40" disabled={i.bloqueada} title={i.bloqueada ? "bloqueada" : "editar"} onClick={() => setEditando({ chave: i.chave, valor: i.valor })}>editar</button>
              </>)}
            </div>
          ))}
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- tela */

/* ---------------------------------------------------------------- outros apps de fábrica (lista da comunidade UAD) */
interface ItemUad { pacote: string; grupo: string; descricao: string; nivel: string }

function OutrosDeFabrica({ d, curados, aoMudar }: { d: Dispositivo; curados: Set<string>; aoMudar: () => void }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [aberto, setAberto] = useState(false);
  const [nivel, setNivel] = useState<"recomendado" | "avancado">("recomendado");
  const [itens, setItens] = useState<ItemUad[] | null>(null);
  const [sel, setSel] = useState<Set<string>>(new Set());
  const [falhas, setFalhas] = useState<{ pacote: string; motivo: string }[]>([]);

  async function carregar(n = nivel) {
    await rodar("carregar", async () => {
      const r = await api<{ itens: ItemUad[] }>(`/debloat?serial=${q(d.serial)}&nivel=${n}`);
      setItens(r.itens.filter((x) => !curados.has(x.pacote))); setSel(new Set());
    });
  }
  useEffect(() => { if (aberto) carregar(); }, [aberto, nivel]); // eslint-disable-line react-hooks/exhaustive-deps

  async function desativar() {
    await rodar("desativar", async () => {
      const t = await esperar(await api<Tarefa<{ pacote: string; ok: boolean; motivo: string }[]>>("/debloat", { corpo: { serial: d.serial, pacotes: [...sel] } }));
      const lista = t.resultado ?? [];
      const ok = lista.filter((x) => x.ok).length;
      setFalhas(lista.filter((x) => !x.ok));
      avisar({ tipo: ok === lista.length ? "ok" : "erro", texto: `${ok} de ${lista.length} app(s) desativados e conferidos.` });
    });
    await carregar(); aoMudar();
  }

  return (
    <div className="mt-6 border-t border-linha pt-4">
      <button className="text-sm font-semibold text-destaque" onClick={() => setAberto(!aberto)} aria-expanded={aberto}>
        {aberto ? "▾" : "▸"} Outros apps de fábrica (lista da comunidade de debloat)
      </button>
      {aberto && (
        <div className="mt-3 text-sm">
          <p className="text-fraco">Apps pré-instalados que a lista pública UAD (Universal Android Debloater) considera seguros de desativar. Descrição em inglês, vinda da lista.</p>
          <div className="mt-2 flex gap-2">
            {(["recomendado", "avancado"] as const).map((n) => (
              <button key={n} onClick={() => setNivel(n)} className={`rounded-full border px-3 py-1 ${nivel === n ? "border-ok bg-ok-suave text-ok" : "border-linha"}`}>{n === "recomendado" ? "Seguros" : "Seguros + avançados"}</button>
            ))}
          </div>
          {!itens && <p className="mt-2 text-fraco">Lendo...</p>}
          {itens && itens.length === 0 && <p className="mt-2 text-ok">Nenhum outro app de fábrica para tirar neste nível.</p>}
          {itens && itens.length > 0 && (<>
            <ul className="mt-2 max-h-96 divide-y divide-linha overflow-auto rounded-md border border-linha">
              {itens.map((x) => (
                <li key={x.pacote}><label className="flex cursor-pointer gap-2 p-2">
                  <input type="checkbox" checked={sel.has(x.pacote)} onChange={() => setSel(alternar(sel, x.pacote))} />
                  <span className="min-w-0"><span className="block font-mono text-xs">{x.pacote}{x.nivel === "avancado" ? " · avançado" : ""}</span>
                    <span className="block text-fraco">{x.descricao || x.grupo}</span></span>
                </label></li>
              ))}
            </ul>
            <Botao className="mt-2" onClick={desativar} disabled={!!ocupado || sel.size === 0}>{ocupado === "desativar" ? "Desativando..." : `Desativar ${sel.size} app(s)`}</Botao>
          </>)}
          {falhas.length > 0 && <ul className="mt-2 text-sm">{falhas.map((f) => <li key={f.pacote}><span className="text-perigo">✗</span> {f.pacote}: <span className="text-fraco">{f.motivo}</span></li>)}</ul>}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- todos os apps do sistema (modo especialista) */
interface AppSistema { pacote: string; nome: string | null; estado: "ativo" | "desativado" | "removido" | "neutralizado"; essencial: boolean; risco: string; descricao: string }
interface ResTirar { pacote: string; ok: boolean; resultado: string; detalhe: string }
const RISCO: Record<string, [string, string]> = {
  seguro: ["seguro", "text-ok"], avancado: ["avançado", "text-atencao"], especialista: ["especialista", "text-atencao"],
  perigoso: ["perigoso", "text-perigo"], desconhecido: ["sem informação", "text-fraco"], essencial: ["protegido", "text-fraco"],
};

function TodosDoSistema({ d, aoMudar }: { d: Dispositivo; aoMudar: () => void }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [aberto, setAberto] = useState(false);
  const [apps, setApps] = useState<AppSistema[] | null>(null);
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState<"ativos" | "fora" | "todos">("ativos");
  const [sel, setSel] = useState<Set<string>>(new Set());
  const [pausar, setPausar] = useState(false);
  const [res, setRes] = useState<ResTirar[]>([]);

  async function carregar() {
    await rodar("carregar", async () => { setApps((await api<{ apps: AppSistema[] }>(`/sistema/apps?serial=${q(d.serial)}`)).apps); setSel(new Set()); });
  }
  useEffect(() => { if (aberto && !apps) carregar(); }, [aberto]); // eslint-disable-line react-hooks/exhaustive-deps

  const perigosos = (apps ?? []).filter((a) => sel.has(a.pacote) && (a.risco === "perigoso" || a.risco === "desconhecido"));
  async function tirar() {
    const perigoso_ok = perigosos.length > 0;
    if (perigoso_ok && !window.confirm(`${perigosos.length} app(s) marcados são perigosos ou sem informação (${perigosos.slice(0, 4).map((a) => a.nome ?? a.pacote).join(", ")}${perigosos.length > 4 ? "..." : ""}).\n\nTirar um desses pode fazer alguma função do celular parar (câmera, chamadas, digital...). Tudo volta pelo botão Devolver ou pelo Histórico. Continuar?`)) return;
    await rodar("tirar", async () => {
      const t = await esperar(await api<Tarefa<{ apps: ResTirar[] }>>("/sistema/tirar", { corpo: { serial: d.serial, pacotes: [...sel], pausar, perigoso_ok } }));
      if (t.estado !== "concluida") throw new Error(t.erro ?? "Não terminou.");
      const lista = t.resultado?.apps ?? [];
      setRes(lista);
      const ok = lista.filter((x) => x.ok).length;
      avisar({ tipo: ok === lista.length ? "ok" : "erro", texto: `${ok} de ${lista.length} app(s) tirados ou neutralizados (conferido no celular).` });
    });
    await carregar(); aoMudar();
  }
  async function devolver(pacote: string) {
    await rodar(pacote, async () => {
      const r = await api<{ ok: boolean }>("/sistema/devolver", { corpo: { serial: d.serial, pacote } });
      avisar({ tipo: r.ok ? "ok" : "erro", texto: r.ok ? "O app voltou." : "O Android não devolveu. Tente pelo Histórico." });
    });
    await carregar(); aoMudar();
  }

  const termo = busca.trim().toLowerCase();
  const visiveis = (apps ?? []).filter((a) => (filtro === "todos" || (filtro === "ativos" ? a.estado === "ativo" : a.estado !== "ativo"))
    && (!termo || a.pacote.toLowerCase().includes(termo) || (a.nome ?? "").toLowerCase().includes(termo) || a.descricao.toLowerCase().includes(termo)));
  const nomeRes: Record<string, string> = { removido: "removido", desativado: "desativado", neutralizado: "neutralizado", falhou: "não saiu", protegido: "protegido", precisa_confirmar: "precisa confirmar" };

  return (
    <div className="mt-6 border-t border-linha pt-4">
      <button className="text-sm font-semibold text-destaque" onClick={() => setAberto(!aberto)} aria-expanded={aberto}>
        {aberto ? "▾" : "▸"} Todos os apps do sistema (modo especialista)
      </button>
      {aberto && (
        <div className="mt-3 text-sm">
          <p className="text-fraco">Qualquer app de fábrica, até os que a marca não deixa tirar: quando o Android recusa, o CelScan <b>neutraliza</b> (o app fica, mas não roda, não notifica, não segura o celular acordado e não usa internet escondido). Apps essenciais (tela inicial, telefone, configurações) ficam protegidos.</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="procurar (ex.: miui, facebook, analytics)" aria-label="Procurar app"
              className="min-w-56 flex-1 rounded-md border border-linha bg-superficie px-3 py-1.5" />
            {(["ativos", "fora", "todos"] as const).map((f) => (
              <button key={f} onClick={() => setFiltro(f)} className={`rounded-full border px-3 py-1 ${filtro === f ? "border-ok bg-ok-suave text-ok" : "border-linha"}`}>{f === "ativos" ? "Ativos" : f === "fora" ? "Já tirados" : "Todos"}</button>
            ))}
          </div>
          {!apps && <p className="mt-2 text-fraco">Lendo todos os apps do sistema (≈20 s)...</p>}
          {apps && (<>
            <p className="mt-2 text-fraco">{visiveis.length} de {apps.length} app(s).</p>
            <ul className="mt-1 max-h-[28rem] divide-y divide-linha overflow-auto rounded-md border border-linha">
              {visiveis.map((a) => {
                const [rot, cor] = RISCO[a.risco] ?? ["", "text-fraco"];
                return (
                  <li key={a.pacote} className="flex items-center gap-2 p-2">
                    {a.estado === "ativo"
                      ? <input type="checkbox" disabled={a.essencial} checked={sel.has(a.pacote)} onChange={() => setSel(alternar(sel, a.pacote))} aria-label={`Marcar ${a.pacote}`} />
                      : <span className="w-4" />}
                    <span className="min-w-0 flex-1">
                      <span className="block truncate">{a.nome ? <b>{a.nome} </b> : null}<span className="font-mono text-xs">{a.pacote}</span></span>
                      {a.descricao && <span className="block truncate text-xs text-fraco" title={a.descricao}>{a.descricao}</span>}
                    </span>
                    <span className={`shrink-0 text-xs ${cor}`}>{rot}</span>
                    {a.estado !== "ativo" && (<>
                      <span className="shrink-0 text-xs text-atencao">{a.estado}</span>
                      <Botao variante="fantasma" onClick={() => devolver(a.pacote)} disabled={!!ocupado}>{ocupado === a.pacote ? "..." : "Devolver"}</Botao>
                    </>)}
                  </li>
                );
              })}
            </ul>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <Botao variante="primario" onClick={tirar} disabled={!!ocupado || sel.size === 0}>{ocupado === "tirar" ? "Tirando..." : `Tirar ${sel.size} app(s)`}</Botao>
              <label className="flex items-center gap-2"><input type="checkbox" checked={pausar} onChange={(e) => setPausar(e.target.checked)} /> Se não sair, pausar também (ícone cinza, o app não abre)</label>
            </div>
          </>)}
          {res.length > 0 && (
            <ul className="mt-3 space-y-1">
              {res.map((x) => (
                <li key={x.pacote}><span className={x.ok ? "text-ok" : "text-perigo"}>{x.ok ? "✓" : "✗"}</span> <span className="font-mono text-xs">{x.pacote}</span> · <b>{nomeRes[x.resultado] ?? x.resultado}</b> <span className="text-fraco">{x.detalhe}</span></li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- o que cada modelo aceita */
interface ModeloCompat { modelo: string; etapas: { id: string; ok: number; falhou: number; motivo: string; estado: string }[] }

function PainelCompat() {
  const [m, setM] = useState<ModeloCompat[] | null>(null);
  useEffect(() => { api<{ modelos: ModeloCompat[] }>("/compatibilidade").then((r) => setM(r.modelos)).catch(() => setM([])); }, []);
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Gauge size={18} aria-hidden />} titulo="O que cada modelo aceita">
        Montado com os celulares otimizados neste PC: cada etapa que funcionou ou foi recusada (e por quê). Etapa que um modelo sempre recusa vem desmarcada no próximo celular igual.
      </Cabeca>
      {m && m.length === 0 && <p className="mt-3 text-sm text-fraco">Ainda vazio: aparece depois da primeira otimização.</p>}
      {m?.map((x) => (
        <div key={x.modelo} className="mt-4 text-sm">
          <p className="font-semibold">{x.modelo}</p>
          <ul className="mt-1 grid gap-1 sm:grid-cols-2">
            {x.etapas.map((e) => (
              <li key={e.id} title={e.motivo}>
                <span className={e.estado === "aceita" ? "text-ok" : e.estado === "recusa" ? "text-perigo" : "text-atencao"}>{e.estado === "aceita" ? "✓" : e.estado === "recusa" ? "✗" : "~"}</span>{" "}
                {NOMES_ETAPAS[e.id] ?? e.id}{e.estado !== "aceita" && e.motivo ? <span className="text-fraco"> · {e.motivo}</span> : null}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </Cartao>
  );
}

const NOMES_ETAPAS: Record<string, string> = {
  dexopt: "Manutenção antecipada (compilar pendentes)", sistema_leve: "Sistema mais leve", compilar_mais_usados: "Apps mais usados compilados",
  faxina_marca: "Tirar apps inúteis da marca", camera: "Câmera mais rápida", economia_off: "Desligar modo economia", joyose: "Desativar Joyose",
  destravar_video: "Destravar apps de vídeo", dns_anuncios: "Bloqueio de anúncios (DNS)", esquecidos: "Apps esquecidos dormindo",
  fantasmas: "Fim dos processos fantasmas", mais_processos: "Mais apps abertos", menos_processos: "Menos apps escondidos",
  xiaomi_interface_leve: "Interface leve (Xiaomi)", animacoes_rapidas: "Animações rápidas", congelador: "Congelador de apps",
  armazenamento: "Armazenamento rápido", art_cleanup: "Limpar código velho", cache: "Limpeza de cache",
};

/* ---------------------------------------------------------------- destravar um app */
const APPS_TRAVANDO: [string, string][] = [
  ["com.netflix.mediaclient", "Netflix"], ["com.google.android.youtube", "YouTube"], ["com.android.camera", "Câmera Xiaomi"],
  ["com.miui.gallery", "Galeria Xiaomi"], ["com.sec.android.app.camera", "Câmera Samsung"], ["com.amazon.avod.thirdpartyclient", "Prime Video"],
  ["com.disney.disneyplus", "Disney+"], ["com.globo.globotv", "Globoplay"], ["com.zhiliaoapp.musically", "TikTok"], ["com.instagram.android", "Instagram"],
];

function PainelDestravar({ d }: { d: Dispositivo }) {
  const { esperar, avisar } = useApp();
  const { ocupado, rodar } = useAcao();
  const [outro, setOutro] = useState("");
  async function destravar(pacote: string, nome: string) {
    await rodar(pacote, async () => {
      const t = await esperar(await api<Tarefa<{ feitos: string[] }>>("/turbo/destravar-app", { corpo: { serial: d.serial, pacote } }));
      if (t.estado === "erro") throw new Error(t.erro?.includes("não está instalado") ? `${nome} não está instalado neste celular.` : t.erro ?? "Falhou.");
      avisar({ tipo: "ok", duracao: 9000, texto: `${nome}: ${(t.resultado?.feitos ?? []).join(", ")}. Desfaz no Histórico.` });
    });
  }
  const valido = /^[\w.]+\.[\w.]+$/.test(outro.trim());
  return (
    <Cartao className="p-5">
      <Cabeca icone={<Wrench size={18} aria-hidden />} titulo="Um app específico travando?">
        Netflix engasgando, câmera demorando: compila o app por completo, tira ele da economia de bateria da marca, limpa o cache e reabre do zero.
      </Cabeca>
      <div className="mt-3 flex flex-wrap gap-2">
        {APPS_TRAVANDO.map(([p, n]) => (
          <Botao key={p} onClick={() => destravar(p, n)} disabled={!!ocupado}>{ocupado === p ? "Destravando..." : n}</Botao>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <input value={outro} onChange={(e) => setOutro(e.target.value)} placeholder="outro app (ex.: com.spotify.music)" aria-label="Pacote do app"
          className="min-w-56 flex-1 rounded-md border border-linha bg-superficie px-3 py-1.5 font-mono text-sm" />
        <Botao onClick={() => destravar(outro.trim(), outro.trim())} disabled={!!ocupado || !valido}>Destravar</Botao>
      </div>
    </Cartao>
  );
}

type Secao = "otimizar" | "apps" | "limpeza" | "seguranca" | "saude" | "desempenho" | "tecnico";
const SECOES: [Secao, string, string][] = [
  ["otimizar", "Otimizar", "Por que o celular trava e o conserto de cada causa, feito para ele."],
  ["apps", "Apps do sistema", "Tire propaganda e apps de fábrica (Xiaomi, Samsung, Motorola). Tudo volta com um clique."],
  ["limpeza", "Limpeza", "Bloqueio de anúncios, câmera, espaço, apps parados e memória."],
  ["seguranca", "Privacidade", "Quem usa câmera, microfone e localização, golpes em mensagens, app que age escondido e blindagem."],
  ["saude", "Bateria e espaço", "Saúde da bateria, o que ocupa espaço, limpeza de cache e lixo."],
  ["desempenho", "Desempenho", "Perfis prontos, ajustes, jogos, calor e rede."],
  ["tecnico", "Técnico", "Compilação manual, lista completa de apps de fábrica, manutenção e editor de configurações."],
];

function lerSecao(): Secao {
  try { const v = localStorage.getItem("celscan-otimizar"); return SECOES.some(([id]) => id === v) ? (v as Secao) : "otimizar"; }
  catch { return "otimizar"; }
}

export default function Turbo() {
  const { dispositivos } = useApp();
  const prontos = dispositivos.filter((x) => x.estado === "device");
  const [serial, setSerial] = useState<string | null>(null);
  const [secao, setSecaoEstado] = useState<Secao>(lerSecao);
  const setSecao = (v: Secao) => { setSecaoEstado(v); try { localStorage.setItem("celscan-otimizar", v); } catch { /* sem storage */ } };
  const d = prontos.find((x) => x.serial === serial) ?? prontos[0];
  const atual = SECOES.find(([id]) => id === secao)!;
  return (
    <div className="max-w-4xl space-y-6">
      <Titulo sub="Pelo cabo ou Wi-Fi, sem instalar nada no celular. Só entra o que tem efeito real, e tudo pode ser desfeito no Histórico.">
        Otimizar
      </Titulo>
      {prontos.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {prontos.map((x) => (
            <button key={x.serial} onClick={() => setSerial(x.serial)}
              className={`rounded-full border px-3 py-1 text-sm ${d?.serial === x.serial ? "border-ok bg-ok-suave text-ok" : "border-linha"}`}>
              {x.fabricante ? `${x.fabricante} ${x.modelo}` : x.serial}
            </button>
          ))}
        </div>
      )}
      {!d && <Cartao className="p-5"><p className="text-sm text-fraco">Conecte um celular (cabo ou Wi-Fi) e autorize a depuração para otimizar.</p></Cartao>}
      {d && (<>
        <div className="flex items-center gap-4">
          <Miniatura fabricante={d.fabricante} modelo={d.modelo} wifi={d.wifi} tamanho="lg" />
          <div>
            <p className="text-lg font-semibold">{d.fabricante ? `${d.fabricante} ${d.modelo}` : "Android"}</p>
            <p className="font-mono text-xs text-fraco">{d.android ? `Android ${d.android} · ` : ""}{d.wifi ? "Wi-Fi" : "USB"}</p>
          </div>
        </div>
        <div>
          <div className="abas" role="tablist" aria-label="Partes da otimização">
            {SECOES.map(([id, nome]) => (
              <button key={id} role="tab" aria-selected={secao === id} onClick={() => setSecao(id)}>{nome}</button>
            ))}
          </div>
          <p className="mt-3 text-sm text-fraco">{atual[2]}</p>
        </div>
        <PainelAtalhos serial={d.serial} compacto />
        <PainelGuia serial={d.serial} />
        <EmAndamento serial={d.serial} ignorar={secao === "otimizar" ? ["turbo_analise", "turbo_receita"] : []} />
        {secao === "otimizar" && (<>
          <PainelReceita d={d} />
          <PainelPerfis serial={d.serial} />
          <PainelDestravar d={d} />
          <PainelPontos serial={d.serial} />
          <PainelFicha d={d} />
        </>)}
        {secao === "apps" && <PainelAppsSistema d={d} />}
        {secao === "limpeza" && (<>
          <PainelFaxina d={d} />
          <PainelEsquecidosTurbo d={d} />
          <PainelRam d={d} />
          <PainelWhatsapp serial={d.serial} />
          <PainelEspaco serial={d.serial} />
        </>)}
        {secao === "seguranca" && (<>
          <PainelVigia serial={d.serial} />
          <PainelPrivacidade serial={d.serial} />
          <PainelGolpe serial={d.serial} />
          <PainelFlagrante serial={d.serial} />
          <PainelBlindagem serial={d.serial} />
        </>)}
        {secao === "saude" && (<>
          <PainelBateria serial={d.serial} />
          <Diagnostico serialFixo={d.serial} />
        </>)}
        {secao === "desempenho" && (<>
          <PainelAjustes d={d} />
          <PainelJogo d={d} />
          <PainelCalor d={d} />
          <PainelRede d={d} />
        </>)}
        {secao === "tecnico" && (<>
          <PainelAtalhos serial={d.serial} />
          <PainelCompat />
          <PainelCompilacao d={d} />
          <PainelDebloat d={d} />
          <PainelManutencao d={d} />
          <PainelEditor d={d} />
          <PainelIPhone />
        </>)}
      </>)}
    </div>
  );
}
