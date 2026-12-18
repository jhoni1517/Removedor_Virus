import { useEffect, useState } from "react";
import { api, type Dispositivo, type Tarefa } from "../api";
import { useApp } from "../estado";
import { useUltimaTarefa } from "./Andamento";

/* Tela inicial (4.0): um celular desenhado, um botão e o resultado em português simples.
   Tudo o que é detalhe técnico fica em "Ferramentas avançadas". */

interface Etapa { id: string; titulo: string; detalhe: string; marcada: boolean }
interface Problema { id: string; titulo: string }
interface Analise { etapas: Etapa[]; problemas?: Problema[]; reiniciar?: boolean }
interface Diferenca { antes: number; depois: number; pontos: number; ganho_pct: number | null }
interface Aplicacao {
  etapas: { id: string; ok: boolean; detalhe?: string }[];
  antes_depois?: { total: Diferenca | null };
  depois?: { problemas: Problema[] };
  titulos?: Record<string, string>;
}
interface Causa { id: string; titulo: string; explicacao: string; fazer: string }
interface Gravacao { causas: Causa[]; arquivo: string; segundos: number }
interface Guia { itens: { id: string; titulo: string; ok: boolean | null; como: string }[]; pronto: boolean }
interface Ficha { nome?: string; modelo?: string; bateria_c?: number | null; bateria_saude?: number | string | null; ram_gb?: number | null; ram_livre_gb?: number | null }

type Nivel = "normal" | "lite" | "ultra";
const NIVEIS: [Nivel, string, string][] = [
  ["normal", "Rápido", "Tira o que roda escondido e prepara câmera e vídeo. Nenhum app some."],
  ["lite", "Lite", "Também some com apps de fábrica que quase ninguém usa, sem animações e desfoque, tela em Full HD."],
  ["ultra", "Ultra", "O máximo: tela em HD, sai o app Google e o Google Fotos, e apps que você não abriu em 3 dias só rodam abertos."],
];

const APPS: [string, string][] = [
  ["com.netflix.mediaclient", "Netflix"],
  ["com.crunchyroll.crunchyroid", "Crunchyroll"], ["com.google.android.youtube", "YouTube"],
];

function nomeDe(d: Dispositivo, f: Ficha | null): string {
  return f?.nome || (d.fabricante ? `${d.fabricante} ${d.modelo ?? ""}`.trim() : d.serial);
}

function Leituras({ f }: { f: Ficha | null }) {
  const temp = f?.bateria_c;
  const livre = f?.ram_livre_gb, total = f?.ram_gb, saude = f?.bateria_saude;
  const itens: [string, string, string][] = [
    ["Temperatura", temp != null ? `${Math.round(temp)}°C` : "…", temp == null ? "" : temp >= 42 ? "quente" : temp >= 38 ? "morno" : "normal"],
    ["Memória livre", livre != null ? `${livre.toFixed(1)} GB` : "…", total ? `de ${Math.round(total)} GB` : ""],
    ["Bateria", saude == null ? "…" : typeof saude === "number" ? `${saude}%` : saude.charAt(0).toUpperCase() + saude.slice(1), saude != null ? "saúde" : ""],
  ];
  return (
    <dl className="leituras">
      {itens.map(([r, v, s]) => (
        <div key={r}><dt>{r}</dt><dd className="numeros">{v}</dd>{s && <dd className="leitura-sub">{s}</dd>}</div>
      ))}
    </dl>
  );
}

/** O celular desenhado: a tela mostra o que está acontecendo agora. */
function Telefone({ estado, children }: { estado: "vazio" | "parado" | "trabalhando" | "pronto"; children: React.ReactNode }) {
  return (
    <div className={`telefone telefone-${estado}`} aria-live="polite">
      <div className="telefone-tela">
        <span className="telefone-camera" aria-hidden />
        {children}
      </div>
    </div>
  );
}

export default function Inicio({ irPara }: { irPara: (secao: "varredura" | "otimizar") => void }) {
  const { dispositivos, esperar, avisar } = useApp();
  const prontos = dispositivos.filter((d) => d.estado === "device");
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const d = prontos.find((x) => x.serial === escolhido) ?? prontos[0] ?? null;
  const travados = dispositivos.filter((x) => x.estado === "unauthorized");
  const [ficha, setFicha] = useState<Ficha | null>(null);
  const [destravando, setDestravando] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [guia, setGuia] = useState<Guia | null>(null);
  const [nivel, setNivel] = useState<Nivel>("normal");
  const [zerarCamera, setZerarCamera] = useState(false);
  const [camera, setCamera] = useState<{ apps: unknown[]; reativados: string[]; avisos: string[] } | null>(null);
  const [cameraRodando, setCameraRodando] = useState(false);
  const [gravando, setGravando] = useState(false);
  const [lendo, setLendo] = useState(false);
  const [gravacao, setGravacao] = useState<Gravacao | null>(null);
  const conferirGuia = (serial: string) => api<Guia>(`/guia?serial=${encodeURIComponent(serial)}`).then(setGuia).catch(() => undefined);

  const analise = useUltimaTarefa<Analise>(d?.serial ?? "", "turbo_analise");
  const aplicacao = useUltimaTarefa<Aplicacao>(d?.serial ?? "", "turbo_receita");
  const medindo = analise?.estado === "executando";
  const otimizando = aplicacao?.estado === "executando";
  const feito = aplicacao?.estado === "concluida" && (aplicacao.criada ?? 0) > (analise?.criada ?? 0) ? aplicacao.resultado : null;
  const precisaReiniciar = !!(feito && analise?.resultado?.reiniciar);

  useEffect(() => {
    setFicha(null); setGuia(null);
    if (!d) return;
    let vivo = true;
    conferirGuia(d.serial);
    api<Ficha>(`/turbo/ficha?serial=${encodeURIComponent(d.serial)}`).then((f) => { if (vivo) setFicha(f); }).catch(() => undefined);
    return () => { vivo = false; };
  }, [d?.serial]); // eslint-disable-line react-hooks/exhaustive-deps

  async function cameraNova() {
    if (!d) return;
    if (zerarCamera && !window.confirm("Zerar as configurações da câmera? Ela volta como veio de fábrica (modo, marca d'água, grade, etc.). As fotos e vídeos não são apagados.")) return;
    setCameraRodando(true); setCamera(null);
    try {
      const t = await esperar(await api<Tarefa<{ apps: unknown[]; reativados: string[]; avisos: string[] }>>("/turbo/camera-nova", { corpo: { serial: d.serial, zerar: zerarCamera } }));
      if (t.estado === "concluida" && t.resultado) setCamera(t.resultado);
      else avisar({ tipo: "erro", texto: t.erro ?? "Não consegui mexer na câmera." });
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    } finally { setCameraRodando(false); }
  }

  async function deixarRapido(nivel: Nivel = "normal") {
    if (!d) return;
    const lite = nivel === "lite", ultra = nivel === "ultra";
    if (ultra && !window.confirm("Modo Ultra: tudo do Modo Lite e mais: tela em HD (um pouco menos nítida), some o app Google (Discover, Ok Google) e o Google Fotos, e os apps que você não abriu nos últimos 3 dias só funcionam abertos (mensagens, bancos e despertador ficam livres). Tudo volta em Ferramentas avançadas › Pontos de restauração. Continuar?")) return;
    if (lite && !window.confirm("Modo Lite: some o Clima, Drive, Bem-estar digital, tradução e IA da Xiaomi, as animações e o desfoque, e a tela passa para Full HD. Tudo volta em Ferramentas avançadas › Pontos de restauração. Continuar?")) return;
    setOcupado(true);
    try {
      const a = await esperar(await api<Tarefa<Analise>>("/turbo/receita/analisar", { corpo: { serial: d.serial, maximo: true, lite, ultra } }));
      if (a.estado !== "concluida" || !a.resultado) { avisar({ tipo: "erro", texto: a.erro ?? "Não consegui medir o celular." }); return; }
      const etapas = a.resultado.etapas.filter((e) => e.marcada && e.id !== "aviso_calor").map((e) => e.id);
      if (!etapas.length) { avisar({ tipo: "ok", texto: "Nada para mudar: este celular já está no máximo." }); return; }
      const t = await esperar(await api<Tarefa<Aplicacao>>("/turbo/receita", { corpo: { serial: d.serial, etapas } }));
      if (t.estado === "erro") avisar({ tipo: "erro", texto: t.erro ?? "A otimização parou no meio." });
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    } finally { setOcupado(false); }
  }

  async function destravar(pacote: string, nome: string) {
    if (!d) return;
    setDestravando(pacote);
    try {
      const t = await esperar(await api<Tarefa<{ feitos: string[] }>>("/turbo/destravar-app", { corpo: { serial: d.serial, pacote } }));
      if (t.estado === "concluida") avisar({ tipo: "ok", texto: `${nome} destravado. Abra o app para conferir.` });
      else avisar({ tipo: "erro", texto: (t.erro ?? "").includes("não está instalado") ? `${nome} não está instalado neste celular.` : t.erro ?? `Não consegui destravar ${nome}.` });
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    } finally { setDestravando(null); }
  }

  async function caixaPreta() {
    if (!d) return;
    try {
      if (!gravando) {
        await api("/caixa-preta/comecar", { corpo: { serial: d.serial } });
        setGravacao(null); setGravando(true);
      } else {
        setLendo(true);
        setGravacao(await api<Gravacao>("/caixa-preta/terminar", { corpo: { serial: d.serial } }));
        setGravando(false);
      }
    } catch (e) {
      avisar({ tipo: "erro", texto: (e as Error).message });
    } finally { setLendo(false); }
  }

  async function reiniciar() {
    if (!d || !window.confirm("Reiniciar o celular agora? Leva cerca de 1 minuto.")) return;
    try {
      await api("/turbo/reiniciar", { corpo: { serial: d.serial } });
      avisar({ tipo: "ok", texto: "Reiniciando. Ele volta sozinho para cá em cerca de 1 minuto." });
    } catch (e) { avisar({ tipo: "erro", texto: (e as Error).message }); }
  }

  // ---------------------------------------------------------------- sem celular
  if (!d) {
    return (
      <section className="inicio">
        <Telefone estado="vazio">
          <p className="tela-grande">Sem celular</p>
          <p className="tela-pequena">Esperando o cabo…</p>
        </Telefone>
        <div className="inicio-texto">
          <h1>Ligue o celular no cabo USB</h1>
          {travados.length > 0
            ? <p className="inicio-lead">Apareceu um aviso no celular. Toque em <b>Permitir</b> e marque “Sempre permitir deste computador”.</p>
            : <p className="inicio-lead">No celular, a <b>Depuração USB</b> precisa estar ligada. Se nunca fez isso, o passo a passo mostra onde fica.</p>}
          <div className="inicio-acoes">
            <button className="botao-grande" onClick={() => irPara("varredura")}>Ver o passo a passo</button>
          </div>
        </div>
      </section>
    );
  }

  // ---------------------------------------------------------------- com celular
  const trabalhando = medindo || otimizando || ocupado;
  const prog = (otimizando ? aplicacao : medindo ? analise : null)?.progresso ?? {};
  const pct = prog.total ? Math.round(((prog.atual ?? 0) / prog.total) * 100) : null;
  const ad = feito?.antes_depois?.total ?? null;
  const certos = feito?.etapas.filter((e) => e.ok).length ?? 0;
  const titulos = { ...(feito?.titulos ?? {}), ...Object.fromEntries((analise?.resultado?.etapas ?? []).map((e) => [e.id, e.titulo])) };

  return (
    <section className="inicio">
      <Telefone estado={trabalhando ? "trabalhando" : feito ? "pronto" : "parado"}>
        {trabalhando ? (
          <>
            <p className="tela-pequena">{otimizando ? "Otimizando" : "Medindo o celular"}</p>
            <p className="tela-grande numeros">{pct != null ? `${pct}%` : "…"}</p>
            <p className="tela-passo">{prog.descricao ?? "Começando"}</p>
            <span className="tela-barra"><i style={{ width: `${pct ?? 8}%` }} /></span>
          </>
        ) : feito ? (
          <>
            <p className="tela-pequena">Pronto</p>
            {ad ? <p className="tela-grande numeros">{ad.antes}<small>→</small>{ad.depois}</p> : <p className="tela-grande">Feito</p>}
            <p className="tela-passo">{ad ? "nota de velocidade, antes e depois" : `${certos} de ${feito.etapas.length} melhorias aplicadas`}</p>
          </>
        ) : (
          <>
            <p className="tela-pequena">Conectado</p>
            <p className="tela-modelo">{nomeDe(d, ficha)}</p>
            <p className="tela-passo">{d.wifi ? "pelo Wi-Fi" : "pelo cabo USB"}</p>
          </>
        )}
      </Telefone>

      <div className="inicio-texto">
        {prontos.length > 1 && (
          <label className="inicio-escolher">Celular:{" "}
            <select value={d.serial} onChange={(e) => setEscolhido(e.target.value)}>
              {prontos.map((x) => <option key={x.serial} value={x.serial}>{x.fabricante ? `${x.fabricante} ${x.modelo}` : x.serial}</option>)}
            </select>
          </label>
        )}

        {feito ? (
          <>
            <h1>{certos === feito.etapas.length ? "Pronto, ficou mais leve" : `Feito: ${certos} de ${feito.etapas.length} melhorias`}</h1>
            <ul className="feitos">
              {[...feito.etapas].sort((a, b) => Number(b.ok) - Number(a.ok)).map((e) => (
                <li key={e.id} className={e.ok ? "" : "falhou"}>
                  <span aria-label={e.ok ? "funcionou" : "não funcionou"}>{e.ok ? "✓" : "–"}</span>
                  <span>{titulos[e.id] ?? e.id}{!e.ok && e.detalhe ? <small>{e.detalhe}</small> : null}</span>
                </li>
              ))}
            </ul>
            <div className="inicio-acoes">
              {precisaReiniciar && <button className="botao-grande" onClick={reiniciar}>Reiniciar o celular</button>}
              <button className="botao-texto" onClick={() => deixarRapido()} disabled={trabalhando}>Fazer de novo</button>
            </div>
            {precisaReiniciar && <p className="inicio-nota">Reinicie para valer tudo. Dá para desfazer qualquer mudança em Ferramentas avançadas › Pontos de restauração.</p>}
          </>
        ) : (
          <>
            <h1>{trabalhando ? "Pode deixar no cabo" : "Seu celular está travando?"}</h1>
            <p className="inicio-lead">
              {trabalhando
                ? "Leva de 3 a 10 minutos. Não precisa mexer no celular. Pode usar outras telas do programa enquanto isso."
                : "Um toque mede o que pesa, tira o que roda escondido, prepara câmera e apps de vídeo e deixa a tela sempre fluida. Tudo pode ser desfeito depois."}
            </p>
            {!trabalhando && guia && !guia.pronto && (
              <div className="falta" role="status">
                <p><b>{guia.itens.filter((i) => i.ok === false).length > 1 ? "Faltam algumas coisas" : "Falta 1 coisa"} no celular</b> para tudo funcionar:</p>
                {guia.itens.filter((i) => i.ok === false).map((i) => <p key={i.id}>{i.titulo}. <span>{i.como}</span></p>)}
                <button className="botao-texto" onClick={() => conferirGuia(d.serial)}>Já fiz, conferir</button>
              </div>
            )}
            {!trabalhando && (
              <fieldset className="niveis">
                <legend>Quanto deixar leve?</legend>
                {NIVEIS.map(([id, nome, desc]) => (
                  <label key={id} className={nivel === id ? "nivel nivel-ativo" : "nivel"}>
                    <input type="radio" name="nivel" value={id} checked={nivel === id} onChange={() => setNivel(id)} />
                    <span className="nivel-nome">{nome}</span>
                    <span className="nivel-desc">{desc}</span>
                  </label>
                ))}
              </fieldset>
            )}
            <div className="inicio-acoes">
              <button className="botao-grande" onClick={() => deixarRapido(nivel)} disabled={trabalhando}>
                {trabalhando ? "Trabalhando…" : nivel === "normal" ? "Deixar rápido" : `Deixar no modo ${nivel === "lite" ? "Lite" : "Ultra"}`}
              </button>
            </div>
          </>
        )}

        <Leituras f={ficha} />

        <div className="inicio-apps">
          <h2>A câmera trava?</h2>
          <p className="inicio-nota">Devolve tudo o que a câmera usa por trás, compila câmera e galeria por completo e tira qualquer limite de bateria delas.</p>
          <label className="marcar"><input type="checkbox" checked={zerarCamera} onChange={(e) => setZerarCamera(e.target.checked)} /> Também zerar as configurações da câmera, como veio de fábrica (as fotos ficam)</label>
          <div className="inicio-acoes" style={{ marginTop: 12 }}>
            <button className="botao-contorno" onClick={cameraNova} disabled={cameraRodando || trabalhando}>{cameraRodando ? "Mexendo na câmera…" : "Deixar a câmera como nova"}</button>
          </div>
          {camera && (
            <div className="causas">
              {camera.apps.length === 0 ? <div><h3>Não achei o app de câmera</h3><p>Este modelo usa uma câmera que o CelScan ainda não conhece.</p></div> : <div><h3>Câmera pronta</h3><p>{camera.apps.length} app(s) de câmera e galeria preparados{camera.reativados.length ? `; ${camera.reativados.length} peça(s) que estavam desligadas foram religadas` : ""}. Abra a câmera para conferir.</p></div>}
              {camera.avisos.map((a) => <div key={a}><p>{a}</p></div>)}
            </div>
          )}
        </div>

        <div className="inicio-apps">
          <h2>Só um app está travando?</h2>
          <div className="chips">
            {APPS.map(([p, n]) => (
              <button key={p} onClick={() => destravar(p, n)} disabled={!!destravando || trabalhando} aria-busy={destravando === p}>
                {destravando === p ? `Destravando ${n}…` : n}
              </button>
            ))}
          </div>
        </div>

        <div className="inicio-apps">
          <h2>Trava sempre na mesma hora?</h2>
          {gravando ? (
            <p className="inicio-nota">Gravando. Faça o celular travar agora (por exemplo: anime em tela cheia e mexa no volume). Se ele reiniciar, espere voltar e então toque em <b>Parar e ver o que foi</b>.</p>
          ) : !gravacao && (
            <p className="inicio-nota">A caixa-preta grava o que o Android registra enquanto trava e diz em português o que derrubou o celular.</p>
          )}
          <div className="inicio-acoes" style={{ marginTop: 12 }}>
            <button className={gravando ? "botao-grande" : "botao-contorno"} onClick={caixaPreta} disabled={lendo || trabalhando}>
              {lendo ? "Lendo os registros…" : gravando ? "Parar e ver o que foi" : "Gravar o travamento"}
            </button>
          </div>
          {gravacao && (
            <div className="causas">
              {gravacao.causas.map((c) => (
                <div key={c.id}><h3>{c.titulo}</h3><p>{c.explicacao}</p><p><b>O que fazer:</b> {c.fazer}</p></div>
              ))}
              <p className="inicio-nota">Relatório completo salvo em {gravacao.arquivo}</p>
            </div>
          )}
        </div>

        <p className="inicio-rodape">
          <button className="botao-texto" onClick={() => irPara("varredura")}>Procurar vírus</button>
          <button className="botao-texto" onClick={() => irPara("otimizar")}>Ferramentas avançadas</button>
        </p>
      </div>
    </section>
  );
}
