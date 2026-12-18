import { AlertTriangle, Camera, CheckCircle2, History, MapPin, Mic, Play, ShieldAlert, Smartphone, Wifi, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type Tarefa } from "../api";
import { useApp } from "../estado";
import { Botao, Cartao } from "../ui";

const q = (s: string) => encodeURIComponent(s);

function Cab({ icone, titulo, children }: { icone: React.ReactNode; titulo: string; children?: React.ReactNode }) {
  return (
    <div>
      <h2 className="flex items-center gap-2 font-semibold">{icone} {titulo}</h2>
      {children && <p className="mt-1 text-sm text-fraco">{children}</p>}
    </div>
  );
}

function quando(s: number | null | undefined) {
  if (s == null) return "—";
  if (s < 60) return "agora há pouco";
  if (s < 3600) return `há ${Math.round(s / 60)} min`;
  if (s < 86400) return `há ${Math.round(s / 3600)} h`;
  return `há ${Math.round(s / 86400)} dia(s)`;
}

/* ---------------------------------------------------------------- primeiro uso guiado */
interface ItemGuia { id: string; titulo: string; ok: boolean | null; como: string }
interface Guia { xiaomi: boolean; itens: ItemGuia[]; pronto: boolean; faltando: number }

/** Confere AO VIVO se o celular deixa o CelScan mexer. Some sozinho quando está tudo certo. */
export function PainelGuia({ serial }: { serial: string }) {
  const [g, setG] = useState<Guia | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [aberto, setAberto] = useState(false);
  const conferir = () => { setCarregando(true); api<Guia>(`/guia?serial=${q(serial)}`).then((x) => { setG(x); if (!x.pronto) setAberto(true); }).catch(() => undefined).finally(() => setCarregando(false)); };
  useEffect(conferir, [serial]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!g) return null;
  if (g.pronto && !aberto) {
    return <button className="text-sm text-ok" onClick={() => setAberto(true)}><CheckCircle2 size={14} className="mr-1 inline" aria-hidden />Celular pronto para otimizar (ver o que foi conferido)</button>;
  }
  return (
    <Cartao className={`p-5 ${g.pronto ? "" : "border-atencao/60"}`}>
      <Cab icone={g.pronto ? <CheckCircle2 size={18} className="text-ok" aria-hidden /> : <AlertTriangle size={18} className="text-atencao" aria-hidden />}
        titulo={g.pronto ? "Celular pronto" : `Antes de otimizar: falta${g.faltando > 1 ? "m" : ""} ${g.faltando} ajuste(s) no celular`}>
        {g.xiaomi && !g.pronto ? "No Xiaomi, sem isso as otimizações parecem feitas mas não ficam." : "Conferido agora no aparelho."}
      </Cab>
      <ul className="mt-3 space-y-2 text-sm">
        {g.itens.map((i) => (
          <li key={i.id} className="flex gap-2">
            {i.ok === true ? <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-ok" aria-label="ok" /> : i.ok === false ? <XCircle size={16} className="mt-0.5 shrink-0 text-perigo" aria-label="falta" /> : <span className="w-4 shrink-0 text-center text-fraco">–</span>}
            <span><span className="font-medium">{i.titulo}</span>{i.ok !== true && i.como && <span className="block text-fraco">{i.como}</span>}</span>
          </li>
        ))}
      </ul>
      <div className="mt-3 flex gap-2">
        <Botao onClick={conferir} disabled={carregando}>{carregando ? "Conferindo..." : "Conferir de novo"}</Botao>
        {g.pronto && <Botao variante="fantasma" onClick={() => setAberto(false)}>Fechar</Botao>}
      </div>
    </Cartao>
  );
}

/* ---------------------------------------------------------------- perfis de um toque */
interface Perfis { perfil: string; perfis: { id: string; titulo: string; descricao: string }[] }

export function PainelPerfis({ serial }: { serial: string }) {
  const { esperar, avisar } = useApp();
  const [p, setP] = useState<Perfis | null>(null);
  const [ocupado, setOcupado] = useState("");
  const carregar = () => api<Perfis>(`/perfis?serial=${q(serial)}`).then(setP).catch(() => undefined);
  useEffect(() => { carregar(); }, [serial]); // eslint-disable-line react-hooks/exhaustive-deps
  async function ligar(id: string, titulo: string) {
    setOcupado(id);
    try {
      const t = await esperar(await api<Tarefa<{ ok: boolean; feitos: string[]; falhas?: string[] }>>("/perfis", { corpo: { serial, perfil: id } }));
      if (t.estado !== "concluida") throw new Error(t.erro ?? "Não terminou.");
      const r = t.resultado;
      avisar({ tipo: r?.ok ? "ok" : "info", duracao: 9000, texto: `${titulo}: ${(r?.feitos ?? []).join(", ") || "pronto"}${r?.falhas?.length ? `. O Android não aceitou: ${r.falhas.join(", ")}` : ""}` });
      await carregar();
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  if (!p) return null;
  return (
    <Cartao className="p-5">
      <Cab icone={<Play size={18} aria-hidden />} titulo="Perfis de um toque">Troque o jeito do celular para o que você vai fazer agora. "Normal" volta tudo como estava antes do primeiro perfil.</Cab>
      <div className="mt-3 grid gap-2 sm:grid-cols-4">
        {p.perfis.map((x) => (
          <button key={x.id} onClick={() => ligar(x.id, x.titulo)} disabled={!!ocupado}
            className={`rounded-lg border p-3 text-left text-sm disabled:opacity-60 ${p.perfil === x.id ? "border-ok bg-ok-suave" : "border-linha hover:bg-superficie-2"}`}>
            <span className="block font-semibold">{x.titulo}{p.perfil === x.id ? " · ligado" : ""}{ocupado === x.id ? " ..." : ""}</span>
            <span className="text-fraco">{x.descricao}</span>
          </button>
        ))}
      </div>
    </Cartao>
  );
}

/* ---------------------------------------------------------------- ponto de restauração */
interface Ponto { id: string; data: number; motivo: string }

export function PainelPontos({ serial }: { serial: string }) {
  const { esperar, avisar } = useApp();
  const [pontos, setPontos] = useState<Ponto[]>([]);
  const [ocupado, setOcupado] = useState("");
  const carregar = () => api<{ pontos: Ponto[] }>(`/pontos?serial=${q(serial)}`).then((r) => setPontos(r.pontos)).catch(() => undefined);
  useEffect(() => { carregar(); }, [serial]); // eslint-disable-line react-hooks/exhaustive-deps
  async function salvar() {
    setOcupado("salvar");
    try { await esperar(await api<Tarefa>("/pontos", { corpo: { serial } })); avisar({ tipo: "ok", texto: "Ponto de restauração salvo." }); await carregar(); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  async function restaurar(pt: Ponto) {
    if (!window.confirm(`Voltar o celular ao estado de ${new Date(pt.data * 1000).toLocaleString("pt-BR")}?\n\nVolta configurações, apps tirados/desativados, permissões e ajustes de memória mexidos pelo CelScan. Não apaga nada que você instalou depois.`)) return;
    setOcupado(pt.id);
    try {
      const t = await esperar(await api<Tarefa<{ mudancas: number; ok: boolean; nao_voltaram: string[] }>>("/pontos/restaurar", { corpo: { serial, id: pt.id } }));
      if (t.estado !== "concluida") throw new Error(t.erro ?? "Não terminou.");
      const r = t.resultado!;
      avisar({ tipo: r.ok ? "ok" : "info", duracao: 10000, texto: r.ok ? `Pronto: ${r.mudancas} mudança(s) desfeitas, conferido.` : `${r.mudancas} mudança(s) desfeitas; o Android não deixou voltar: ${r.nao_voltaram.slice(0, 4).join(", ")}` });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  return (
    <Cartao className="p-5">
      <Cab icone={<History size={18} aria-hidden />} titulo="Ponto de restauração">Uma foto do celular. Toda otimização salva uma antes de mexer; "Voltar" desfaz tudo de uma vez (o Histórico continua desfazendo item por item).</Cab>
      <Botao className="mt-3" onClick={salvar} disabled={!!ocupado}>{ocupado === "salvar" ? "Salvando (≈40 s)..." : "Salvar ponto agora"}</Botao>
      {pontos.length > 0 && (
        <ul className="mt-3 divide-y divide-linha text-sm">
          {pontos.map((pt) => (
            <li key={pt.id} className="flex items-center justify-between gap-3 py-2">
              <span>{new Date(pt.data * 1000).toLocaleString("pt-BR")} <span className="text-fraco">· {pt.motivo}</span></span>
              <Botao variante="fantasma" onClick={() => restaurar(pt)} disabled={!!ocupado}>{ocupado === pt.id ? "Voltando..." : "Voltar a este ponto"}</Botao>
            </li>
          ))}
        </ul>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- privacidade */
interface Uso { s_atras: number | null; modo: string; agora: boolean }
interface AppPriv { pacote: string; usos: Record<string, Uso>; recente_s: number; agora: boolean; do_usuario: boolean }
const SENSOR: Record<string, [string, React.ReactNode]> = {
  camera: ["Câmera", <Camera key="c" size={14} aria-hidden />], microfone: ["Microfone", <Mic key="m" size={14} aria-hidden />],
  localizacao: ["Localização", <MapPin key="l" size={14} aria-hidden />],
};

export function PainelPrivacidade({ serial }: { serial: string }) {
  const { avisar } = useApp();
  const [apps, setApps] = useState<AppPriv[] | null>(null);
  const [ocupado, setOcupado] = useState("");
  const [sistema, setSistema] = useState(false);
  async function ler() {
    setOcupado("ler");
    try { setApps((await api<{ apps: AppPriv[] }>(`/privacidade?serial=${q(serial)}`)).apps); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  async function tirar(pacote: string, sensor: string) {
    setOcupado(`${pacote}:${sensor}`);
    try {
      const r = await api<{ ok: boolean }>("/privacidade/revogar", { corpo: { serial, pacote, sensor } });
      avisar({ tipo: r.ok ? "ok" : "erro", texto: r.ok ? `${pacote} não usa mais ${SENSOR[sensor][0].toLowerCase()}. Desfaz no Histórico.` : "O Android não aceitou tirar o acesso." });
      await ler();
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); setOcupado(""); }
  }
  const lista = (apps ?? []).filter((a) => sistema || a.do_usuario);
  return (
    <Cartao className="p-5">
      <Cab icone={<Camera size={18} aria-hidden />} titulo="Quem usou câmera, microfone e localização">O próprio Android anota cada uso. Pega app que abusa e espião disfarçado (últimos 7 dias).</Cab>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Botao onClick={ler} disabled={!!ocupado}>{ocupado === "ler" ? "Lendo..." : apps ? "Ler de novo" : "Ver quem usou"}</Botao>
        {apps && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={sistema} onChange={(e) => setSistema(e.target.checked)} /> Mostrar apps do sistema</label>}
      </div>
      {apps && lista.length === 0 && <p className="mt-3 text-sm text-ok">Nenhum app {sistema ? "" : "instalado por você "}usou câmera, microfone ou localização nos últimos 7 dias.</p>}
      {lista.length > 0 && (
        <ul className="mt-3 divide-y divide-linha text-sm">
          {lista.map((a) => (
            <li key={a.pacote} className="py-2">
              <span className="font-mono text-xs">{a.pacote}</span>{a.agora && <span className="ml-2 text-xs font-semibold text-perigo">USANDO AGORA</span>}
              <div className="mt-1 flex flex-wrap gap-2">
                {Object.entries(a.usos).map(([s, u]) => (
                  <span key={s} className="inline-flex items-center gap-1.5 rounded-full border border-linha px-2 py-0.5">
                    {SENSOR[s]?.[1]} {SENSOR[s]?.[0]} <span className="text-fraco">{u.agora ? "agora" : quando(u.s_atras)}</span>
                    <button className="text-destaque" onClick={() => tirar(a.pacote, s)} disabled={!!ocupado}>{ocupado === `${a.pacote}:${s}` ? "..." : "tirar"}</button>
                  </span>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- alerta de golpe */
interface Alerta { origem: string; texto: string; links: string[]; motivos: string[]; nota: number; nivel: string }

export function PainelGolpe({ serial }: { serial: string }) {
  const { avisar } = useApp();
  const [r, setR] = useState<{ alertas: Alerta[]; lidas: number; sms_disponivel: boolean; obs: string | null } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  async function verificar() {
    setOcupado(true);
    try { setR(await api(`/golpe?serial=${q(serial)}`)); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(false); }
  }
  return (
    <Cartao className="p-5">
      <Cab icone={<ShieldAlert size={18} aria-hidden />} titulo="Alerta de golpe (links e falso Pix)">Confere as notificações e SMS que chegaram: link encurtado, site que imita banco, terminação de golpe, isca de "conta bloqueada" ou "Pix devolvido".</Cab>
      <Botao className="mt-3" onClick={verificar} disabled={ocupado}>{ocupado ? "Conferindo..." : r ? "Conferir de novo" : "Conferir mensagens"}</Botao>
      {r && (
        <div className="mt-3 text-sm">
          {r.alertas.length === 0
            ? <p className="text-ok">Nenhum golpe nas {r.lidas} mensagem(ns) conferidas.</p>
            : (
              <ul className="space-y-2">
                {r.alertas.map((a, i) => (
                  <li key={i} className={`rounded-md border p-3 ${a.nivel === "ALTO" ? "border-perigo/60" : "border-atencao/60"}`}>
                    <span className={`mr-2 text-xs font-semibold ${a.nivel === "ALTO" ? "text-perigo" : "text-atencao"}`}>{a.nivel}</span>
                    <span className="text-fraco">{a.origem}</span>
                    <span className="mt-1 block">"{a.texto}"</span>
                    <ul className="mt-1 list-disc pl-5 text-fraco">{a.motivos.map((m) => <li key={m}>{m}</li>)}</ul>
                  </li>
                ))}
              </ul>
            )}
          {r.alertas.length > 0 && <p className="mt-2">Não toque nesses links. Se já tocou e digitou senha, troque a senha do banco e do e-mail agora.</p>}
          {r.obs && <p className="mt-2 text-fraco">{r.obs}</p>}
        </div>
      )}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- atalhos: modo desenvolvedor e sem fio */
export function PainelAtalhos({ serial, compacto = false }: { serial: string; compacto?: boolean }) {
  const { avisar } = useApp();
  const [ocupado, setOcupado] = useState("");
  async function fazer(id: string, f: () => Promise<{ ok: boolean; erro?: string; feitos?: string[]; obs?: string; endereco?: string }>, ok: string) {
    setOcupado(id);
    try {
      const r = await f();
      avisar({ tipo: r.ok ? "ok" : "erro", duracao: 9000, texto: r.ok ? `${ok}${r.feitos ? `: ${r.feitos.join(", ")}` : ""}${r.endereco ? ` (${r.endereco})` : ""}${r.obs ? `. ${r.obs}` : ""}` : (r.erro ?? "O celular não aceitou.") });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  const abrir = (tela: string, nome: string) => fazer(tela, () => api("/desenvolvedor/abrir", { corpo: { serial, tela } }), `${nome} aberta no celular`);
  const botoes = (
    <div className={`${compacto ? "" : "mt-3 "}flex flex-wrap gap-2`}>
      <Botao onClick={() => abrir("desenvolvedor", "Opções do desenvolvedor")} disabled={!!ocupado}>{ocupado === "desenvolvedor" ? "Abrindo..." : "Abrir Opções do desenvolvedor no celular"}</Botao>
      <Botao onClick={() => fazer("ligar", () => api("/desenvolvedor/ligar", { corpo: { serial } }), "Pronto")} disabled={!!ocupado}>{ocupado === "ligar" ? "Ligando..." : "Ligar Opções do desenvolvedor + tela acesa no cabo"}</Botao>
      {!compacto && <Botao variante="fantasma" onClick={() => abrir("sobre", "Sobre o telefone")} disabled={!!ocupado}>Abrir "Sobre o telefone"</Botao>}
      {!compacto && <Botao variante="fantasma" onClick={() => abrir("sem_fio", "Depuração sem fio")} disabled={!!ocupado}>Abrir Depuração sem fio</Botao>}
      <Botao onClick={() => fazer("semfio", () => api("/sem-fio/fixar", { corpo: { serial } }), "Conectado pelo Wi-Fi")} disabled={!!ocupado}><Wifi size={15} aria-hidden /> {ocupado === "semfio" ? "Passando para o Wi-Fi..." : "Deixar sem fio (tirar o cabo)"}</Botao>
    </div>
  );
  if (compacto) return <div className="flex flex-wrap items-center gap-2 text-sm"><span className="font-medium"><Smartphone size={14} className="mr-1 inline" aria-hidden />Modo desenvolvedor:</span>{botoes}</div>;
  return (
    <Cartao className="p-5">
      <Cab icone={<Smartphone size={18} aria-hidden />} titulo="Atalhos do celular">Abre direto no celular a tela certa (sem procurar no menu) e liga o que dá para ligar pelo cabo. "Deixar sem fio" passa a conexão para o Wi-Fi e o CelScan reconecta sozinho se cair.</Cab>
      {botoes}
    </Cartao>
  );
}

/* ---------------------------------------------------------------- vigia contínuo */
interface AlertaVigia { nivel: string; tipo: string; pacote: string; texto: string; quando: number }

export function PainelVigia({ serial }: { serial: string }) {
  const { tarefas } = useApp();
  const [r, setR] = useState<{ alertas: AlertaVigia[]; ligado: boolean } | null>(null);
  useEffect(() => {
    const ler = () => api<{ alertas: AlertaVigia[]; ligado: boolean }>(`/vigia?serial=${q(serial)}`).then(setR).catch(() => undefined);
    ler();
    const id = window.setInterval(ler, 15000);
    return () => window.clearInterval(id);
  }, [serial, tarefas]);
  if (!r) return null;
  return (
    <Cartao className="p-5">
      <Cab icone={<ShieldAlert size={18} aria-hidden />} titulo={`Vigia contínuo ${r.ligado ? "· ligado" : "· desligado"}`}>
        Enquanto o celular está conectado, o CelScan confere a cada 30 s: app novo instalado, acessibilidade ou leitor de notificações ligado, administrador novo e anúncio por cima de outro app. Avisa na hora em qualquer tela.{r.ligado ? "" : " Ligue em Configurações."}
      </Cab>
      {r.alertas.length === 0
        ? <p className="mt-3 text-sm text-ok">Nada suspeito desde que o celular conectou.</p>
        : (
          <ul className="mt-3 space-y-1 text-sm">
            {r.alertas.map((a, i) => (
              <li key={i}><span className={a.nivel === "ALTO" ? "text-perigo" : a.nivel === "MÉDIO" ? "text-atencao" : "text-fraco"}>{a.nivel}</span> <span className="text-fraco">{new Date(a.quando * 1000).toLocaleTimeString("pt-BR")}</span> · {a.texto}</li>
            ))}
          </ul>
        )}
    </Cartao>
  );
}
