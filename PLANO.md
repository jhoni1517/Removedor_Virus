# CelScan Studio (v4) — Plano de transformação

> **Status: aguardando sua aprovação.** Este plano (seção "CelScan Studio (v4)") ainda **não**
> começou a ser implementado. Leia com o `AUDITORIA.md` e o `COMPARATIVO.md`. Abaixo dele fica o
> plano da v3 (já executado), preservado como histórico.

Base: a v3 está sólida e testada (ver `AUDITORIA.md`). O salto para o Studio é de **arquitetura**
(motor com plugins + adbutils/asyncio, front Tauri, Agente Android, Nuvem) e de **cobertura**
(funções ❌ da auditoria). **Nada do que existe será jogado fora**: `core/analise/acoes` viram os
plugins do motor; as telas React migram de pywebview para Tauri.

## Beta 4.0.0b5 (18/12/2026) — pular de verdade, níveis visíveis, câmera como nova

- "Pular esta etapa"/"Parar" agora interrompem comandos longos (bg-dexopt-job, idle-maint): rodam numa thread e o
  celular recebe cancel-bg-dexopt-job / sm idle-maint abort. A barra mostra "Pulando…".
- Tela inicial: escolha de nível (Rápido / Lite / Ultra) com a consequência de cada um; tela avançada ganhou
  "Nível Lite" e "Nível Ultra".
- "Deixar a câmera como nova" (faxina.camera_nova): religa peças da câmera desativadas (extraphoto, cameratools,
  mediaeditor, media provider, extensões), compila câmera + apoio em speed, tira limites de bateria/segundo plano
  (appops allow, balde active, whitelist do doze), limpa cache e, se marcado, zera as configurações da câmera (pm
  clear; fotos ficam). Avisa armazenamento cheio e resolução alterada. A etapa "camera" da receita usa isso; as
  peças da câmera nunca saem no Lite/Ultra.
- Diagnóstico "Apps rodando sem compilar": 'verify' só conta em app usado nos últimos 14 dias (antes acusava 100%
  porque app nunca aberto fica em verify por natureza).

## Beta 4.0.0b4 (17/12/2026) — Caixa-preta

- "Gravar o travamento" na tela inicial: limpa os logs, a pessoa reproduz o travamento, e o CelScan lê o dropbox do
  Android (crash, ANR, watchdog, tombstone, restart), logcat filtrado (memória/lmkd, MediaCodec, GPU kgsl/mali,
  SurfaceFlinger, calor, troca de Hz) e uptime (reinício inteiro). Veredito em português + relatório .txt em
  ~/.celscan/caixa_preta. Nada é alterado no celular.

## Beta 4.0.0b3 (17/12/2026) — Modo Ultra

- Link "Ainda travando? Modo Ultra" (receita `ultra=True`): tudo do Lite + `resolucao_hd` (720p no lugar do Full HD),
  `faxina_ultra` (grupo "ultra": app Google/Discover, Google Fotos, push da Xiaomi), `so_usados` (apps não abertos
  em 3 dias: RUN_ANY_IN_BACKGROUND ignore + balde restricted; mensagens, bancos, despertador, transporte e música
  ficam livres), `processos_minimo` (max_cached_processes 16) e `sem_aod`.

## Beta 4.0.0b2 (17/12/2026) — Modo Lite

- Botão **Modo Lite** na tela inicial (receita `lite=True`): tudo do "Deixar rápido" + `faxina_lite` (todos os apps
  seguros da lista, inclusive grupo novo "lite": tradução/IA/legendas/monitor de áudio da Xiaomi, Clima, Mi
  Connect, backup na nuvem Xiaomi, Bem-estar digital, Saúde do dispositivo, Android Auto, Assistente, Drive;
  ficam Notas, Backup local, Arquivos, Gravador, Temas, Facebook) + `animacoes_zero` + `sem_desfoque`
  (disable_window_blurs) + `resolucao_fhd` (1.5K → 1080p com densidade proporcional, desfaz pelo ponto de
  restauração) + `sem_busca_wifi` + `sem_atualizacao_auto`.
- Lista do resultado mostra tudo, com o que falhou no fim.

## Beta 4.0.0b1 (17/12/2026) — aparência nova do zero + "Deixar rápido"

- **Aparência nova**: barra no topo (Celular, Vírus, Arquivos, Loja, Ajustes), fonte Bricolage Grotesque, papel
  azulado, tinta marinho e um azul-cobalto só no botão principal. O tema escuro segue a mesma paleta.
- **Tela inicial = o celular**: um celular desenhado mostra o estado (conectado, % do trabalho, nota antes → depois),
  um botão "Deixar rápido" faz tudo (mede no nível máximo e aplica todas as etapas), lista simples do que foi feito,
  "Reiniciar o celular", e 3 leituras (temperatura, memória livre, bateria).
- **Só um app travando?** Câmera, Netflix, Crunchyroll e YouTube em um toque (destravar_app).
- Aviso de pré-requisito (Xiaomi: "Depuração USB (Configurações de segurança)") direto na tela inicial.
- Ferramentas técnicas antigas ficam em "Ferramentas avançadas" (link na tela inicial).
- **Otimização nível máximo**: receita com `maximo=True` marca todas as etapas; etapas novas `domar_pesados`
  (Facebook, Instagram, TikTok, Kwai, Shopee, Temu, Shein… sem rodar escondidos: RUN_ANY_IN_BACKGROUND ignore +
  balde rare, reversível, WhatsApp fora) e `hz_maximo` na receita (tela fixa na taxa máxima, sem tranco 60/120 Hz).

## Beta 3.9.0b1 (29/11/2026) — "quero tudo": as 12 recomendações + modo desenvolvedor direto

- **Modo desenvolvedor direto** (pedido do Jhoni): faixa no topo do Otimizar e aba Técnico abre no celular as
  Opções do desenvolvedor (ou "Sobre o telefone", ou Depuração sem fio), liga as Opções do desenvolvedor e a tela
  acesa no carregador. Alt+D abre no primeiro celular conectado. A PRIMEIRA vez (sem depuração USB) o PC não
  alcança o celular: os 7 toques continuam manuais, com o caminho por marca na tela de conexão.
1. Tutorial em vídeo: substituído pelos atalhos que abrem a tela certa no próprio celular (gravar o HyperOS de cada
   versão envelheceria rápido; abrir direto resolve o "onde fica isso").
2. **Sem fio estável**: "Deixar sem fio" (adb tcpip 5555 + conecta pelo IP, guarda o endereço) e vigia que
   reconecta sozinho a cada 20 s (endereços guardados + celulares pareados anunciando _adb-tls-connect).
3. **Barra de andamento**: tempo na etapa atual, "Pular esta etapa" (otimização) e "Parar".
4. **Vigia contínuo**: app novo (de fora da loja = ALTO), acessibilidade/leitor de notificações/admin ligados e
   anúncio por cima de outro app, com aviso na hora em qualquer tela. Configurações: liga/desliga.
5. **WhatsApp**: quanto ocupa cada tipo (fotos, vídeos, áudios, voz, documentos, figurinhas, GIFs, status) e
   quanto tem mais de 3 meses / 1 ano; apaga por tipo + idade com cópia no PC.
6. **Formatar sem perder nada** (Recuperar arquivos): guarda arquivos + APKs dos apps (com splits) + contatos
   (.vcf) e devolve cada arquivo na mesma pasta (mapa_celular.json), reinstala os apps e abre a importação dos
   contatos.
7. **Teste de bateria real**: N minutos de uso sem carregar (pelo Wi-Fi): mA médio, % por hora, autonomia e
   capacidade real estimada.
8. **Atualização automática de verdade**: o CI agora publica Release a cada envio para main/melhorias-v3.3 (antes
   só com tag — o programa instalado nunca via as versões novas) + opção "Atualizar sozinho".
9. **Marca da loja nos PDFs**: logo, nome e termo de garantia no laudo e no relatório de otimização (QR de
   autenticidade continua).
10. **Painel do dia**: além de atendimentos/faturamento/tempo médio, "Hoje nos celulares" (celulares, verificações,
    com ameaça, otimizações, ações).
11. **Atalhos e modo compacto**: Alt+D, Alt+M (compacto), Alt+V (vários celulares); opção em Configurações.
12. **Textos**: termos técnicos trocados por português simples (balde, ART, TRIM, ADB no editor).

## Beta 3.8.0b1 (29/11/2026) — itens 3 a 9 das recomendações (1 e 2 descartados pelo Jhoni; 10 = Shizuku, fase própria)

3. **Ponto de restauração**: foto do que o CelScan mexe (configurações dos ajustes, DNS, Play Protect, animações,
   estado ativo/desativado/removido de cada app, appops, baldes, internet em segundo plano, device_config de
   memória). Salva sozinho antes de toda otimização e antes do primeiro perfil; "Voltar a este ponto" desfaz só o
   que mudou e confere. Nunca restaura Wi-Fi/dados/acessibilidade (voltaria até a acessibilidade de um vírus).
4. **Primeiro uso guiado**: no topo do Otimizar, confere AO VIVO gravação de configurações (Xiaomi: Depuração USB
   (Configurações de segurança)), controle de segundo plano, bateria ≥ 20% e 2 GB livres, com o caminho exato.
5. **Análise mais rápida**: ficha, compilação/estado, apps de fábrica e ajustes rodam em paralelo (conexões adb
   separadas); permissões do ponto de restauração lidas num dumpsys só.
6. **Privacidade**: quem usou câmera, microfone e localização nos últimos 7 dias (dumpsys appops), "USANDO
   AGORA" e botão "tirar" (revoga a permissão + appops, desfaz no Histórico). Nova aba "Privacidade".
7. **Vários celulares** (Atendimentos): verifica vírus e otimiza vários aparelhos ao mesmo tempo, com laudo e
   relatório PDF de cada um.
8. **Perfis de um toque**: Assistir, Jogar, Bateria e Normal (volta ao ponto "antes dos perfis").
9. **Alerta de golpe**: notificações (dumpsys notification --noredact) e SMS quando o Android deixa; aponta
   link encurtado, site gratuito, IP, domínio que imita banco/loja, terminação de golpe, domínio da lista de
   ameaças e isca ("conta bloqueada", "Pix devolvido"...).

## Beta 3.7.0b6 (28/11/2026) — tirar QUALQUER app do sistema e neutralizar o que a marca protege

- **Todos os apps do sistema (modo especialista)**, na aba Apps do sistema: lista completa dos apps de fábrica com
  busca, estado (ativo/desativado/removido/neutralizado) e risco pela lista UAD (seguro, avançado, especialista,
  perigoso, sem informação). Essenciais (tela inicial, telefone, configurações...) ficam protegidos; perigosos e
  sem informação pedem confirmação. Devolver em cada app.
- **Neutralizar** — o que antes "não dava": quando o HyperOS/One UI recusa desativar e remover, o app fica instalado
  mas perde os poderes, cada um conferido no celular e com desfazer: para agora, não roda em segundo plano
  (RUN_ANY_IN_BACKGROUND + balde restrito), sem notificação/propaganda (POST_NOTIFICATION), sem segurar o celular
  acordado (WAKE_LOCK), sem desenhar por cima (SYSTEM_ALERT_WINDOW), sem internet em segundo plano (netpolicy
  restrict-background-blacklist) e, opcional, pausado (pm suspend: ícone cinza).
- A mesma escada vale para a lista curada (aba Apps do sistema), o debloat UAD e a otimização completa: o app que
  não sai vira "neutralizado" em vez de "falhou", e o diagnóstico não o acusa mais como ativo.
- "Devolver" desfaz tudo: reativa/reinstala, despausa, poderes de volta ao padrão e internet liberada.

## Beta 3.7.0b5 (20/11/2026) — recomendados e opcionais da 3.7.0b4

RECOMENDADO
- [feito] **Memória por modelo** (compatibilidade.json): cada otimização grava, por fabricante + modelo + Android, o
  que funcionou e o que foi recusado (com o motivo). No próximo celular igual, a etapa que o modelo sempre recusa
  vem desmarcada com o aviso. Tabela "O que cada modelo aceita" na aba Técnico — a tabela por marca agora é
  montada com aparelhos reais.
- [feito] **Reanalisa sozinho depois do reinício** (o botão Reiniciar marca; quando o celular volta, a análise roda).
- [feito] **Outros apps de fábrica** na aba Apps do sistema: apps pré-instalados fora da lista curada, pela lista
  pública UAD (seguros / + avançados), com remoção conferida e motivo de cada falha.

OPCIONAL
- [feito] **Relatório da otimização em PDF**: o que estava errado (medido antes), o que foi feito etapa por etapa e
  o que foi medido depois, com a nota. Botão "Baixar relatório (PDF)" no resultado.
- [feito] **Otimizar sozinho ao conectar** (Configurações, desligado por padrão): ao conectar, analisa e aplica as
  etapas recomendadas, no máximo 1x a cada 20 h por celular. É a versão "agendada" possível pelo PC.
- [pendente] App companheiro via Shizuku (perfis por horário rodando no próprio celular): exige um app Android
  separado; fica para uma fase própria.

CRÍTICO/ALTO aplicados de novo
- "Destravar app" confere no Android se a compilação ficou mesmo completa (antes confiava no "Success").
- Aba Técnico (debloat UAD) também mostra o motivo real de cada app que não saiu.

## Beta 3.7.0b4 (20/11/2026) — o que o CelScan diz que fez, ele fez (e prova)

Relato do Jhoni (Redmi Note 14 Pro 5G): "mandei remover, disse que fez, o Google TV continua lá"; "otimizei e a
análise acusa os mesmos problemas". Causas achadas no código e corrigidas:

CRÍTICO
- [feito] Remoção de apps contava como feita só porque o comando respondeu ("disabled-user"); agora confere no
  celular (pm list packages -e). Se continuar ativo, tenta remover só para o usuário e confere de novo; se ainda
  assim ficar, mostra o app em "Não saíram" com o motivo real (ex.: bloqueio do Xiaomi).
- [feito] O aviso dizia "N app(s) removidos" mesmo com 0 ou com a tarefa em erro.
- [feito] Diagnóstico acusava sempre "Xiaomi fechando apps", "Vídeo engasgando" e "Câmera travando" (bastava ter
  RAM ≥ 7 GB, ter Netflix ou ter câmera). Agora mede o ESTADO: ajuste já ligado, app de vídeo já com compilação
  completa e câmera compilada não aparecem mais; aparece a lista "Já está bom".
- [feito] Teste de gravação no diagnóstico: se o celular recusa os ajustes (Xiaomi sem "Depuração USB
  (Configurações de segurança)"), vira problema CRÍTICO com o passo a passo, em vez de fingir que otimizou.
- [feito] Resultado da otimização etapa por etapa (✓/✗ + o que foi feito ou por que falhou) e nova medição no
  fim: "Resolvidos" x "Ainda pendente".

ALTO
- [feito] Ajustes de device_config (fim dos processos fantasmas) voltavam sozinhos: o Google sincroniza as flags e
  sobrescreve. Agora a sincronização é travada (device_config set_sync_disabled_for_tests persistent), com desfazer.
- [feito] "Câmera (Xiaomi) (everything)" e "Galeria (?)" viraram texto claro (completa / sem compilar / parcial).
- [feito] Lista de apps: Facebook pré-instalado e "Ativação Netflix (parceiro)".

RECOMENDADO (próximos)
- Validar no Redmi real cada etapa e montar a tabela por marca (o que o HyperOS aceita/recusa).
- Reanalisar sozinho depois que o celular volta do reinício.
- "Apps do sistema": mostrar também os demais apps pré-instalados fora da lista curada (hoje só na aba Técnico).

BAIXO / OPCIONAL
- App companheiro via Shizuku (fase 2), atalhos de perfil por horário, exportar relatório da otimização em PDF.

## Beta 3.7.0b3 (20/11/2026) — andamento em tempo real que não some

- A análise da Otimização virou tarefa do programa (POST /api/turbo/receita/analisar) com 5 etapas e progresso:
  trocar de aba ou de menu não cancela nem esconde mais — ao voltar, a barra continua de onde estava e o
  resultado aparece quando terminar.
- Barra de andamento nova (etapa, detalhe, %, tempo decorrido e quanto falta, trilha de etapas) em todas as abas
  do Otimizar para qualquer operação rodando no celular (otimizar, remover apps, destravar, espaço, flagrante...).
- O estado das tarefas em andamento é sincronizado pelo /api/estado: sobrevive a recarregar a janela; a tarefa
  que terminou com a tela fechada tem o resultado buscado sozinho.
- "Há uma operação em andamento" agora diz QUAL operação ("Espere terminar: otimização em andamento...").

## Beta 3.7.0b2 (20/11/2026) — por que trava, destravar app e Apps do sistema (foco Xiaomi)

- **Por que está travando** (aba Otimizar): antes do plano, o CelScan mede e mostra cada causa com a prova —
  apps sem compilar (% medido no dexopt; causa nº 1 depois de atualização do HyperOS), armazenamento quase cheio,
  modo economia ligado, calor, memória apertada / Xiaomi fechando apps, dias sem reiniciar, apps da marca ativos,
  interface pesada, Joyose ligado, animações lentas, apps de vídeo e câmera sem compilar. Cada causa já marca a
  etapa que a resolve no plano; no fim aparece "Reiniciar o celular" quando algum ajuste precisa.
- **Etapas novas**: desligar modo economia, destravar apps de vídeo (Netflix, YouTube, Prime, Disney+,
  Globoplay...), desativar o Joyose (opcional, avisa do calor).
- **Um app específico travando?**: Netflix, câmera, galeria ou qualquer pacote: compilação completa, sai do balde
  "raro/restrito", fica fora da economia de bateria da marca, cache limpo e reaberto do zero. Desfaz no Histórico.
- **Apps do sistema** (aba própria): lista curada maior — Xiaomi 44 apps (anúncios, duplicados, inúteis no Brasil,
  opcionais, avançados), Samsung 16, Google pouco usados 7, parceiros. Grupos com "marcar todos", o que se perde
  em cada app, lista "Já removidos" com botão Devolver e Reiniciar no fim. Nada é apagado: some só para o
  usuário.
- Limpeza: o card de faxina virou "Anúncios e câmera" (DNS + câmera).

## Beta 3.7.0b1 (19/11/2026) — antivírus mais forte e otimização que mostra resultado

Remoção de vírus
- **Remoção forte**: além de desinstalar, corta instalar outros apps, rodar escondido e notificar; se não sair,
  o app é suspenso (pm suspend). Depois de remover, o CelScan confere se o app **voltou sozinho** (dropper) e
  aponta quem o instalou.
- **"É falso alarme"**: o técnico marca o app; vale só para aquela assinatura digital (se trocar, volta a ser
  analisado). Ameaça com prova (lista pública, código de trojan) aparece sempre. Lista em Configurações.
- **Assinaturas offline**: impressões digitais (SHA-256) de APKs maliciosos do MalwareBazaar (chave gratuita do
  abuse.ch, guardada no cofre do Windows, atualiza 1x/dia) + listas próprias importadas em Configurações. Bateu =
  "ameaça confirmada", sem internet na hora da verificação.
- **Pegar no flagra**: observa o celular de 1 a 5 min enquanto a pessoa usa e aponta de qual app é o anúncio que
  aparece do nada (tela de anúncio aberta por cima de outro app), quem desenha por cima e quem usa a internet
  escondido (conexões por app em /proc/net/tcp).
- **Blindar o celular** (aparece depois de remover): Play Protect ligado, só a loja instala apps (tira a permissão
  de quem é de fora), DNS contra golpes (Cloudflare Security) e checklist do dono (senha Google, Pix, WhatsApp Web,
  PIN do chip). Tudo desfaz no Histórico.

Otimização
- **Antes e depois**: a Otimização completa mede a nota antes e depois e mostra o ganho em pontos e %.
- **Quem gasta a bateria**: mAh por app desde a última carga e tempo que cada um impediu o celular de dormir,
  com botão "Só rodar aberto".
- **Espaço**: maiores arquivos, repetidos (confere por hash, fica sempre 1) e mídia com mais de 6 meses
  (WhatsApp, Telegram, Downloads). Tudo é copiado para "CelScan Backups" no PC antes de apagar.
- **Monitor ao vivo** no Modo de jogo: temperatura, uso dos núcleos, FPS e quadros travados a cada 2 s, em
  gráfico. Jogos Unity/Unreal não informam quadros ao Android: aparecem só temperatura e processador.

O que ainda depende de celular de verdade (honesto)
- **Ajustes por marca**: testados em simulador e nas chaves documentadas do Android. Xiaomi/HyperOS, Samsung One UI
  e Motorola podem ignorar alguns (o CelScan confere depois de aplicar e avisa "o Android não aceitou"). Falta a
  tabela validada aparelho a aparelho — cada teste real que você fizer vira uma linha dela.
- **Formato do batterystats**: lido nos dois formatos conhecidos (Android 9–11 e 12+). Se algum aparelho mostrar a
  lista vazia, mande o modelo.
- **Fase 2 (app no celular via Shizuku)**: segue no plano, não começou. Hoje tudo roda do PC por cabo/Wi-Fi.

## Beta 3.6.0b3 (18/11/2026) — telas mais limpas

- **Otimizar**: os 12 painéis empilhados viraram 5 abas — Otimizar (otimização completa + nota), Limpeza (anúncios,
  apps da marca, câmera, apps parados, RAM), Bateria e espaço (o antigo Diagnóstico, sem os painéis repetidos),
  Desempenho (perfis, ajustes, jogo, calor, rede) e Técnico (compilação manual, lista completa de apps de fábrica,
  manutenção, editor, iPhone). Some a sub-aba duplicada do menu. Ação principal: "Ver o que dá para otimizar".
- **Resultado da verificação**: só 2 abas grandes (Problemas, Todos os apps); poderes, anúncios, câmera/microfone e
  internet viram "Detalhes" discretos.

## Beta 3.6.0b2 (18/11/2026) — certeza: "ameaça confirmada" × "suspeito"

Cada app ganha `certeza`: **confirmado** (lista pública, assinatura falsa, antivírus, código de trojan bancário,
robô do Telegram/Discord, servidor de spyware), **provável** (risco alto só por sinais), **vale conferir** (médio).
A frase do resultado só fala em "ameaça confirmada" quando há prova; senão diz "nenhum vírus confirmado, N apps
suspeitos para conferir".

## Beta 3.6.0b1 (18/11/2026) — visual novo, verificação estável e fim do "github.com espionagem"

Teste real num Xiaomi 24090RA29G (HyperOS, Android 16) mostrou 9 apps "ALTO" que eram falsos alarmes.

| Problema visto | Causa | Correção |
|---|---|---|
| "Fala com servidor de espionagem: github.com" em quase todo app | a lista MVT/Echap traz URLs de arquivos no GitHub; a URL virava o domínio inteiro | sites de hospedagem pública (GitHub, Google, nuvens, Telegram...) nunca viram domínio de ameaça, nem em cache antigo |
| Apps da Play sem ícone como "escondidos" (Verifier, Watch Manager, Editor da Galeria) | regra "sem ícone" valia para app da loja | só pesa em app de fora da loja |
| Facebook "fora da loja" e "instalado há 26 anos" | instalador `com.facebook.system` (pré-instalado) e data de fábrica 1970/2000 | instalador de parceiro conta como origem confiável; datas antes de 2009 são descartadas |
| "Código tenta usar root", "manda SMS", "bloco cifrado" em app sério | bancos procuram root para se proteger; recursos comprimidos parecem cifrados | "root" saiu; SMS só fora da loja; bloco cifrado só se o app também carrega código; sinal sem peso nem aparece |
| Processador "-3343 ms" | `date +%s%N` não existe em alguns Android | tempo medido pelo `/proc/uptime`; valor inválido vira "sem dados" |
| Tela de verificação parada nas bolinhas cinzas | no WebView2 o WebSocket não entregava o progresso | a consulta periódica também atualiza o andamento |
| Sair da tela perdia o andamento | tempo e etapas eram da tela, não da tarefa | tempo vem da tarefa; aviso "Verificação em andamento NN%" no menu |
| Porcentagem estranha | cada etapa valia o mesmo | porcentagem pelo peso de tempo de cada etapa, nunca volta para trás |

Visual: tema "Bancada" (cinza mineral, trilho grafite, amarelo de instrumento de medição), fonte Archivo,
sem brilhos/gradientes/papel quadriculado. Menu com 5 seções (Verificar vírus, Otimizar, Recuperar arquivos,
Atendimentos, Configurações). Tela de verificação centralizada com o personagem Lupi e medidor de régua.
Resultado abre com uma frase ("2 apps perigosos neste celular") e 3 ações; o resto fica em "Mais opções".

## Beta 3.5.0b1 (18/11/2026) — varredura de vírus refeita (Motor CelScan local, menos falso alarme)

Problemas relatados num aparelho real: ícones errados, nomes estranhos, apps faltando na lista, alarme grave em
apps oficiais (Caixa, WhatsApp) e um "gerenciador de PDF" malicioso que passou batido.

| Problema | Causa | Correção |
|---|---|---|
| Ícones e nomes errados | Agente desligado por padrão; apps da Play em pedaços guardam ícone no `split_config.*dpi.apk` | Agente ligado por padrão; sem ele, ícone lido também dos pedaços de densidade; aviso específico da Xiaomi ("Instalar via USB") |
| Faltavam apps na lista | varredura rápida só listava apps do usuário | apps de fábrica COM ícone entram na lista (`so_lista`) |
| WhatsApp/Caixa como risco grave | permissões (câmera, microfone, contatos, sobreposição) somavam pontos até em app da loja | permissões/appops só pesam fora da loja; acessibilidade/admin/notificações pesam pouco em app da loja e nada em app de fábrica |
| PDF malicioso não detectado | droppers chegam pela Play Store como utilitários | regra "Utilitário com poder de vírus" (PDF, QR, limpador... + acessibilidade/instalar apps/admin/SMS), vale para qualquer loja |
| Antivírus online ruim | dependia do VirusTotal | **Motor CelScan**: lê os `classes*.dex` e `assets/` pelo cabo e acha lista de bancos-alvo + acessibilidade, Pix, APK/DEX/bloco cifrado escondido, robô do Telegram/Discord, domínios de spyware, SMS, root, empacotadores. Cache por hash. VirusTotal virou opcional |

Rápido: motor nos apps que dão motivo (fora da loja, com poderes, sem ícone, utilitários). Completo: motor em todos.
Testes: `testes/test_motor.py` (12). Suíte: 348 ok.

## Beta 3.4.0b2 (18/11/2026) — Faxina geral (anúncios, apps da marca, DNS, câmera, Xiaomi)

- **Faxina da marca** (`celscan/acoes/faxina.py`): lista curada por fabricante com o que cada app faz e o que se
  perde. Xiaomi/Redmi/POCO: MSA e Analytics (anúncios em Configurações/Segurança/Arquivos/Temas), App Vault,
  carrossel de papéis de parede, Quick Apps, Navegador Mi, Mi Vídeo, Mi Música, GetApps; Joyose em "avançado".
  Samsung, Motorola e parceiros (Facebook, Amazon, operadora). Só aceita pacotes da lista; desativa via quarentena.
- **Bloqueio de anúncios por DNS privado** (no lugar de VPN): AdGuard, AdGuard Família, Mullvad, Cloudflare ou
  servidor próprio (NextDNS). `private_dns_mode=hostname`; desfaz pelo Histórico.
- **Câmera mais rápida**: compila câmera/galeria em `speed`, `pm clear --cache-only` (Android 14+), reinicia a
  câmera e avisa quando o armazenamento cheio é a causa.
- **Ajustes novos**: "Mais apps abertos" (`max_cached_processes=64`, contra apps que recomeçam) e
  "Interface leve Xiaomi" (`deviceLevelList v:1,c:3,g:3`, experimental). Ajustes agora podem ser por marca.
- **Receita** inclui faxina da marca, câmera, mais apps abertos (≥7 GB), DNS e interface leve (opcionais).

## Beta 3.4.0b1 (18/11/2026) — aba Turbo (funções dos otimizadores via Shizuku, pelo PC)

Base: análise de 64 fotos de dois apps (otimizador de compilação Rápida/Completa/Extrema e VOID ADB).
Decisão: **tudo pelo computador (USB ou Wi-Fi ADB)**. O shell do ADB tem o mesmo poder do Shizuku, sem
instalar nada no celular do cliente (importante em aparelho infectado) e sem o Shizuku cair com a tela apagada.

| Função vista nas fotos | No CelScan | Como (real) |
|---|---|---|
| Otimização Rápida/Completa/Extrema | Compilação por modo e grupo | `cmd package compile -m speed-profile/speed/everything -f` |
| Seus apps mais usados compilados | Escopo "5 mais usados" | estatística de uso do Android (`dumpsys usagestats`) |
| Apps do sistema / Play Services / WebView compilados | Escopos Sistema, Google, WebView | idem |
| Manter tela ligada durante a otimização | automático | `svc power stayon` e volta ao valor anterior |
| Ficha do aparelho | Ficha | getprop, `dumpsys display/thermalservice`, `/proc`, Vulkan das features |
| Nota VOID | Nota medida (0–100) | laço de CPU 1 e N núcleos, banda de memória, quadros travados, disco, latência |
| Calor e Lentidão | Calor e lentidão | status térmico, limite de cada cluster da CPU, `top`, carregando |
| Comilões de RAM (Leve/Soneca/Forte) | Comilões de RAM | `dumpsys meminfo` por estado; `am kill` / balde rare / `force-stop` |
| Fim dos processos fantasmas | Ajuste | `device_config max_phantom_processes` + `settings_enable_monitor_phantom_procs` |
| Congelador de cache | Ajuste | `device_config activity_manager_native_boot use_freezer` |
| Limite de processos | Ajuste "Menos apps escondidos" | `max_cached_processes` |
| Dados em repouso no Wi-Fi, Sem Wi-Fi automático, Sem troca de rede | Ajustes | `mobile_data_always_on`, `wifi_wakeup_enabled`, `network_avoid_bad_wifi` |
| Sem atualização automática | Ajuste | `ota_disable_automatic_update` |
| Hz sem queda / 60 Hz | Ajustes de tela | `peak_refresh_rate`/`min_refresh_rate` com o máximo real da tela |
| Perfis Bateria/Equilíbrio/Máximo | Perfis prontos | conjunto de ajustes com um único desfazer |
| Apps parados dormindo / esquecidos hibernando | Apps parados | `am set-standby-bucket rare/restricted` (acorda ao abrir) |
| Proibidos em segundo plano | Botão nos apps parados | appop `RUN_ANY_IN_BACKGROUND ignore` |
| Modo desempenho, Resolução e FPS do jogo | Modo de jogo | `cmd game mode` / `cmd game set --downscale --fps` (Android 12/13+) |
| Manutenção antecipada, Faxina do ART, Armazenamento rápido, Limpar cache | Manutenção | `bg-dexopt-job`, `pm art cleanup`, `sm idle-maint run`, `pm trim-caches` |
| Rede de partida | Rede da partida | banda, RSSI, link, ping e oscilação |
| Editor de configurações | Editor (técnico) | `settings list/put`, chaves que derrubam o ADB bloqueadas |
| Receita sob medida | Receita | plano montado pela ficha; executa tudo numa tarefa |

Tudo que muda configuração grava o valor anterior na quarentena (Histórico > Desfazer), inclusive `device_config`.

**Ficou de fora (placebo ou arriscado):** limpar pastas de log (sem root não acessa), "sem relatórios de erro"
e "limpeza de telemetria" (ganho desprezível), localização de fundo econômica (o padrão do Android já é 30 min),
"clock sustentado" e "bloquear economia" (precisam de app rodando), 5G/Bluetooth/NFC off no jogo (ganho mínimo),
"sem teste de conexão" (quebra login de Wi-Fi público), opção Samsung "velocidade de processamento" (chave não
documentada).

**Fase 2 (precisa de app no celular via Shizuku):** detecção automática do jogo, guarda térmica, mira/DPI por
jogo, contador de FPS na tela, agendamento de otimização e pós-atualização turbo automática.

Testes: `testes/test_turbo.py` (21). Suíte: 330 ok.

## Beta 3.3.0b2 (11/10/2026) — caçada de bugs 2 (sem funções novas)

| Área | Bug | Correção |
|---|---|---|
| API Wi-Fi | endereço `-H x` virava opção do adb | valida `host:porta` e código de 6 dígitos (422) |
| API backup/recuperação | categoria inválida dava 200 e a tarefa falhava depois | recusa na hora (422) |
| API abrir-pasta | aceitava arquivo (podia executar um .exe) e negava destino personalizado | só pastas; destinos escolhidos liberados |
| API ações | reiniciar/limpar/corrigir/finalizar rodavam com backup em andamento | 409 enquanto o aparelho está ocupado |
| API atualização | instalar fechava o programa no meio de uma tarefa | 409 com tarefa rodando |
| WebSocket | conexão fechada continuava como ouvinte (vazamento) | detecta desconexão e remove o ouvinte |
| Apps esquecidos / debloat | sem cancelamento, sem histórico, apagava dados | cancela, registra e remove com `-k` |
| Remoção | `adb uninstall` em app de fábrica | só `pm uninstall --user 0` |
| Backup | duas pastas do WhatsApp caíam no mesmo lugar; nomes CON/NUL | rótulos únicos; prefixo em nomes reservados |
| Recuperação | arquivos com mesmo nome/data se sobrescreviam | nome com hash do caminho |
| MTP | arquivo cortado era pulado para sempre | confere tamanho, recopia e apaga pedaço |
| Espelho | stderr do scrcpy enchia e congelava a tela | thread drena o log |
| Agente | erro após instalar deixava o app no celular; downgrade falhava | desinstala no erro; reinstala em downgrade |
| iPhone | comando travado prendia para sempre; backup decifrado ficava no disco | timeouts; apaga o decifrado (LGPD) |
| Otimização | debloat que falhava deixava item na quarentena; animação aceitava NaN/-1 | descarta; valida 0–10 |
| Laudo/evidências | nome do modelo com `/` quebrava o arquivo; pasta repetida | nome seguro; pasta única |
| Atualização | instalador baixado em pasta fixa | pasta temporária própria |
| CLI | traceback com pacote/categoria inválidos; restaurar falho saía com 0 | mensagem amigável (código 2); código 1 |
| Web | tarefas acumulavam sem limite; erros sem aviso em exportar/procurar/calcular/desfazer | limite de 30; avisos; desfazer mantém os que falharam |

Testes: `testes/test_v33_bugs2.py` (14 novos). Suíte: 313 ok, 3 pulados.

## Beta 3.3.0b1 (10/10/2026) — 50 upgrades por nível + caçada de bugs

**Crítico (10):** instalador forjado (diz Play Store, mas foi o adb/outro app) · app que voltou depois
de removido (só se reinstalado depois da remoção) · dropper ativo (instala + controla a tela) · lê
códigos do banco · golpe do empréstimo · teclado de fora da loja · padrão espião genérico aciona o modo
vítima (interface e CLI) · perfis/usuários extras e apps só neles · instaladores .apk guardados com
checagem de hash · apps sensíveis (2FA, senhas, carteira, banco, mensageiro) exigem confirmação.
Mais: log mascara pareamento/IMEI/telefone/e-mail/token; coleta lê tempo de tela, bateria por app,
processos vivos e o relógio do celular.

**Prioridade (10):** hashes incrementais (cache por tamanho+data) · prazo aprendido neste PC · aviso
de bateria baixa · plano por app na confirmação · "Abrir no celular" · varredura liga sozinha na OS
aberta · bases offline (`--exportar/--importar`, zip validado) · selos Rodando/Voltou/Dados importantes ·
Finalizar atendimento · conferência automática depois de remover.

**Alto (10):** golpe do empréstimo e leitura de códigos no plano · tempo de tela por app · bateria por
app · aba Poderes especiais · plano de ação no laudo PDF · apagar instaladores .apk com desfazer ·
procurar app em todas as análises (`historico --app`) · ameaças do mês no painel · revisão gratuita
com lembrete no WhatsApp.

**Médio (10):** lembra o modo · % no título · legenda dos níveis · copiar lista de risco · inicial
colorida no PDF · filtro do histórico · Ctrl+Enter · CSV com colunas novas · "por que está ok" ·
prazo da revisão configurável.

**Baixo (10):** `--version` · números pt-BR · ícone da aba na cor da nota · "Celular limpo!" ·
confirmação ao copiar · atalho VirusTotal pelo hash · +19 redes de anúncio · contato da loja no
rodapé do laudo · leitor de tela anuncia a etapa · `apps --risco`.

| Bugs achados nesta rodada | |
|---|---|
| Remover app espião pela CLI acontecia por padrão (Enter), sem o aviso de que alerta quem instalou | ✅ padrão "não" + aviso |
| `find /sdcard` não entra no link `/sdcard`: a busca por .apk guardados não acharia nada no aparelho | ✅ `/sdcard/` |
| App só desativado (não removido) seria marcado como "voltou" na visita seguinte | ✅ compara a data de instalação |
| App reinstalado pelo dono na Play Store seria marcado como "voltou" (+50) | ✅ só fora da loja |
| Teclado/leitor de notificações do F-Droid ou copiado pelo Smart Switch virava "suspeito" | ✅ lojas alternativas e transferência fora |
| Perfil "Apps duplos"/Dual Messenger contava como usuário extra; apps no perfil de trabalho eram ALTO | ✅ ignorados / MÉDIO |
| Prazo 0 (sem revisão) virava 30 dias | ✅ |
| Tempo da coleta nunca entrava na média (nº de apps definido tarde) | ✅ |
| Relógio do celular zerado (1970) estragaria "instalado há X dias" | ✅ ignora relógio inválido |
| Ranking de ameaças e busca no histórico carregavam o JSON inteiro (com ícones) de cada análise | ✅ JSON1 no SQLite, plano B em Python |
| `@@USER` sem número derrubava o parser (achado no fuzz) | ✅ |
| `int()` em dígito sobrescrito ("²") passava pelo `isdigit()` | ✅ `isdecimal()` nos parsers |
| Zip de bases inválido derrubava a CLI com traceback; caminho `../` no zip | ✅ mensagem / ignorado |
| APK guardado sem tamanho (stat falhou) nunca podia ser apagado | ✅ |
| Progresso dos hashes contava apps em dobro no plano B | ✅ |
| Contato da loja com emoji quebraria o rodapé do PDF | ✅ |

## Beta 3.1.0b1 (10/10/2026) — versão unificada (GitHub + CelScan 3.0 do chat)

Comparação feita entre esta base (3.0.0b11) e a versão 3.0 gerada no chat. Esta base estava muito à
frente (interface React, instalador, Agente, balcão, MTP, 50+ testes); a outra tinha funções que
faltavam aqui. Juntei as duas sobre esta base:

| Veio da versão do chat | Situação |
|---|---|
| Nome/ícone de **todos** os apps (antes só dos suspeitos), pt-BR, ícone vetorial/adaptativo | ✅ |
| Pop-ups de anúncio pelo histórico de uso + redes de anúncio + gatilhos no manifesto | ✅ |
| "Quem está na tela agora?" | ✅ interface e `celscan na-tela` |
| Origem do APK (Chrome, WhatsApp...), disfarce de ícone, imitação pelo nome, falso app do sistema | ✅ |
| Sensores (quem usou câmera/microfone/localização/SMS e quando) | ✅ |
| Rede: VPN sempre ligada / conectada, DNS privado (leitura apenas) | ✅ (era pendência do b6) |
| Raio-X do celular, Assistente e Modo cliente | ✅ |

| Upgrades novos | Situação |
|---|---|
| 6 modelos de interface que mudam a estrutura (Estúdio, Compacto, Toque, Revista, Assistente, Cliente) | ✅ |
| Internet por app + alerta de app escondido enviando muitos dados | ✅ (era pendência do b6) |
| Notificações em excesso; ações "bloquear em 2º plano" e "silenciar" (com desfazer) | ✅ |
| Laudo PDF com nome e ícone do app, data de instalação e origem | ✅ |
| Lista completa com busca, ordem e CSV; "Selecionar os de risco alto" | ✅ |

| Bugs corrigidos | |
|---|---|
| Lista e laudo mostravam `com.xxx` para quase todos os apps (nome só era lido dos suspeitos) | ✅ |
| WebSocket nunca subia no .exe: a lib `websockets` não estava nas dependências (o build coletava um módulo inexistente) | ✅ |
| Cache de rótulo gravava o nome do pacote para sempre quando o APK não trazia nome | ✅ |
| Avisos informativos (BAIXO) tiravam 10 pontos da nota | ✅ não tiram mais |

**Falta confirmar no aparelho real:** formato do `dumpsys usagestats` (eventos) e do
`batterystats --checkin` por fabricante; ícones SVG não aparecem no PDF (só PNG/WebP).

## Beta 3.0.0b11 (04/10/2026) — Resgate de fotos sem depuração (MTP)

Para quando a depuração não dá para ligar: com o celular desbloqueado em "Transferência de
arquivos", o CelScan usa o próprio Windows (Shell do Explorer) para copiar DCIM, Imagens, Vídeos,
Downloads, Documentos e mídia do WhatsApp/Telegram para `Documentos/CelScan Backups/<aparelho>
(Transferência de arquivos)`. Só leitura, pula o que já foi copiado (dá para pausar e continuar),
avisa quando o celular está "só carregando". Aparece em Conectar (sem aparelho) e em Tela quebrada.
Limite honesto: conversas e dados de apps não passam por MTP. Só Windows.
Fica de fora, de propósito: ligar a depuração à força ou passar por bloqueio/conta Google.

## Beta 3.0.0b10 (01/10/2026) — Correções automáticas (todas as marcas)

Painel no Diagnóstico que procura configurações que causam defeitos comuns e corrige com um clique,
gravando antes o valor atual (Desfazer tudo). Confere depois de corrigir: se o aparelho não aceitar,
diz "não aceitou" em vez de fingir que deu certo.

| Detecta | Sintoma para o cliente |
|---|---|
| "Não manter atividades" ligado | Apps fecham ou recomeçam ao trocar de app |
| "Mostrar toques" / "Local do ponteiro" | Bolinhas onde toca / linhas e números no topo |
| Animações acima de 1x | Celular parece lento |
| Data/hora ou fuso automáticos desligados | WhatsApp e banco dão erro de conexão |
| Notificação flutuante desligada | Notificações não aparecem no topo |
| "Não perturbe" esquecido | Notificações e ligações sem som |
| Densidade ou resolução da tela alteradas | Tudo pequeno/grande demais, imagem cortada |
| "Permanecer ativo" e fonte gigante (opcionais, vêm desmarcados) | Tela não apaga carregando / letras enormes |

Também: botão **Otimizar apps** (recompila os apps, 5 a 30 min).

## Beta 3.0.0b9 (01/10/2026) — pedidos após o teste no Redmi Note 15 Pro 5G

| Item | Situação |
|---|---|
| "7 câmeras" exagerado | ✅ agora mostra total de sensores + traseiras/frontais, e explica que inclui macro/profundidade; "Maior foto" com nota sobre junção de pixels |
| Bateria sem saúde nem ciclos no Redmi | ✅ varre TODOS os medidores do sistema (battery/bms/qg...), não só o padrão; aceita cycle_count e battery_cycle |
| RAM 7,3 GB / 227 GB de 256 | ✅ conferido: está correto (reserva do sistema e formatação); não era erro |
| Forçar reiniciar / recovery / fastboot (bootloader) | ✅ com confirmação e aviso honesto de cada modo; não apaga nada nem mexe na senha |
| Visual "feio" / temas | ✅ profundidade (sombra, brilho, gradiente), medidor com brilho, menu com barra de acento; novo tema **Oficina** (grafite + ciano) de destaque; claro/escuro repaginados |

**Pendente de confirmação sua:** se no Redmi a saúde da bateria e os ciclos passaram a aparecer
(alguns aparelhos realmente não expõem esses dados por USB sem root — aí continua "não verificado",
que é o honesto).

## Beta 3.0.0b8 (01/10/2026) — pedidos após o teste do b7

| Item | Situação |
|---|---|
| Aviso "driver Xiaomi, driver Xiaomi, driver Xiaomi" repetido | ✅ corrigido: um aviso por fabricante (o Windows lista cada interface USB do aparelho) |
| Print da tela do celular | ✅ botão no Diagnóstico; salva PNG em `Documentos/CelScan Backups/<aparelho>/Prints` |
| Saúde da bateria: veredito e ciclos restantes até 80% | ✅ estimado pelo desgaste real por ciclo; sem dado, usa 500 ciclos e avisa |
| Peças originais ou trocadas | ✅ só **indícios** da bateria; tela/câmera não dá por USB e o resultado diz isso |
| Teste de desempenho com nota 0–1000 (hardware, armazenamento, fluidez) + inventário de câmeras | ✅ estimativa própria, não comparável ao AnTuTu (dito na tela) |
| Miniatura do celular conectado | ✅ desenho offline com marca e modelo (Conectar e Diagnóstico) |
| Identificação (modelo, Android, patch, série) não aparecia no Diagnóstico, na CLI e no laudo de seminovo | ✅ corrigido (bug antigo de nome de campo) |

## Beta 3.0.0b7 (01/10/2026) — o que tinha ficado de fora (sem custo)

| Item | Situação |
|---|---|
| Motor: conexão direta com o servidor do adb (adbutils) + leituras em paralelo | ✅ com fallback automático para o modo por processo; nunca liga o adb embutido do adbutils |
| Atualização automática (canal estável/beta) pelo GitHub Releases, SHA-256 conferido | ✅ substitui o principal motivo do Tauri |
| CelScan Agente (app Android temporário, 16 KB, sem Gradle) + "Apps esquecidos" | ✅ só leitura, só o shell do adb consulta, removido no fim |
| Laudo com QR verificável online (Ed25519, página estática no GitHub Pages) | ✅ falta você ligar o Pages (Settings > Pages > Source: GitHub Actions) |

**Decisão sobre o Tauri (minha recomendação: não migrar agora).** O ganho que ele traria
(instalador nativo e atualização automática) já existe: Inno Setup + atualização pelo Releases. A
janela continua sendo o WebView2 do Windows nos dois casos. Migrar seria reescrever empacotamento e
inicialização, com risco, sem função nova para o usuário. Fica como opção futura.

**Continua pendente:** os 3 itens interrompidos pelo filtro de segurança (análise de APK por
conteúdo, consumo de bateria por app, configuração de rede), testes em aparelho real, e itens com
custo (assinatura de código).

## Beta 3.0.0b6 (01/10/2026) — entregue

| Item | Situação |
|---|---|
| Domínios dos indicadores do MVT (dívida 4) | ✅ usados, com checagem de subdomínio |
| Temas Bancada, Noite, Terminal, Alto contraste, Minha Loja (cor do logo) + tamanho de texto | ✅ com Vitest no CI |
| Modo proteção à vítima de stalkerware (documentar antes, contatos de apoio, confirmação) | ✅ |
| Histórico: o que mudou desde a última visita (inclui certificado trocado) | ✅ |
| Balcão: ordem de serviço, pacotes de 1 clique, WhatsApp, painel do dia/mês, CSV | ✅ |
| Laudo de seminovo (bateria com veredito, IMEI, checklist de hardware, assinaturas) | ✅ |
| Debloat com níveis Recomendado/Avançado/Especialista (nunca "inseguro") | ✅ |
| Teste de desempenho real (abertura de apps, gravação/leitura) | ✅ |

**Pendências (para revisar juntos ou depender de você):**
- Interrompidos por um filtro automático de segurança, não retomados por conta própria: análise de
  APK por conteúdo, painel de consumo de bateria por app e leitura da configuração de rede.
- Depende do celular real: confirmar tudo acima, conexão Wi-Fi/USB, bateria/IMEI por fabricante,
  keyring e aviso de driver no Windows.
- Reescritas grandes: adbutils + vários aparelhos em paralelo, Tauri, Agente Android, Nuvem.
- Custo seu (pergunto na hora): assinatura de código e hospedagem da nuvem.

## Decisões que eu preciso de você (com minha recomendação)

Antes de começar, preciso destas respostas — algumas têm custo:

| # | Decisão | Minha recomendação |
|---|---|---|
| D-A | **Migrar para Tauri 2 agora** ou manter pywebview e migrar por último? | **Migrar por último.** O front React já roda; Tauri dá instalador nativo/auto-update, mas trava tudo se vier primeiro. Faço o motor e as funções antes; Tauri na Fase 2. |
| D-B | **Empacotar o motor Python** com Nuitka ou PyInstaller? | **PyInstaller agora** (já funciona), avaliar **Nuitka** depois (mais rápido/menor, porém mais frágil com FastAPI/uvicorn). |
| D-C | **Agente Android (Kotlin)**: construo? Exige build Android (Gradle) no CI. | **Sim, mas na Fase 3.** Resolve nome/ícone/uso/rede de um jeito que o ADB não faz. Enquanto isso, uso a Play Store como fonte de nome/ícone. |
| D-D | **Assinatura de código** (Windows ~US$ 200–400/ano; EV mais caro). Sem ela: "editor desconhecido" e antivírus reclamando. | **Comprar antes do auto-update (Fase 2/D7).** Recomendo certificado OV; te pergunto de novo na hora. **Custo seu.** |
| D-E | **CelScan Nuvem (Next.js/Vercel)**: verificação de laudo, licença, painel. Tem custo de hospedagem. | **Só na Fase 7.** Começo com verificação de laudo estática (grátis na Vercel); licença Ed25519 **offline** não precisa de servidor. |
| D-F | **IA opcional** (resumo do laudo): qual provedor e **quem paga a chave**? | **Desligada por padrão**, o usuário põe a própria chave (guardada no keyring). Recomendo Claude; te consulto sobre custo antes de ligar. |
| D-G | **Repositório público ou privado?** Hoje é público. | Com marca própria e venda, **tornar privado** antes da Fase 5 (balcão/negócio). |
| D-H | **Preço** (ver COMPARATIVO seção 6): Técnico **vitalício R$ 149**? | **Sim** — é o golpe mais forte contra as assinaturas em dólar dos concorrentes. |

## Fases (ordem por impacto × esforço; segue a seção 9 do seu pedido)

### Fase 0 — Fundação de qualidade (rápida, sem quebrar nada) — ✅ CONCLUÍDA (b5)
- ✅ Quarentena em **zip com senha `infected`** + Cryptodome (dívida 5 — antivírus para de apagar prova).
- ✅ **SHA-256 + allowlist de host** em todo download (dívida 7); scrcpy 4.1 com hash fixado.
- ✅ Segredos no **keyring** do sistema, com migração e fallback (dívida 10).
- ✅ Detecção de **driver USB do fabricante** no Windows + link do driver na tela Conectar (dívida 6).
- **Testado:** 90 testes (pytest) + build da interface. 🔬 **Falta confirmar no Windows real** (keyring
  no Gerenciador de Credenciais, aviso de driver com celular de verdade).

### Fase 1 — Motor sólido (prioridade 1 do seu pedido)
- Migrar `core/adb.py` para **adbutils** (conexão persistente) + **asyncio** por aparelho (dívida 1).
- **Motor de plugins**: cada verificação vira plugin com manifesto (id, plataforma, coleta, parser,
  regras, ações, desfazer). `core/analise/acoes` atuais viram os primeiros plugins.
- **Pacotes de regras/IOCs versionados** e atualizáveis (dívida 11); parsear os **domínios** dos
  IOCs do MVT (dívida 4).
- Cache de assinatura/hash cobrindo **todos** os apps (dívida 2).
- **Meta de desempenho:** 200 apps em ≤ 90 s. **Risco:** médio (refator grande, mas com testes).

### Fase 2 — Interface: temas, layouts e Tauri
- **Design system** com tokens + catálogo de componentes; acessibilidade AA.
- **Temas**: Bancada, Noite, Terminal, Alto contraste, Minha Loja (cores do logo).
- **Layouts**: Assistente, Painel técnico, Balcão (kanban), Modo cliente (2ª tela).
- **Visualizações**: Raio-X (bolhas), Linha do tempo, Medidor com decomposição.
- Migrar o empacotamento para **Tauri 2** (motor Python como sidecar) + **auto-update** + assinatura.

### Fase 3 — Nomes/ícones + Agente Android + Segurança avançada
- **Agente Android (Kotlin)** instalado por adb e removido no fim: nome/ícone em lote, uso, rede,
  VPN/certificados. Fallback: Play Store.
- **Segurança**: análise estática de APK (manifesto/strings/URLs + YARA + domínios IOC); apps que
  imitam o sistema; ícone escondido pós-instalação; reputação na Play; **modo vítima** de
  stalkerware (documentar antes de remover, contatos de apoio — Ligue 180).

### Fase 4 — Balcão, laudos e negócio
- Ordem de serviço, pacotes de serviço (1 clique), painel da loja (CSV).
- Modelos de laudo: Clássico, Moderno, Resumido, Técnico, **Seminovo**.
- Estrutura de **licença Ed25519 offline** + planos (preços configuráveis).

### Fase 5 — Demais funções
- Sensores, consumo em 2º plano (wakelocks/batterystats), rede (VPN/DNS), modo profundo
  (AndroidQF+MVT), apps esquecidos, lote, transferência entre aparelhos (essencial), tendência de
  bateria/armazenamento, teste de desempenho (am start -W, dd).

### Fase 6 — Nuvem e IA (opcionais, com consentimento)
- Verificação de laudo por QR (hash assinado, sem dado pessoal); painel multiloja; distribuição de
  regras/IOCs; explicação por IA (chave do usuário, só metadados) e automações YAML.

## Riscos principais
- **Refator do adb (Fase 1)** pode regredir a coleta → mitigo com os testes atuais + fixtures reais.
- **Agente Android** adiciona build Gradle no CI e superfície de segurança → assinado, removido no fim, sem internet.
- **Tauri** muda todo o empacotamento → só depois do motor estável; mantenho pywebview até validar.
- **Assinatura de código e Nuvem** têm **custo seu** → paro e pergunto (D-D, D-E).
- **Aparelho real**: eu não testo daqui; cada fase depende de você rodar e mandar as saídas.

---

# CelScan v3 — Plano de implementação (já executado — histórico)

> **Plano aprovado em 30/09/2026.** Decisões registradas abaixo, em "Decisões tomadas".

## Decisões tomadas (30/09/2026)

| # | Decisão | Resposta |
|---|---|---|
| 1 | Nome/destino | **CelScan é o produto.** O v0.2 é substituído quando a Etapa A ficar pronta |
| 2 | Testes em aparelho real | **Sim**: você roda `celscan fixtures` em 3 marcas e os testes guiados ao fim de cada etapa |
| 3 | Interface | **FastAPI + React + pywebview** |
| 4 | PDF | **reportlab + qrcode** |
| 5 | Certificados dos bancos | **Sim**: comando que extrai os certificados dos apps de banco do seu celular (junto com o item B1) |
| 6 | Assinatura digital do `.exe` | **Adiada.** ⏰ **Lembrete:** perguntar de novo no fim da Etapa A (A3, instalador novo) e antes da D7 (atualização automática) |
| 7 | Repositório público/privado | Continua como está. Mudar a visibilidade é com você, nas configurações do GitHub |
| 8 | Modo balcão grátis/pago | Em aberto; só afeta a D4 (modo balcão) |

## Beta 3.0.0b4 (30/09/2026): correções do aparelho real + novas funções

Testado no Redmi (24090RA29G) do dono: conectou por USB, laudo saiu. Ajustes:

| Item | Situação |
|---|---|
| **Conexão "Reconectando..."** | ✅ o status agora reflete o polling (fica verde mesmo se o WebSocket não subir); a lib `websockets` passou a ser empacotada de verdade no `.exe` |
| **Falsos positivos no laudo** | ✅ apps de sistema atualizados pela loja não são mais acusados de "escondido/fora da loja" (usa `pm list packages -s`); GetApps `com.xiaomi.discover` reconhecida; SMS padrão "null" ignorado; apps de consumo conhecidos na lista de confiáveis |
| **Diagnóstico completo** | ✅ saúde real da bateria (capacidade vs projeto, ciclos), situação, identificação e IMEI (via `service call`), espaço, RAM, pastas grandes — CLI, API e tela nova |
| **Limpeza** | ✅ cache + lixo seguro (miniaturas, temporários, cache do Telegram), medindo o quanto libera; nunca apaga mídia pessoal (irreversível) |
| **Recuperação de sobras** | ✅ lixeira da galeria, miniaturas e mídia deixada nos apps; aviso honesto: sem root não há undelete real nem recuperação de WhatsApp apagado |
| **Espelho: streaming travando/preto** | ✅ "modo compatível" (resolução/taxa menores + buffer); aviso de que DRM aparece preto de propósito; atalhos que abrem direto as telas de ajuste no celular |
| **iPhone: ver por USB** | ✅ nome, modelo, iOS, IMEI e saúde da bateria (precisa do libimobiledevice); varredura completa (backup+MVT) continua no `celscan ios` |
| **Interface** | ✅ novas seções Diagnóstico, Recuperar; painéis de iPhone e atalhos |

**Recusado (e por quê):** função de "espionagem" de celular/redes sociais — é stalkerware,
é crime e contradiz o produto, que existe para detectar e remover exatamente isso.

**Não testado em aparelho real ainda:** limpeza, recuperação, diagnóstico de bateria/IMEI
(varia por fabricante), iPhone (precisa de Mac/Windows com libimobiledevice).

## Extra pedido em 30/09/2026: tela quebrada (beta 3.0.0b2)

| Item | Situação |
|---|---|
| **D1 Espelhamento (antecipado)** | ✅ scrcpy embutido: ver e controlar, só ver, desligar a tela do celular, gravar em vídeo; botão "Ver a tela" também no resultado |
| **Modo mouse sem depuração (OTG)** | ✅ toque quebrado: o mouse/teclado do PC controla o celular sem depuração USB, para ligar a depuração e tocar em Permitir; o CelScan pausa o adb enquanto isso |
| **Cópia dos dados (parte do item 13)** | ✅ por categoria, só leitura, datas preservadas, conferência de tamanho (SHA-256 opcional), retomada, relatório e LEIA-ME com aviso de LGPD, lista de apps |
| **Guia por situação** | ✅ autorizado / toque quebrado / sem imagem / não liga, com os limites reais explicados |

**Ainda falta do item 13 (D6):** contatos, SMS e registro de chamadas (o Android bloqueia pelo
adb sem um app auxiliar), prévia com imagens e escolha de pasta pela janela do Windows.
**Não testado em aparelho real:** tudo isso. O modo mouse (OTG) no Windows depende do driver
USB do celular; se falhar, o guia oferece o mouse USB com adaptador OTG.

## Etapa A: concluída em 30/09/2026 (beta 3.0.0b1)

| Item | Situação | Como foi testado |
|---|---|---|
| A1 Backend | ✅ FastAPI + WebSocket, track-devices, tarefas canceláveis, Wi-Fi com QR, token por sessão | 11 testes de API com o ADB simulado |
| A2 Interface | ✅ Conectar (passo a passo por marca, Wi-Fi), Modo, Varredura, Resultado, Desfazer em 10 s, Histórico, Configurações; tema claro/escuro | Chromium (Playwright) com o ADB simulado, sem erros de console |
| A3 Empacotamento | ✅ CelScan.exe + celscan-cli.exe com adb e scrcpy; instalador que remove o v0.2 | Build no Windows (GitHub Actions) + `celscan-cli.exe --help/bases`; binário completo testado no Linux |
| A4 Laudo PDF | ✅ Cliente e técnico, QR + código de verificação | Testes de texto do PDF e verificação |

**Não testado ainda (depende de você):**
- aparelho real;
- a janela no Windows (pywebview/WebView2);
- o instalador de verdade (instalar, atualizar sobre o v0.2, desinstalar);
- o pareamento Wi-Fi com celular de verdade.

**Pendências da Etapa A:**
- imagens no passo a passo por marca (hoje é só texto);
- a marca não é detectada antes de o celular autorizar o computador (o usuário escolhe).

⏰ **Lembrete (decisão 6): assinatura digital do `.exe`.** O instalador novo está pronto e ainda
sai sem assinatura. Pergunto de novo antes da D7 (atualização automática).

## Onde estamos (antes da Etapa A)

A **Fase 0 está concluída**: 10 commits, todos já no GitHub (branch `ccr-b3fdeeb6-jqhbn5`).
O CI roda **ruff + 44 testes** no Windows e no Linux, com Python 3.9 e 3.12, e está todo verde.

| Item da Fase 0 | Situação |
|---|---|
| Rodar `android` e `otimizar` e corrigir falhas | ✅ só com o **ADB simulado** (veja o aviso abaixo). Corrigido: travamento sem teclado (EOFError); remoção não tirava o app de administrador; animações sem desfazer; janela de console no Windows; linha de erro do appops lida como válida |
| Pacote `core/ analise/ acoes/ ios/ relatorio/ api/ cli.py` | ✅ `python celscan.py android` continua funcionando; também `python -m celscan` |
| Coleta separada da análise; `regras.yaml` | ✅ peso + título + "o que significa" + "o que fazer" em cada regra; `~/.celscan/regras.yaml` sobrescreve |
| Log de comandos adb com tempos | ✅ `~/.celscan/logs/celscan.log` |
| ruff + type hints + pytest | ✅ leitores com 94% de cobertura; teste de ponta a ponta com `fake_adb.py` |
| SQLite (aparelhos, varreduras, ações, clientes) | ✅ + comando `celscan historico`; clientes só com consentimento e com exclusão (LGPD) |
| Bases em segundo plano + modo offline | ✅ indicadores, UAD e certificados; `--offline`; comando `celscan bases` |
| Parsers tolerantes com aviso visível | ✅ "Verificação de X não disponível neste aparelho" na tela, no laudo e no JSON |

**⚠️ Aviso sobre o teste em aparelho real.** O plano diz que há um celular conectado, mas eu rodo
num servidor na nuvem e **não tenho acesso a nenhum celular**. Tudo foi testado com o ADB simulado
e com fixtures **sintéticas** (marcadas como tal em `testes/fixtures/LEIAME.md`).

Para resolver, criei o comando `python celscan.py fixtures`. Ele grava a saída real de cada comando
(inclusive os que a Fase 3 vai usar) e anonimiza serial, IMEI, e-mails, MACs, redes Wi-Fi e IPs.
**Preciso que você rode esse comando em 3 marcas** (ex.: Samsung, Motorola e Xiaomi) e mande as
pastas geradas. Até lá, nenhuma funcionalidade pode ser declarada "testada no aparelho real".

## Ordem final (ajustada pelo COMPARATIVO.md)

**Como ler a coluna "Esforço":** estimativa do **meu** tempo de implementação, com testes
automáticos, em dias de trabalho. Não inclui as rodadas de teste no seu aparelho.

**Mudanças em relação ao plano original, vindas da pesquisa:**
- A proteção Pix ganhou a detecção de **captura de tela** e de **imitação de nome**, porque é
  assim que o PixRevolution (2026) funciona.
- **Nome e ícone reais** subiram de prioridade: sem eles, nenhuma tela é legível para leigo.
- **Laudo PDF** veio para o começo, porque todas as funcionalidades escrevem nele.
- **Backup completo** e **atualização automática** desceram. A atualização automática depende
  da assinatura digital do programa (decisão 6).

### Etapa A: base da interface (Fase 2)

| # | Item | Esforço |
|---|---|---|
| A1 | Backend FastAPI reaproveitando os módulos; WebSocket com progresso por etapa; tarefas canceláveis; cabo desconectado encerra a tarefa limpo | 2 d |
| A2 | Frontend React/TypeScript/Tailwind com identidade "bancada técnica", tema claro/escuro e navegação por teclado; telas: Conectar (detecção automática do cabo, passo a passo por marca, Wi-Fi com QR), Modo, Varredura, Resultado (nota + cards), Ações com "Desfazer" por 10 s | 4 d |
| A3 | Empacotamento: um `.exe` com pywebview + adb + scrcpy; build reproduzível no GitHub Actions; substitui o instalador atual | 1,5 d |
| A4 | Laudo **PDF** nativo (resumido e técnico) com QR code + hash de autenticidade (item 18) | 1,5 d |

### Etapa B: segurança (Fase 3, prioridade máxima)

| # | Item do plano | O que muda depois da pesquisa | Esforço |
|---|---|---|---|
| B1 | **1. Proteção Pix e bancos** | Acessibilidade + sobreposição + **captura de tela (PROJECT_MEDIA)** + app bancário no mesmo aparelho; certificado oficial; typosquatting (`com.whatsaap`, "Correios", "Sicredi"...) | 2,5 d |
| B2 | **8. Nome e ícone reais** | Cache por hash; lê só o necessário do APK | 2 d |
| B3 | **6. Gerenciador de permissões** | Revogar/tirar sobreposição/tirar acessibilidade em 1 clique, com desfazer | 1,5 d |
| B4 | **7. Histórico e diferenças** | Usa os "retratos" do banco (já existem) | 1,5 d |
| B5 | **2. Painel de sensores** | Últimos acessos pelo `appops`; destaca app sem ícone ou fora da loja | 1,5 d |
| B6 | **4. Análise de rede** | VPN, VPN sempre ativa, DNS privado, proxy global e de APN | 1 d |
| B7 | **3. Consumo em segundo plano** | `netstats`/`batterystats`; formato varia muito entre marcas, **depende das fixtures reais** | 2 d |
| B8 | **5. Modo Profundo** | Baixa o AndroidQF, roda `mvt-android check-androidqf`, traduz o resultado; análise de bugreport | 2 d |

### Etapa C: otimização e armazenamento

| # | Item | Esforço |
|---|---|---|
| C1 | **11. Debloat no nível do UAD**: 4 níveis traduzidos ("Inseguro" escondido por padrão), filtro por marca, perfis salvos e aplicáveis em lote, multiusuário/perfil de trabalho, sempre **desativar** antes de desinstalar | 2 d |
| C2 | **12. Otimização mensurável**: antes/depois de espaço, cache, `am start -W` de 3 apps e apps em segundo plano | 1,5 d |
| C3 | **10. Apps esquecidos** (`usagestats`) | 1 d |
| C4 | **9. Limpeza guiada de armazenamento**: grandes, duplicados por hash, APKs em Download, mídia do WhatsApp, miniaturas; prévia com imagens; "copiar para o PC antes" | 2,5 d |

### Etapa D: praticidade

| # | Item | Esforço |
|---|---|---|
| D1 | **15. Espelhamento de tela** (scrcpy embutido) | 1 d |
| D2 | **14. Gerenciador de apps em lote** (APK/XAPK/APKM, extrair, parar, limpar, congelar) | 1,5 d |
| D3 | **16. Checklist de hardware + laudo de seminovo** | 2 d |
| D4 | **17. Modo balcão** (vários aparelhos, cliente, OS, logo, WhatsApp/e-mail, LGPD) | 3 d |
| D5 | **19. iPhone mais completo** (apps, perfis/MDM, crash logs, bateria, backups) | 2,5 d |
| D6 | **13. Backup antes de formatar** (hash, retomada, relatório) | 3 d |
| D7 | **20. Atualização automática** do programa e das bases, com changelog | 1,5 d |

### Etapa E: qualidade e entrega (Fase 4)

Fixtures de 3 fabricantes, meta de desempenho (200 apps em até 2 min, medida no log), robustez
com o cabo desconectado, `README.md` com imagens e `DESENVOLVIMENTO.md`: **3 d**.

**Total estimado: ~51 dias de trabalho**, sem contar as rodadas de teste no seu aparelho.
Ao fim de cada etapa entrego um resumo com: o que foi feito, o que foi testado no aparelho real,
o que ficou pendente e o que você precisa decidir.

## Decisões que eu precisava de você (texto original)

1. **Nome e destino do produto.** Proposta:
   - o CelScan vira o produto principal;
   - o "Removedor de Vírus Android" v0.2 (janela simples, já publicado na página Releases)
     continua disponível até a nova interface (Etapa A) ficar pronta, e aí é substituído;
   - o repositório pode continuar o mesmo ou ser renomeado.
2. **Testes em aparelho real.** Você topa rodar `python celscan.py fixtures` em 3 marcas e
   fazer os testes guiados no fim de cada etapa?
3. **Tecnologia da interface.** FastAPI + React + pywebview, como no seu plano:
   - o `.exe` deve ficar em torno de 60–90 MB com adb e scrcpy (estimativa);
   - o build passa a precisar de Node, o que o CI resolve.

   Confirma? A alternativa é manter a janela Tkinter, que é mais leve e mais simples.
4. **PDF.** Recomendo `reportlab` + `qrcode` (Python puro, sem instalar nada extra no Windows).
   O WeasyPrint deixaria o laudo mais bonito, mas exige GTK.
5. **Certificados dos bancos.** A lista precisa ser conferida em aparelho real. Posso criar um
   comando que extrai os certificados dos apps de banco instalados pela Play Store no seu celular
   e os adiciona à lista. Você tem acesso a vários apps de banco para isso?
6. **Assinatura digital do `.exe`** (certificado de code signing, custo anual). Sem ela:
   - o Windows mostra "editor desconhecido";
   - antivírus tendem a marcar o programa como suspeito (irônico para um antivírus);
   - a atualização automática (D7) fica menos confiável.

   Você pretende comprar?
7. **Repositório público ou privado.** Hoje ele é público. Com modo balcão, logo de loja e
   possível venda, talvez faça sentido torná-lo privado.
8. **Modo balcão grátis ou pago?** Isso muda se vamos precisar de licença/ativação.
