import { HardDriveDownload, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type Tarefa } from "../api";
import { useApp } from "../estado";
import { Botao, Cartao, Titulo } from "../ui";
import { EmAndamento } from "./Andamento";

interface Bkp { pasta: string; nome: string; arquivos: number; apps: number; contatos: boolean; data: number }

/** Formatar sem perder nada: tudo para o PC antes, tudo de volta depois. */
export default function Formatar() {
  const { dispositivos, esperar, avisar } = useApp();
  const prontos = dispositivos.filter((d) => d.estado === "device");
  const [serial, setSerial] = useState("");
  const [lista, setLista] = useState<Bkp[]>([]);
  const [maxMb, setMaxMb] = useState(1024);
  const [ocupado, setOcupado] = useState("");
  const [opc, setOpc] = useState({ arquivos: true, apps: true, contatos: true });
  const alvo = serial || prontos[0]?.serial || "";
  const carregar = () => api<{ backups: Bkp[] }>("/formatar/backups").then((r) => setLista(r.backups)).catch(() => undefined);
  useEffect(() => { carregar(); }, []);

  async function guardar() {
    setOcupado("guardar");
    try {
      const t = await esperar(await api<Tarefa<{ pasta: string; arquivos: number; apps: number; contatos: number; obs?: string; grandes_demais: { pacote: string; mb: number }[] }>>("/formatar/backup", { corpo: { serial: alvo, max_mb: maxMb } }));
      if (t.estado !== "concluida" || !t.resultado) throw new Error(t.erro ?? "Não terminou.");
      const r = t.resultado;
      avisar({ tipo: "ok", duracao: 15000, texto: `Guardado no PC: ${r.arquivos} arquivo(s), ${r.apps} app(s), ${r.contatos} contato(s).${r.grandes_demais.length ? ` ${r.grandes_demais.length} app(s) grandes ficaram de fora (baixe pela Play Store).` : ""}${r.obs ? ` ${r.obs}` : ""}` });
      await carregar();
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }
  async function devolver(b: Bkp) {
    if (!window.confirm(`Devolver o backup "${b.nome}" para este celular?`)) return;
    setOcupado(b.pasta);
    try {
      const t = await esperar(await api<Tarefa<{ arquivos: number; apps: number; falhas: { item: string; erro: string }[]; obs_contatos?: string }>>("/formatar/restaurar", { corpo: { serial: alvo, pasta: b.pasta, ...opc } }));
      if (t.estado !== "concluida" || !t.resultado) throw new Error(t.erro ?? "Não terminou.");
      const r = t.resultado;
      avisar({ tipo: r.falhas.length ? "info" : "ok", duracao: 15000, texto: `Devolvido: ${r.arquivos} arquivo(s) e ${r.apps} app(s).${r.falhas.length ? ` ${r.falhas.length} item(ns) falharam.` : ""} ${r.obs_contatos ?? ""}` });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(""); }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-8">
      <Titulo>Formatar sem perder nada</Titulo>
      <p className="text-fraco">1) Guarde tudo no PC. 2) Formate o celular (Configurações &gt; Restaurar dados de fábrica). 3) Ligue a depuração USB de novo e devolva tudo.</p>
      {prontos.length > 1 && (
        <select value={alvo} onChange={(e) => setSerial(e.target.value)} className="rounded-md border border-linha bg-superficie px-3 py-2" aria-label="Celular">
          {prontos.map((d) => <option key={d.serial} value={d.serial}>{`${d.fabricante ?? ""} ${d.modelo ?? ""}`.trim() || d.serial}</option>)}
        </select>
      )}
      {!alvo && <p className="text-atencao">Conecte o celular para guardar ou devolver.</p>}
      {alvo && <EmAndamento serial={alvo} />}
      <Cartao className="p-5">
        <h2 className="flex items-center gap-2 font-semibold"><HardDriveDownload size={18} aria-hidden /> 1. Guardar tudo no PC</h2>
        <p className="mt-1 text-sm text-fraco">Fotos, vídeos, WhatsApp (mídia e backup local das conversas), documentos, downloads, músicas, os apps instalados (APK) e os contatos. Login e progresso dentro dos apps ficam na conta de cada app (WhatsApp: backup do Google Drive; jogos: Play Games).</p>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span>Apps maiores que</span>
          {[[300, "300 MB"], [1024, "1 GB"], [20000, "sem limite"]].map(([v, n]) => (
            <button key={v} onClick={() => setMaxMb(v as number)} className={`rounded-full border px-3 py-1 ${maxMb === v ? "border-ok bg-ok-suave text-ok" : "border-linha"}`}>{n}</button>
          ))}
          <span className="text-fraco">ficam de fora (jogos grandes baixam mais rápido pela Play Store)</span>
        </div>
        <Botao className="mt-3" variante="primario" onClick={guardar} disabled={!alvo || !!ocupado}>{ocupado === "guardar" ? "Guardando..." : "Guardar tudo no PC"}</Botao>
      </Cartao>
      <Cartao className="p-5">
        <h2 className="flex items-center gap-2 font-semibold"><RotateCcw size={18} aria-hidden /> 3. Devolver no celular formatado</h2>
        <div className="mt-2 flex flex-wrap gap-4 text-sm">
          {(["arquivos", "apps", "contatos"] as const).map((k) => (
            <label key={k} className="flex items-center gap-2"><input type="checkbox" checked={opc[k]} onChange={(e) => setOpc({ ...opc, [k]: e.target.checked })} /> {k === "arquivos" ? "Arquivos (cada um na pasta de antes)" : k === "apps" ? "Reinstalar os apps" : "Contatos"}</label>
          ))}
        </div>
        {lista.length === 0 && <p className="mt-3 text-sm text-fraco">Nenhum backup ainda.</p>}
        <ul className="mt-3 divide-y divide-linha text-sm">
          {lista.map((b) => (
            <li key={b.pasta} className="flex items-center justify-between gap-3 py-2">
              <span><b>{b.nome}</b> <span className="text-fraco">· {new Date(b.data * 1000).toLocaleString("pt-BR")} · {b.arquivos} arquivo(s), {b.apps} app(s){b.contatos ? ", contatos" : ""}</span></span>
              <Botao onClick={() => devolver(b)} disabled={!alvo || !!ocupado}>{ocupado === b.pasta ? "Devolvendo..." : "Devolver"}</Botao>
            </li>
          ))}
        </ul>
      </Cartao>
    </div>
  );
}
