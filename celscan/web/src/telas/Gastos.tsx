import { BatteryWarning, HardDrive } from "lucide-react";
import { useState } from "react";
import { api, type Tarefa } from "../api";
import { useApp } from "../estado";
import { Botao, Cartao } from "../ui";

interface AppBateria { uid: number; pacotes: string[]; nome: string | null; usuario: boolean; mah: number; pct: number | null; acordado_min: number }
interface Bateria { dreno_mah: number; capacidade_mah: number | null; apps: AppBateria[]; obs: string }

/** Quem gastou a bateria desde a última carga completa, com o botão para segurar o app. */
export function PainelBateria({ serial }: { serial: string }) {
  const { avisar } = useApp();
  const [r, setR] = useState<Bateria | null>(null);
  const [ocupado, setOcupado] = useState("");
  const [limitados, setLimitados] = useState<Set<string>>(new Set());

  async function medir() {
    setOcupado("medir");
    try { setR(await api<Bateria>(`/gastos/bateria?serial=${encodeURIComponent(serial)}`)); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  async function limitar(pacote: string) {
    setOcupado(pacote);
    try {
      const x = await api<{ apps: { ok: boolean }[] }>("/turbo/segundo-plano", { corpo: { serial, pacotes: [pacote], permitir: false } });
      if (x.apps[0]?.ok) { setLimitados((s) => new Set(s).add(pacote)); avisar({ tipo: "ok", texto: "O app agora só roda aberto. Dá para desfazer no Histórico." }); }
      else avisar({ tipo: "info", texto: "Esse app é protegido (sistema, teclado ou essencial)." });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }

  return (
    <Cartao className="p-5">
      <h2 className="flex items-center gap-2 font-semibold"><BatteryWarning size={18} aria-hidden /> Quem gasta a bateria</h2>
      <p className="mt-1 text-sm text-fraco">Consumo por app desde a última carga completa e quanto tempo cada um impediu o celular de dormir.</p>
      <Botao className="mt-3" onClick={medir} disabled={!!ocupado}>{ocupado === "medir" ? "Lendo..." : r ? "Ler de novo" : "Ver quem gasta"}</Botao>
      <TesteBateria serial={serial} />
      {r && (
        <div className="mt-3 text-sm">
          <p className="text-fraco">{r.dreno_mah.toLocaleString("pt-BR")} mAh gastos{r.capacidade_mah ? ` (bateria de ${r.capacidade_mah.toLocaleString("pt-BR")} mAh)` : ""}.</p>
          <ul className="mt-2 divide-y divide-linha">
            {r.apps.slice(0, 15).map((a) => {
              const pkg = a.pacotes[0];
              return (
                <li key={a.uid} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0">
                    <span className="block truncate font-mono">{a.nome ?? a.pacotes.join(", ")}</span>
                    <span className="text-fraco numeros">{a.pct != null ? `${a.pct}% · ` : ""}{a.mah} mAh{a.acordado_min >= 1 ? ` · acordado ${a.acordado_min} min` : ""}</span>
                  </span>
                  {a.usuario && pkg && (limitados.has(pkg) ? <span className="text-ok">Limitado</span> :
                    <Botao onClick={() => limitar(pkg)} disabled={!!ocupado}>{ocupado === pkg ? "..." : "Só rodar aberto"}</Botao>)}
                </li>
              );
            })}
          </ul>
          <p className="mt-2 text-fraco">{r.obs}</p>
        </div>
      )}
    </Cartao>
  );
}

interface Espaco {
  livre_gb: number | null; total_gb: number | null;
  grandes: { caminho: string; mb: number }[];
  duplicados: { mb: number; arquivos: string[]; sobra_mb: number }[];
  velhos: { id: string; nome: string; arquivos: number; mb: number }[];
}

const nomeArq = (c: string) => c.split("/").pop() ?? c;
const mb = (x: number) => x >= 1024 ? `${(x / 1024).toFixed(1)} GB` : `${Math.round(x)} MB`;

/** O que ocupa o espaço. Tudo que for apagado é copiado antes para o PC. */
export function PainelEspaco({ serial }: { serial: string }) {
  const { esperar, avisar } = useApp();
  const [r, setR] = useState<Espaco | null>(null);
  const [sel, setSel] = useState<Set<string>>(new Set());
  const [ocupado, setOcupado] = useState("");

  async function analisar() {
    setOcupado("analisar"); setSel(new Set());
    try {
      const t = await esperar(await api<Tarefa<Espaco>>("/gastos/espaco", { corpo: { serial } }));
      if (t.estado === "erro") throw new Error(t.erro ?? "Falhou.");
      setR(t.resultado);
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  async function apagar(corpo: { caminhos?: string[]; pasta_velha?: string }, rotulo: string) {
    if (!window.confirm(`${rotulo}\n\nUma cópia vai para a pasta "CelScan Backups" deste PC antes de apagar no celular.`)) return;
    setOcupado("apagar");
    try {
      const t = await esperar(await api<Tarefa<{ apagados: unknown[]; falhas: unknown[]; backup: string | null }>>("/gastos/apagar", { corpo: { serial, caminhos: [], ...corpo, backup: true } }));
      const x = t.resultado;
      if (x) avisar({ tipo: x.falhas.length ? "info" : "ok", duracao: 10000, texto: `${x.apagados.length} arquivo(s) apagado(s)${x.falhas.length ? `, ${x.falhas.length} falharam` : ""}. Cópia em: ${x.backup}` });
      await analisar();
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); setOcupado(""); }
  }
  const alternar = (c: string) => setSel((s) => { const n = new Set(s); if (n.has(c)) n.delete(c); else n.add(c); return n; });
  const extras = (r?.duplicados ?? []).flatMap((d) => d.arquivos.slice(1));

  return (
    <Cartao className="p-5">
      <h2 className="flex items-center gap-2 font-semibold"><HardDrive size={18} aria-hidden /> Espaço</h2>
      <p className="mt-1 text-sm text-fraco">Arquivos grandes, repetidos e mídia velha. Antes de apagar, o CelScan copia tudo para este PC.</p>
      <Botao className="mt-3" onClick={analisar} disabled={!!ocupado}>{ocupado === "analisar" ? "Procurando (≈1 min)..." : r ? "Procurar de novo" : "Ver o que ocupa espaço"}</Botao>
      {r && (
        <div className="mt-3 space-y-4 text-sm">
          {r.livre_gb != null && <p><b>{r.livre_gb} GB livres</b> de {r.total_gb} GB.</p>}
          {r.velhos.length > 0 && (
            <div>
              <p className="font-semibold">Mídia com mais de 6 meses</p>
              <ul className="mt-1 space-y-1">
                {r.velhos.map((v) => (
                  <li key={v.id} className="flex items-center justify-between gap-3">
                    <span>{v.nome}: {v.arquivos} arquivo(s), {mb(v.mb)}</span>
                    <Botao onClick={() => apagar({ pasta_velha: v.id }, `Apagar ${v.arquivos} arquivo(s) antigos de ${v.nome}?`)} disabled={!!ocupado}>Guardar no PC e apagar</Botao>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {r.duplicados.length > 0 && (
            <div className="flex items-center justify-between gap-3">
              <span><b>{extras.length} cópia(s) repetida(s)</b> ocupando {mb(r.duplicados.reduce((a, d) => a + d.sobra_mb, 0))} (fica 1 de cada).</span>
              <Botao onClick={() => apagar({ caminhos: extras }, `Apagar ${extras.length} cópia(s) repetida(s)? Fica sempre uma de cada.`)} disabled={!!ocupado}>Apagar repetidos</Botao>
            </div>
          )}
          {r.grandes.length > 0 && (
            <div>
              <p className="font-semibold">Maiores arquivos</p>
              <ul className="mt-1 divide-y divide-linha">
                {r.grandes.slice(0, 20).map((g) => (
                  <li key={g.caminho}><label className="flex cursor-pointer items-center gap-2 py-1">
                    <input type="checkbox" checked={sel.has(g.caminho)} onChange={() => alternar(g.caminho)} />
                    <span className="min-w-0 flex-1 truncate" title={g.caminho}>{nomeArq(g.caminho)}</span>
                    <span className="numeros text-fraco">{mb(g.mb)}</span>
                  </label></li>
                ))}
              </ul>
              {sel.size > 0 && <Botao className="mt-2" variante="primario" onClick={() => apagar({ caminhos: [...sel] }, `Apagar ${sel.size} arquivo(s)?`)} disabled={!!ocupado}>Guardar no PC e apagar ({sel.size})</Botao>}
            </div>
          )}
          {!r.velhos.length && !r.duplicados.length && !r.grandes.length && <p className="text-ok">Nada grande sobrando.</p>}
        </div>
      )}
    </Cartao>
  );
}

interface Descarga { ok: boolean; erro?: string; minutos?: number; media_ma?: number; pct_hora?: number; autonomia_h?: number; capacidade_atual_mah?: number; veredito?: string; nivel_inicio?: number; nivel_fim?: number }

/** Teste real: quanto a bateria cai em N minutos de uso (pelo Wi-Fi, sem o cabo carregando). */
function TesteBateria({ serial }: { serial: string }) {
  const { esperar, avisar } = useApp();
  const [min, setMin] = useState(10);
  const [r, setR] = useState<Descarga | null>(null);
  const [ocupado, setOcupado] = useState(false);
  async function rodar() {
    setOcupado(true); setR(null);
    try {
      const t = await esperar(await api<Tarefa<Descarga>>("/gastos/teste-bateria", { corpo: { serial, minutos: min } }));
      if (t.estado === "erro") throw new Error(t.erro ?? "Falhou.");
      setR(t.resultado);
      if (t.resultado && !t.resultado.ok) avisar({ tipo: "erro", texto: t.resultado.erro ?? "Não deu para medir." });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(false); }
  }
  return (
    <div className="mt-4 rounded-md border border-linha p-3 text-sm">
      <p className="font-semibold">Teste de bateria de verdade</p>
      <p className="text-fraco">Mede quanto a bateria cai usando o celular normalmente. Precisa estar SEM carregar: use "Deixar sem fio" (aba Técnico) e tire o cabo.</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {[5, 10, 20].map((m) => <button key={m} onClick={() => setMin(m)} className={`rounded-full border px-3 py-1 ${min === m ? "border-ok bg-ok-suave text-ok" : "border-linha"}`}>{m} min</button>)}
        <Botao onClick={rodar} disabled={ocupado}>{ocupado ? "Medindo..." : "Começar o teste"}</Botao>
      </div>
      {r?.ok && (
        <ul className="mt-2 space-y-0.5">
          <li>Caiu de {r.nivel_inicio}% para {r.nivel_fim}% em {r.minutos} min{r.pct_hora != null ? ` (${r.pct_hora}% por hora)` : ""}</li>
          {r.media_ma != null && <li>Consumo médio: <b>{r.media_ma} mA</b> · {r.veredito}</li>}
          {r.autonomia_h != null && <li>Nesse ritmo, a bateria cheia dura cerca de <b>{r.autonomia_h} h</b></li>}
          {r.capacidade_atual_mah != null && <li className="text-fraco">Capacidade real estimada hoje: {r.capacidade_atual_mah.toLocaleString("pt-BR")} mAh</li>}
        </ul>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- WhatsApp */
interface TipoWa { id: string; nome: string; arquivos: number; mb: number; mb_3meses: number; mb_1ano: number; arquivos_3meses: number; arquivos_1ano: number }

export function PainelWhatsapp({ serial }: { serial: string }) {
  const { esperar, avisar } = useApp();
  const [r, setR] = useState<{ tipos: TipoWa[]; total_mb: number; obs: string } | null>(null);
  const [sel, setSel] = useState<Set<string>>(new Set(["videos", "status", "gifs"]));
  const [dias, setDias] = useState(90);
  const [ocupado, setOcupado] = useState("");
  async function ler() {
    setOcupado("ler");
    try { setR(await api(`/whatsapp?serial=${encodeURIComponent(serial)}`)); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  const estimado = (r?.tipos ?? []).filter((t) => sel.has(t.id)).reduce((a, t) => a + (dias >= 365 ? t.mb_1ano : dias >= 90 ? t.mb_3meses : t.mb), 0);
  async function limpar() {
    if (!window.confirm(`Apagar do WhatsApp: ${[...sel].length} tipo(s), arquivos com mais de ${dias} dia(s) (≈ ${mb(estimado)})?\n\nUma cópia vai para "CelScan Backups" neste PC antes.`)) return;
    setOcupado("limpar");
    try {
      const t = await esperar(await api<Tarefa<{ apagados: unknown[]; falhas: unknown[]; backup: string | null }>>("/whatsapp/limpar", { corpo: { serial, tipos: [...sel], dias, backup: true } }));
      const x = t.resultado;
      if (x) avisar({ tipo: x.falhas.length ? "info" : "ok", duracao: 10000, texto: `${x.apagados.length} arquivo(s) apagado(s) do WhatsApp. Cópia em: ${x.backup}` });
      await ler();
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  const alternar = (id: string) => setSel((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  return (
    <Cartao className="p-5">
      <h2 className="flex items-center gap-2 font-semibold"><HardDrive size={18} aria-hidden /> WhatsApp</h2>
      <p className="mt-1 text-sm text-fraco">O que mais enche o celular: fotos, vídeos, áudios, figurinhas e status, por tipo e idade. Tudo vai para o PC antes de apagar.</p>
      <Botao className="mt-3" onClick={ler} disabled={!!ocupado}>{ocupado === "ler" ? "Lendo..." : r ? "Ler de novo" : "Ver quanto o WhatsApp ocupa"}</Botao>
      {r && (
        <div className="mt-3 text-sm">
          <p><b>{mb(r.total_mb)}</b> no total.</p>
          <ul className="mt-2 divide-y divide-linha">
            {r.tipos.map((t) => (
              <li key={t.id}><label className="flex cursor-pointer items-center gap-2 py-1.5">
                <input type="checkbox" checked={sel.has(t.id)} onChange={() => alternar(t.id)} />
                <span className="flex-1">{t.nome} <span className="text-fraco">({t.arquivos.toLocaleString("pt-BR")})</span></span>
                <span className="numeros">{mb(t.mb)}</span>
                <span className="numeros w-40 text-right text-xs text-fraco">{mb(t.mb_3meses)} &gt;3 meses · {mb(t.mb_1ano)} &gt;1 ano</span>
              </label></li>
            ))}
          </ul>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span>Apagar o que tem mais de</span>
            {[[0, "qualquer idade"], [90, "3 meses"], [365, "1 ano"]].map(([d, n]) => (
              <button key={d} onClick={() => setDias(d as number)} className={`rounded-full border px-3 py-1 ${dias === d ? "border-ok bg-ok-suave text-ok" : "border-linha"}`}>{n}</button>
            ))}
            <Botao variante="primario" onClick={limpar} disabled={!!ocupado || sel.size === 0}>{ocupado === "limpar" ? "Guardando e apagando..." : `Guardar no PC e apagar (≈ ${mb(estimado)})`}</Botao>
          </div>
          <p className="mt-2 text-fraco">{r.obs}</p>
        </div>
      )}
    </Cartao>
  );
}
