import { Layers } from "lucide-react";
import { useState } from "react";
import { api, urlApi, urlLaudo, type Tarefa, type Varredura } from "../api";
import { useApp } from "../estado";
import { Botao, Cartao, Titulo } from "../ui";
import { EmAndamento } from "./Andamento";

interface Estado { fase: string; erro?: string; laudo?: number; relatorio?: string; ameacas?: number; etapas?: string }
interface Etapa { id: string; marcada: boolean }

/** Vários celulares de uma vez no balcão: cada um verifica e otimiza na sua própria fila, todos ao mesmo tempo. */
export default function Fila() {
  const { dispositivos, esperar, avisar } = useApp();
  const prontos = dispositivos.filter((d) => d.estado === "device");
  const [sel, setSel] = useState<Set<string>>(new Set());
  const [verificar, setVerificar] = useState(true);
  const [otimizar, setOtimizar] = useState(true);
  const [estado, setEstado] = useState<Record<string, Estado>>({});
  const [rodando, setRodando] = useState(false);
  const marcar = (s: string) => setSel((x) => { const n = new Set(x); if (n.has(s)) n.delete(s); else n.add(s); return n; });
  const por = (serial: string, e: Partial<Estado>) => setEstado((x) => ({ ...x, [serial]: { ...(x[serial] ?? { fase: "" }), ...e } }));

  async function umCelular(serial: string) {
    try {
      if (verificar) {
        por(serial, { fase: "Verificando vírus" });
        const t = await esperar(await api<Tarefa<Varredura>>("/varreduras", { corpo: { serial, modo: "rapido" } }));
        if (t.estado !== "concluida" || !t.resultado) throw new Error(t.erro ?? "A verificação não terminou.");
        const v = t.resultado;
        por(serial, { laudo: v.varredura_id, ameacas: v.resultados.filter((r) => r.nivel === "ALTO").length });
      }
      if (otimizar) {
        por(serial, { fase: "Analisando para otimizar" });
        const a = await esperar(await api<Tarefa<{ etapas: Etapa[] }>>("/turbo/receita/analisar", { corpo: { serial } }));
        if (a.estado !== "concluida" || !a.resultado) throw new Error(a.erro ?? "A análise não terminou.");
        const ids = a.resultado.etapas.filter((e) => e.marcada && e.id !== "aviso_calor").map((e) => e.id);
        por(serial, { fase: `Otimizando (${ids.length} etapas)` });
        const r = await esperar(await api<Tarefa<{ etapas: { ok: boolean }[]; relatorio_id?: string }>>("/turbo/receita", { corpo: { serial, etapas: ids } }));
        if (r.estado !== "concluida" || !r.resultado) throw new Error(r.erro ?? "A otimização não terminou.");
        const ok = r.resultado.etapas.filter((e) => e.ok).length;
        por(serial, { relatorio: r.resultado.relatorio_id, etapas: `${ok} de ${r.resultado.etapas.length} etapas` });
      }
      por(serial, { fase: "Pronto" });
    } catch (e) { por(serial, { fase: "Parou", erro: (e as Error).message }); }
  }

  async function comecar() {
    const alvos = [...sel].filter((s) => prontos.some((d) => d.serial === s));
    if (!alvos.length) return;
    setRodando(true);
    await Promise.all(alvos.map(umCelular)); // cada celular na sua conexão: rodam ao mesmo tempo
    setRodando(false);
    avisar({ tipo: "ok", texto: `${alvos.length} celular(es) terminados. Laudos e relatórios abaixo.` });
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-8">
      <Titulo>Vários celulares</Titulo>
      <p className="text-fraco">Conecte vários celulares (cabo ou Wi-Fi) e rode tudo de uma vez: cada um verifica e otimiza ao mesmo tempo, com laudo e relatório em PDF de cada um.</p>
      <Cartao className="p-5">
        <h2 className="flex items-center gap-2 font-semibold"><Layers size={18} aria-hidden /> Celulares conectados ({prontos.length})</h2>
        {prontos.length === 0 && <p className="mt-2 text-sm text-fraco">Nenhum celular pronto. Conecte e aceite a depuração USB em cada um.</p>}
        <ul className="mt-3 space-y-3">
          {prontos.map((d) => {
            const e = estado[d.serial];
            return (
              <li key={d.serial} className="rounded-md border border-linha p-3 text-sm">
                <label className="flex cursor-pointer items-center gap-3">
                  <input type="checkbox" checked={sel.has(d.serial)} onChange={() => marcar(d.serial)} disabled={rodando} />
                  <span className="font-medium">{`${d.fabricante ?? ""} ${d.modelo ?? ""}`.trim() || d.serial}</span>
                  <span className="font-mono text-xs text-fraco">{d.serial}</span>
                  {e && <span className={`ml-auto ${e.fase === "Pronto" ? "text-ok" : e.erro ? "text-perigo" : "text-fraco"}`}>{e.fase}</span>}
                </label>
                <div className="mt-2"><EmAndamento serial={d.serial} /></div>
                {e?.erro && <p className="mt-1 text-perigo">{e.erro}</p>}
                {(e?.laudo || e?.relatorio) && (
                  <p className="mt-2 flex flex-wrap gap-4">
                    {e.laudo && <a className="text-destaque underline" href={urlLaudo(e.laudo, "cliente")} download>Laudo de vírus (PDF){e.ameacas ? ` · ${e.ameacas} ameaça(s)` : " · limpo"}</a>}
                    {e.relatorio && <a className="text-destaque underline" href={urlApi(`/turbo/relatorio/${e.relatorio}.pdf`)} download>Relatório da otimização (PDF) · {e.etapas}</a>}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
        <div className="mt-4 flex flex-wrap items-center gap-4 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" checked={verificar} onChange={(e) => setVerificar(e.target.checked)} disabled={rodando} /> Verificar vírus (rápido)</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={otimizar} onChange={(e) => setOtimizar(e.target.checked)} disabled={rodando} /> Otimizar (etapas recomendadas)</label>
          <Botao variante="primario" onClick={comecar} disabled={rodando || sel.size === 0 || (!verificar && !otimizar)}>{rodando ? "Rodando..." : `Começar em ${sel.size} celular(es)`}</Botao>
          {prontos.length > 1 && <button className="text-destaque" onClick={() => setSel(new Set(prontos.map((d) => d.serial)))} disabled={rodando}>Marcar todos</button>}
        </div>
      </Cartao>
    </div>
  );
}
