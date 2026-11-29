import { useEffect, useState } from "react";
import { api, type Tarefa } from "../api";
import { useApp } from "../estado";
import { Botao, Cartao, Titulo } from "../ui";
import { aplicarTema, coresDoLogo, lerCoresLoja, MODELOS, salvarCoresLoja, TEMAS } from "../tema";

interface ItemDiag { item: string; ok: boolean | null; detalhe: string; dica: string }

/** "Verificar o CelScan": confere a instalação (ADB, componentes, banco, bases) antes de culpar o celular. */
function Autodiagnostico() {
  const [itens, setItens] = useState<ItemDiag[] | null>(null);
  const [lendo, setLendo] = useState(false);
  const [erro, setErro] = useState("");
  async function verificar() {
    setLendo(true); setErro("");
    try { setItens((await api<{ itens: ItemDiag[] }>("/autodiagnostico")).itens); }
    catch (e) { setErro((e as Error).message); }
    finally { setLendo(false); }
  }
  const falhas = itens?.filter((i) => i.ok === false).length ?? 0;
  return (
    <Cartao className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-semibold">Verificar o CelScan</h2>
          <p className="mt-1 text-sm text-fraco">Confere se a instalação está inteira: ADB, componentes, banco do histórico e listas de ameaças.</p>
        </div>
        <Botao onClick={verificar} disabled={lendo}>{lendo ? "Verificando..." : itens ? "Verificar de novo" : "Verificar agora"}</Botao>
      </div>
      {erro && <p className="mt-3 text-sm text-perigo" role="alert">{erro}</p>}
      {itens && (
        <>
          <p className={`mt-3 text-sm font-semibold ${falhas ? "text-perigo" : "text-ok"}`} role="status">
            {falhas ? `${falhas} problema(s) na instalação.` : "Tudo certo com o CelScan."}
          </p>
          <ul className="mt-2 divide-y divide-linha text-sm">
            {itens.map((i) => (
              <li key={i.item} className="py-1.5">
                <span className={`mr-2 font-mono ${i.ok === false ? "text-perigo" : i.ok ? "text-ok" : "text-fraco"}`} aria-hidden>{i.ok === false ? "✗" : i.ok ? "✓" : "•"}</span>
                <span className="font-medium">{i.item}</span> <span className="text-fraco">— {i.detalhe}</span>
                {i.dica && <span className="block pl-6 text-xs text-atencao">{i.dica}</span>}
              </li>
            ))}
          </ul>
        </>
      )}
    </Cartao>
  );
}

function SomAoTerminar() {
  const [ligado, setLigado] = useState(() => { try { return localStorage.getItem("celscan-som") === "1"; } catch { return false; } });
  function trocar(v: boolean) {
    setLigado(v);
    try { localStorage.setItem("celscan-som", v ? "1" : "0"); } catch { /* sem storage */ }
  }
  return (
    <Cartao className="p-5">
      <label className="flex cursor-pointer items-center justify-between gap-4">
        <span><span className="block font-semibold">Bipe ao terminar a análise</span>
          <span className="text-sm text-fraco">Útil quando você deixa o celular analisando e vai atender outro cliente.</span></span>
        <input type="checkbox" className="h-5 w-5" checked={ligado} onChange={(e) => trocar(e.target.checked)} />
      </label>
    </Cartao>
  );
}

interface Config { chave_virustotal: string | null; offline: boolean; tema: string; pasta_dados: string; canal_atualizacao: string; usar_agente: boolean; agente_disponivel: boolean; auto_otimizar?: boolean; vigiar?: boolean; atualizar_sozinho?: boolean; dias_retorno: number; contato_loja: string; nome_loja?: string; garantia?: string; tem_logo?: boolean; abusech_chave?: string | null }


interface ResumoAssin { baixadas: number; proprias: number; idade_h: number | null; tem_chave: boolean }

function Assinaturas() {
  const { avisar } = useApp();
  const [r, setR] = useState<ResumoAssin | null>(null);
  const [chave, setChave] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const carregar = () => api<ResumoAssin>("/assinaturas").then(setR).catch(() => undefined);
  useEffect(() => { carregar(); }, []);
  async function rodar(f: () => Promise<unknown>, ok: string) {
    setOcupado(true);
    try { await f(); avisar({ tipo: "ok", texto: ok }); await carregar(); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
    finally { setOcupado(false); }
  }
  async function importar(arq: File) {
    const conteudo = await arq.text();
    await rodar(() => api("/assinaturas/importar", { corpo: { nome: arq.name.replace(/\.[^.]+$/, ""), conteudo } }), "Lista importada.");
  }
  return (
    <Cartao className="p-5 text-sm">
      <h2 className="font-semibold">Assinaturas de vírus (offline)</h2>
      <p className="mt-1 text-fraco">
        Impressões digitais de APKs maliciosos já conhecidos. A verificação compara sem internet; quando bate, o app vira ameaça confirmada.
      </p>
      {r && <p className="mt-2">
        <b>{r.baixadas.toLocaleString("pt-BR")}</b> do MalwareBazaar{r.idade_h != null ? ` (atualizado há ${r.idade_h} h)` : ""} · <b>{r.proprias.toLocaleString("pt-BR")}</b> de listas próprias
      </p>}
      <p className="mt-3 text-fraco">Chave gratuita do abuse.ch (auth.abuse.ch): baixa as novas assinaturas 1x por dia.{r?.tem_chave ? " Chave cadastrada." : ""}</p>
      <form className="mt-2 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); rodar(() => api("/config", { metodo: "PUT", corpo: { abusech_chave: chave.trim() } }), "Chave salva."); setChave(""); }}>
        <input type="password" autoComplete="off" className="w-80 max-w-full rounded-md border border-linha bg-superficie-2 px-3 py-2 font-mono text-sm"
          placeholder="Chave do abuse.ch" value={chave} onChange={(e) => setChave(e.target.value)} aria-label="Chave do abuse.ch" />
        <Botao type="submit" disabled={!chave.trim() || ocupado}>Salvar chave</Botao>
        {r?.tem_chave && <Botao disabled={ocupado} onClick={() => rodar(() => api("/assinaturas/atualizar", { corpo: {} }), "Assinaturas atualizadas.")}>Atualizar agora</Botao>}
      </form>
      <label className="mt-3 inline-block cursor-pointer text-destaque">
        Importar lista (.txt/.csv, um SHA-256 por linha)
        <input type="file" accept=".txt,.csv" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) importar(f); e.target.value = ""; }} />
      </label>
    </Cartao>
  );
}

function Confiaveis() {
  const { avisar } = useApp();
  const [apps, setApps] = useState<{ pacote: string; nome?: string | null; cert?: string | null }[] | null>(null);
  const carregar = () => api<{ apps: { pacote: string; nome?: string | null; cert?: string | null }[] }>("/confiaveis").then((r) => setApps(r.apps)).catch(() => setApps([]));
  useEffect(() => { carregar(); }, []);
  async function tirar(pacote: string) {
    try { await api(`/confiaveis/${encodeURIComponent(pacote)}`, { metodo: "DELETE" }); avisar({ tipo: "ok", texto: "Marcação removida: o app volta a ser analisado normalmente." }); carregar(); }
    catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
  }
  return (
    <Cartao className="p-5 text-sm">
      <h2 className="font-semibold">Apps marcados como falso alarme</h2>
      <p className="mt-1 text-fraco">Não aparecem mais como suspeitos enquanto a assinatura do app for a mesma. Ameaça com prova (lista pública, antivírus, código de trojan) aparece sempre.</p>
      {apps && apps.length === 0 && <p className="mt-2 text-fraco">Nenhum app marcado.</p>}
      {apps && apps.length > 0 && (
        <ul className="mt-2 divide-y divide-linha">
          {apps.map((a) => (
            <li key={a.pacote} className="flex items-center justify-between gap-3 py-2">
              <span><b>{a.nome || a.pacote}</b> <span className="font-mono text-xs text-fraco">{a.pacote}</span></span>
              <button className="text-destaque" onClick={() => tirar(a.pacote)}>Desmarcar</button>
            </li>
          ))}
        </ul>
      )}
    </Cartao>
  );
}

export default function Configuracoes() {
  const { avisar, recarregar, tema, mudarTema, escala, mudarEscala, estado, dispositivos, esperar, modelo, mudarModelo } = useApp();
  const pronto = dispositivos.find((d) => d.estado === "device");

  async function registrarCertificados() {
    try {
      const t = await esperar(await api<Tarefa<{ nome: string }[]>>(`/certificados/registrar?serial=${encodeURIComponent(pronto!.serial)}`, { corpo: {} }));
      if (t.estado !== "concluida") throw new Error(t.erro ?? "Não terminou.");
      const n = t.resultado ?? [];
      avisar({ tipo: "ok", texto: n.length ? `Certificados registrados: ${n.map((x) => x.nome).join(", ")}.` :
        "Nenhum app de banco da lista instalado pela Play Store neste celular." });
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    }
  }
  const [cfg, setCfg] = useState<Config | null>(null);
  const [chave, setChave] = useState("");

  useEffect(() => { api<Config>("/config").then(setCfg).catch(() => undefined); }, []);

  async function salvar(dados: Partial<Config>) {
    try {
      setCfg(await api<Config>("/config", { metodo: "PUT", corpo: dados }));
      await recarregar();
      avisar({ tipo: "ok", texto: "Configuração salva." });
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <Titulo sub={`CelScan ${estado?.versao ?? ""}`}>Configurações</Titulo>

      <Autodiagnostico />
      <SomAoTerminar />

      <Cartao className="p-5">
        <h2 className="font-semibold">VirusTotal</h2>
        <p className="mt-1 text-sm text-fraco">
          Com uma chave gratuita, o modo Completo consulta mais de 70 antivírus. Crie a conta em virustotal.com e copie a "API key".
          {cfg?.chave_virustotal ? ` Chave atual: ${cfg.chave_virustotal}` : " Nenhuma chave cadastrada."}
        </p>
        <form className="mt-3 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); salvar({ chave_virustotal: chave.trim() }); setChave(""); }}>
          <input type="password" autoComplete="off" className="w-96 max-w-full rounded-md border border-linha bg-superficie-2 px-3 py-2 font-mono text-sm"
            placeholder="Cole a chave aqui" value={chave} onChange={(e) => setChave(e.target.value)} aria-label="Chave do VirusTotal" />
          <Botao type="submit" variante="primario" disabled={!chave.trim()}>Salvar chave</Botao>
          {cfg?.chave_virustotal && <Botao onClick={() => salvar({ chave_virustotal: "" })}>Remover chave</Botao>}
        </form>
      </Cartao>

      <Assinaturas />

      <Cartao className="p-5">
        <h2 className="font-semibold">Proteção Pix</h2>
        <p className="mt-1 text-sm text-fraco">
          Guarda a "assinatura digital" dos apps de banco oficiais instalados pela Play Store no celular conectado.
          Depois disso, cópias falsas desses apps são apontadas em qualquer celular analisado neste computador.
        </p>
        <Botao className="mt-3" onClick={registrarCertificados} disabled={!pronto}>
          Registrar certificados dos apps de banco{pronto?.modelo ? ` (${pronto.modelo})` : ""}
        </Botao>
      </Cartao>

      <Cartao className="p-5">
        <h2 className="font-semibold">Internet</h2>
        <label className="mt-2 flex items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--destaque)]" checked={cfg?.offline ?? false}
            onChange={(e) => salvar({ offline: e.target.checked })} />
          <span>Modo offline: não baixar nada. Usa só as cópias locais da lista de ameaças (pode ficar desatualizada).</span>
        </label>
      </Cartao>

      <Cartao className="p-5">
        <h2 className="font-semibold">Modelo da interface</h2>
        <p className="mt-1 text-sm text-fraco">Muda a forma do programa inteiro: onde fica o menu, o tamanho das coisas,
          as letras e o que aparece. Combina com qualquer tema de cor abaixo.</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup" aria-label="Modelo da interface">
          {MODELOS.map((m) => (
            <button key={m.id} role="radio" aria-checked={modelo === m.id} onClick={() => mudarModelo(m.id)}
              className={`flex items-start gap-3 rounded-lg border p-3 text-left text-sm transition ${modelo === m.id ? "border-destaque bg-destaque-suave" : "border-linha hover:bg-superficie-2"}`}>
              <span className={`miniatura-modelo miniatura-${m.id}`} aria-hidden><i /><i /><i /></span>
              <span><span className={`block ${modelo === m.id ? "font-semibold" : "font-medium"}`}>{m.nome}</span>
                <span className="block text-xs text-fraco">{m.descricao}</span></span>
            </button>
          ))}
        </div>
      </Cartao>

      <Cartao className="p-5">
        <h2 className="font-semibold">Aparência</h2>
        <p className="mt-1 text-sm text-fraco">Muda na hora — passe por cada um para ver.</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label="Tema">
          {TEMAS.map((t) => (
            <button key={t.id} role="radio" aria-checked={tema === t.id} onClick={() => mudarTema(t.id)}
              className={`flex items-center gap-3 rounded-lg border p-3 text-left text-sm transition ${tema === t.id ? "border-destaque bg-destaque-suave" : "border-linha hover:bg-superficie-2"}`}>
              <span className="flex overflow-hidden rounded-md border border-linha" aria-hidden>
                {(t.id === "loja" && lerCoresLoja() ? ["#f3f2ee", lerCoresLoja()!.destaque, "#17191b"] : t.amostra).map((c) => (
                  <span key={c} className="h-6 w-4" style={{ background: c }} />
                ))}
              </span>
              <span className={tema === t.id ? "font-semibold" : ""}>{t.nome}</span>
            </button>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
          <label className="cursor-pointer rounded-md border border-linha px-3 py-2 hover:bg-superficie-2">
            Enviar logo da loja
            <input type="file" accept="image/*" className="sr-only" onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              const cores = await coresDoLogo(f).catch(() => null);
              if (!cores) { avisar({ tipo: "erro", texto: "Não achei uma cor marcante nesse logo. Tente uma imagem colorida." }); return; }
              salvarCoresLoja(cores);
              mudarTema("loja");
              aplicarTema("loja", escala);
              avisar({ tipo: "ok", texto: `Tema da loja criado com a cor ${cores.destaque}.` });
            }} />
          </label>
          <span className="text-fraco">A cor sai do próprio logo e é ajustada para ficar legível. Nada sai do computador.</span>
        </div>
        <div className="mt-4 flex items-center gap-2 text-sm" role="group" aria-label="Tamanho do texto">
          <span className="text-fraco">Tamanho do texto</span>
          {[0.9, 1, 1.15, 1.3].map((e) => (
            <button key={e} onClick={() => mudarEscala(e)} aria-pressed={escala === e}
              className={`rounded-md border px-2.5 py-1 ${escala === e ? "border-destaque bg-destaque-suave text-destaque" : "border-linha"}`}
              style={{ fontSize: `${e * 0.875}rem` }}>A</button>
          ))}
        </div>
        <label className="mt-3 flex items-center gap-2 text-sm">
          <input type="checkbox" defaultChecked={document.documentElement.dataset.compacto === "1"} onChange={(e) => {
            document.documentElement.dataset.compacto = e.target.checked ? "1" : "0";
            try { localStorage.setItem("celscan-compacto", e.target.checked ? "1" : "0"); } catch { /* sem storage */ }
          }} />
          Modo compacto (menos espaço entre os cartões; atalho Alt+M). Aperte <kbd className="font-mono">?</kbd> para ver todos os atalhos.
        </label>
      </Cartao>

      {cfg?.agente_disponivel && (
        <Cartao className="p-5">
          <h2 className="font-semibold">CelScan Agente</h2>
          <label className="mt-2 flex items-start gap-3 text-sm">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--destaque)]" checked={cfg.usar_agente}
              onChange={(e) => salvar({ usar_agente: e.target.checked })} />
            <span>Usar na varredura para mostrar o nome e o ícone de todos os apps mais rápido. Ele é instalado
              só durante a análise (sem ícone, sem internet, só leitura) e removido no fim.</span>
          </label>
        </Cartao>
      )}

      {cfg && (
        <Cartao className="p-5">
          <h2 className="font-semibold">Vigia e otimização automática</h2>
          <label className="mt-2 flex items-start gap-3 text-sm">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--destaque)]" checked={cfg.vigiar !== false}
              onChange={(e) => salvar({ vigiar: e.target.checked })} />
            <span>Vigia contínuo: enquanto o celular está conectado, avisa na hora se um app for instalado, se ligarem uma
              acessibilidade, um leitor de notificações ou um administrador, ou se abrir anúncio por cima de outro app.</span>
          </label>
          <label className="mt-2 flex items-start gap-3 text-sm">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--destaque)]" checked={!!cfg.auto_otimizar}
              onChange={(e) => salvar({ auto_otimizar: e.target.checked })} />
            <span>Quando um celular conectar ao PC, o CelScan analisa e aplica as etapas recomendadas sozinho (no máximo
              1 vez por dia por celular). O resultado e o relatório ficam na aba Otimizar e tudo desfaz no Histórico.</span>
          </label>
        </Cartao>
      )}

      <Cartao className="p-5">
        <h2 className="font-semibold">Marca da loja nos PDFs</h2>
        <p className="mt-1 text-sm text-fraco">Logo e nome no topo do laudo e do relatório de otimização; garantia no fim. O QR code de autenticidade continua em todo laudo.</p>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <label className="cursor-pointer text-destaque underline">{cfg?.tem_logo ? "Trocar o logo" : "Enviar logo (PNG/JPG)"}
            <input type="file" accept="image/png,image/jpeg" className="hidden" onChange={async (e) => {
              const f = e.target.files?.[0]; e.target.value = "";
              if (!f) return;
              const dados = await new Promise<string>((ok) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.readAsDataURL(f); });
              try { await api("/loja/logo", { corpo: { imagem: dados } }); avisar({ tipo: "ok", texto: "Logo salvo." }); setCfg(await api<Config>("/config")); }
              catch (x) { avisar({ tipo: "erro", texto: (x as Error).message }); }
            }} />
          </label>
          {cfg?.tem_logo && <button className="text-fraco underline" onClick={async () => { await api("/loja/logo", { metodo: "DELETE" }); setCfg(await api<Config>("/config")); }}>Tirar o logo</button>}
        </div>
        <form className="mt-3 space-y-2" onSubmit={(e) => {
          e.preventDefault();
          const f = e.currentTarget.elements;
          salvar({ nome_loja: (f.namedItem("nome_loja") as HTMLInputElement).value.trim(), garantia: (f.namedItem("garantia") as HTMLTextAreaElement).value.trim() });
        }}>
          <input name="nome_loja" maxLength={60} defaultValue={cfg?.nome_loja ?? ""} key={`n${cfg?.nome_loja ?? ""}`} placeholder="Nome da loja" aria-label="Nome da loja"
            className="w-full rounded-md border border-linha bg-superficie-2 px-3 py-2 text-sm" />
          <textarea name="garantia" maxLength={600} rows={2} defaultValue={cfg?.garantia ?? ""} key={`g${cfg?.garantia ?? ""}`} aria-label="Termo de garantia"
            placeholder="Ex.: 30 dias de garantia na limpeza e otimização. Não cobre apps instalados depois do atendimento."
            className="w-full rounded-md border border-linha bg-superficie-2 px-3 py-2 text-sm" />
          <Botao type="submit">Salvar nome e garantia</Botao>
        </form>
      </Cartao>

      <Cartao className="p-5">
        <h2 className="font-semibold">Contato da loja no laudo</h2>
        <p className="mt-1 text-sm text-fraco">Sai no rodapé de cada página do laudo em PDF (ex.: nome, WhatsApp e endereço).</p>
        <form className="mt-3 flex flex-wrap gap-2" onSubmit={(e) => {
          e.preventDefault();
          const campo = (e.currentTarget.elements.namedItem("contato") as HTMLInputElement);
          salvar({ contato_loja: campo.value.trim() });
        }}>
          <input name="contato" maxLength={90} defaultValue={cfg?.contato_loja ?? ""} key={cfg?.contato_loja ?? ""}
            placeholder="Cell Center · (11) 99999-0000 · Rua X, 100" aria-label="Contato da loja"
            className="min-w-[260px] flex-1 rounded-md border border-linha bg-superficie-2 px-3 py-2 text-sm" />
          <Botao type="submit">Salvar</Botao>
        </form>
      </Cartao>

      <Cartao className="p-5">
        <h2 className="font-semibold">Revisão gratuita</h2>
        <p className="mt-1 text-sm text-fraco">Ao entregar uma ordem de serviço, o painel da loja lembra de chamar o cliente para uma revisão
          depois deste prazo. Use 0 para não lembrar.</p>
        <label className="mt-3 flex items-center gap-2 text-sm">Lembrar depois de
          <select className="rounded-md border border-linha bg-superficie px-2 py-1" value={cfg?.dias_retorno ?? 30}
            onChange={(e) => salvar({ dias_retorno: Number(e.target.value) })} aria-label="Dias até a revisão">
            {[0, 15, 30, 60, 90, 180].map((d) => <option key={d} value={d}>{d === 0 ? "nunca" : `${d} dias`}</option>)}
          </select>
        </label>
      </Cartao>

      <Cartao className="p-5">
        <h2 className="font-semibold">Atualizações</h2>
        <p className="mt-1 text-sm text-fraco">O CelScan avisa quando sai versão nova e confere o arquivo (SHA-256) antes de instalar.</p>
        <div className="mt-3 flex gap-2" role="radiogroup" aria-label="Canal de atualização">
          {[["estavel", "Só versões estáveis"], ["beta", "Receber betas (novidades antes)"]].map(([k, nome]) => (
            <button key={k} role="radio" aria-checked={(cfg?.canal_atualizacao ?? "beta") === k} onClick={() => salvar({ canal_atualizacao: k })}
              className={`rounded-full border px-3 py-1 text-sm ${(cfg?.canal_atualizacao ?? "beta") === k ? "border-destaque bg-destaque-suave text-destaque" : "border-linha hover:bg-superficie-2"}`}>{nome}</button>
          ))}
        </div>
              <label className="mt-3 flex items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--destaque)]" checked={!!cfg?.atualizar_sozinho}
            onChange={(e) => salvar({ atualizar_sozinho: e.target.checked })} />
          <span>Atualizar sozinho: ao abrir o CelScan, baixa e instala a versão nova (confere o SHA-256) — nunca no meio
            de uma verificação, backup ou remoção.</span>
        </label>
      </Cartao>

      <Confiaveis />

      <Cartao className="p-5 text-sm">
        <h2 className="font-semibold">Dados</h2>
        <p className="mt-1 text-fraco">Histórico, quarentena, laudos e registros ficam só neste computador:</p>
        <p className="mt-1 break-all font-mono">{cfg?.pasta_dados}</p>
      </Cartao>
    </div>
  );
}
