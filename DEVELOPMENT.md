# Desenvolvimento

Documentação técnica pra quem for mexer no código. Quem só quer usar o app não precisa de nada disso — veja o [README](README.md).

## Rodando do código-fonte

- `venv/` com as dependências de `requirements.txt` instaladas.
- `playwright install chromium` (fallback caso a máquina não tenha Chrome nem Edge).
- `.env` na raiz do projeto (variáveis descritas abaixo).

```
venv\Scripts\activate
python app.py
```

`start.bat` faz a mesma coisa mas com o terminal visível (útil pra ver logs/erros).

Rodando do código-fonte, `.env`, sessão salva e log ficam na própria pasta do projeto. Rodando o `.exe` empacotado, ficam em `%LOCALAPPDATA%\QuaseNadaVoz`, sem depender de onde o `.exe` está — isso é resolvido sozinho por `paths.py`.

## Configurações (`.env`)

Editável direto ou pelo painel de configurações (recomendado):

- `OPENAI_EMAIL` / `OPENAI_PASSWORD` — obrigatórios, login da conta ChatGPT (login direto por senha, não Google/Microsoft).
- `OAI_DEVICE_ID` — opcional, tem um valor padrão.
- `HOTKEY` — código virtual da tecla (padrão `120` = F9). O painel escreve esse valor sozinho quando você captura uma tecla nova.
- `AUDIO_DEVICE` — nome do microfone escolhido no painel; vazio = padrão do sistema.
- `BROWSER_CHANNEL` — navegador usado no login automático: vazio (automático, tenta Chrome e depois Edge), `chrome` ou `msedge`.

## Login automático — como funciona por baixo dos panos

1. `auth.py` abre uma janela do Chrome ou Edge (via Playwright), preenche o login sozinho e extrai a sessão.
2. A sessão fica salva localmente. Enquanto for válida, o token de acesso é renovado via requisição HTTP simples — sem abrir navegador.
3. Quando o token expira (~1h), renova sozinho a partir da sessão salva.
4. Quando a própria sessão expira de vez (semanas), refaz o login sozinho com o email/senha salvos.

Se aparecer captcha ou verificação extra que a automação não sabe resolver, a janela fica aberta por até 3 minutos esperando o login manual — o app segue sozinho a partir daí. Se travar, um screenshot é salvo em `login_debug.png`.

Detalhes pra reduzir bloqueio por automação: usa o navegador de verdade instalado (não um Chromium de teste), digita com delay simulando digitação humana.

Isso usa os endpoints internos do site da OpenAI (não é API oficial) — pode violar os termos de uso deles e pode quebrar quando a OpenAI mudar o layout do login.

## Gerar o `.exe`

```
python build.py         ->  dist/QuaseNadaVoz.exe     (o app de verdade)
python build.py --dev   ->  dist/QuaseNadaVozDev.exe  (build de testes)
```

Gera em `dist/` (não vai pro git — `dist/` está no `.gitignore`; distribuição é anexando o arquivo numa Release do GitHub, não commitando ele).

### Canal dev x prod

O Dev existe pra testar tudo antes de commitar e lançar, e roda **ao mesmo tempo** que o app normal sem se atrapalharem: nome, `APP_ID`, ícone (turquesa em vez de verde, com uma ferramenta no cachorro), pasta de dados, trava de instância única e chave de "iniciar com o Windows" são todos separados.

O canal vai gravado dentro do `.exe` num `channel.txt`, que `paths.py` lê na subida; rodando pelo código-fonte dá pra forçar com `QNV_CHANNEL=dev` (aí os dados ficam em `.dev-data/`, fora do git). O Dev também **nunca** olha as Releases do GitHub — baixaria o app normal por cima dele.

Um `.exe` já rodando não pode ser sobrescrito, mas pode ser renomeado: pra trocar o Dev sem fechar o que está aberto, gere em outra pasta, renomeie o atual pra `.old-<timestamp>` e mova o novo pro lugar.

## Publicar uma atualização

Pra quem já tem o app instalado receber o aviso de atualização sozinho:

1. Bump em `version.py` (`APP_VERSION`).
2. Gere o novo `.exe` (comando acima).
3. Publique uma Release no GitHub com tag `vX.Y.Z` (maior que a anterior) e o `.exe` como anexo (asset).

O app confere sozinho (alguns segundos depois de abrir, só rodando como `.exe`) se existe uma versão mais nova nas Releases do GitHub. Se tiver, mostra um aviso; aceitando, baixa, substitui o `.exe` atual e reabre sozinho.

### Como a troca do `.exe` acontece

Não dá pra sobrescrever um `.exe` em execução, mas dá pra **renomear**: o atual vira `.old-<timestamp>`, o baixado assume o nome original e é aberto com `--after-update=<versão antiga>`. A versão nova espera (até 30s) a antiga soltar a trava de instância única, apaga a sobra `.old` e avisa na tela de qual versão pra qual veio. Se qualquer passo falhar, desfaz tudo e o app continua como estava.

> O `.exe` novo **tem** que subir com o ambiente limpo: `PYINSTALLER_RESET_ENVIRONMENT=1` e sem nenhuma variável `_PYI_*` herdada. Herdando, ele se acha um subprocesso do app antigo e tenta rodar da pasta temporária dele — que é apagada quando o antigo fecha. Resultado: o app fechava e não voltava nada, sem erro no log. Esse era *o* bug da atualização.

Pra testar o fluxo inteiro sem publicar nada, o Dev tem "Testar atualização (dev)" na bandeja: ele copia o próprio `.exe` e escreve um `update_feed.json` na pasta de dados fingindo que saiu versão nova.

## Login: como ele sabe que você entrou

O sinal de "logou" é **uma só coisa**: `fetch('/api/auth/session')` dentro da própria página devolver um `accessToken`. Perguntado de meio em meio segundo, desde o primeiro instante (deslogado o endpoint responde `{}`, então dá pra perguntar sempre).

O que **não** serve, e já foi usado aqui:

| Jeito antigo | Problema | Medido |
|---|---|---|
| `goto(wait_until="networkidle")` | o chatgpt.com quase nunca fica quieto | 2,6s x 0,5s do `domcontentloaded` |
| `wait_for_load_state("networkidle")` depois do login | idem, e era puro tempo parado | 6,6s x 0,1s perguntando direto |
| adivinhar pela URL (saiu de `/auth` = logou) | com perfil salvo o redirect vem **depois** do `domcontentloaded`; procurar o campo de email ali esperava 20s por uma tela que nunca vinha | 23,6s x 3,0s |

Hoje o caminho "já estava logado" leva ~3s do zero até a janela fechar.

### Os seletores do formulário mudam

Em novembro/2026 o campo de email deixou de ser `#email` e virou `input[name=username]` — o preenchimento automático quebrou **silenciosamente**: estourava na primeira linha, caía num `except` que só fazia `print` (num app `--windowed` ninguém vê) e o app ficava 180s esperando o usuário fazer algo que ele não sabia que tinha que fazer.

Por isso cada campo é procurado por uma **lista de candidatos** (`SELETORES_EMAIL`, `SELETORES_SENHA`, `SELETORES_CODIGO`...) e nada disso é fatal: não achou a tela, o aviso na janela orienta e o usuário termina na mão.

### O aviso dentro da janela

`BANNER_SCRIPT` é injetado por `add_init_script` (roda de novo a cada navegação) e desenha uma pílula fixa no topo, sem capturar clique. A cada volta do laço o texto é reescrito a partir do que está na tela (`_mensagem_da_tela`): campo de código → "a OpenAI mandou um código no seu email"; campo de senha → "digite sua senha"; nada reconhecido → "entrando...". O campo da vez também recebe foco, uma vez por tela (refocar a cada meio segundo roubaria o cursor no meio da digitação).

Essa parte não é enfeite: **essa conta pede código por email depois da senha**, então o login nunca termina 100% sozinho — alguém tem que digitar o código, e precisa saber disso.

### Fechar a janela na mão

Vale como "terminei": `JanelaFechada` é levantada e a sessão é relida do perfil salvo. Esse retry **tem que ser com janela** — sem janela o Cloudflare responde **403 "Um momento…"** e a sessão nunca aparece (medido).

## Sessão morta que se passava por viva

`/api/auth/session` responde `200` mesmo com a sessão já incapaz de renovar o token. Nesse estado ele manda:

- `expires` — validade do **cookie da sessão**, meses à frente (numa conta real: `2027-02-03`);
- `accessToken` — o último token emitido, **já vencido** (`exp` de `2026-09-15`, 51 dias antes);
- `error: "RefreshAccessTokenError"`.

O app olhava só "veio um accessToken?" e concluía *sessão ativa*. Resultado: bolinha normal por semanas, e o problema só aparecia na hora de ditar (401), com o navegador abrindo de surpresa no meio do trabalho.

Agora `_sessao_morreu()` reprova a resposta se tiver `error` ou se o `exp` **de dentro do JWT** já passou (`_token_expirado`, com 60s de margem) — e o mesmo vale pro token em cache, senão um token morto ficaria guardado até o `expires` do cookie, meses depois. Token que não dá pra decodificar conta como válido: na dúvida tenta, quem derruba é o 401.

## Trava de sessão

`session.py` confere a conta ao subir e a cada 10 minutos, e `auth.check_session()` responde `ok` / `expired` / `no_credentials` / `offline` **sem nunca abrir navegador**. Enquanto não estiver `ok`, a bolinha fica vermelha e o ditado é recusado antes de gravar (`_start_recording` devolve `False`, e o `hotkey.py` respeita isso em vez de achar que começou a gravar).

Sem essa trava o caminho era: grava, manda pra API, toma 401, tenta relogar e **abre um navegador do nada** no meio do trabalho — que era o que acontecia com sessão vencida.

O e-mail associado à sessão fica em `session_meta.json` (fora do git). Trocar de conta no painel apaga o `.browser_profile` e os cookies; reabrir o painel com a mesma conta não apaga nada.

## Gravação: um stream de microfone por ditado

`recorder.py` abre um stream novo a cada gravação e fecha no fim. Antes o stream ficava aberto desde que o app subia — depois de dias rodando (suspensão do USB do headset, queda do acesso remoto) ele continuava entregando áudio com nível plausível, mas corrompido: a API recebia e devolvia vazio ou lixo, sem erro nenhum no log. Abrir leva ~80ms, menos do que alguém demora pra começar a falar.

`start()` é chamado de dentro do hook global de teclado, e o Windows remove o hook em silêncio se ele demorar pra responder — por isso a abertura do microfone roda numa thread à parte. Cada gravação tem um número de sessão, pra um stream que ainda está abrindo/fechando de uma gravação anterior não misturar áudio na atual.

> Pico 32767 no log (áudio batendo no teto) **não** é sinal de problema por si só: esse headset satura assim há semanas e transcreve normal. Pra separar "a API mudou" de "o áudio chegou estragado", mande uma fala sintética (TTS do Windows) direto pro endpoint.

## Ditados guardados (sem conta conectada)

`pending.py`. Antes, com a sessão bloqueada, o ditado era **recusado no `_start_recording`** — a pessoa falava, não era gravada nada, e tinha que repetir tudo depois de entrar na conta. Agora grava sempre; quem decide o destino é o `_stop_recording`:

- sessão ok → fluxo normal (transcreve e cola);
- sessão bloqueada → o WAV vai pra `ditados_guardados/` na pasta de dados.

Também cai ali o áudio de uma transcrição que volta `auth_error` — a sessão vencendo no meio é justamente o caso em que o áudio sumia.

Quando o `SessionMonitor` passa pra `ok`, `_process_pending()` transcreve os guardados do mais antigo pro mais novo, com `transcribe_and_paste(..., paste=False)`. **Não cola**: o texto é de um minuto atrás e o cursor já está em outro lugar. Ele entra no histórico e aparece no balãozinho (`not_pasted`), que já tem Copiar e "Ver no histórico" — o mesmo componente do caso "nenhum campo de texto em foco".

Detalhes que importam:

- **Máximo 3** (`MAX_ITEMS`), descartando os mais antigos: é rede de segurança do que acabou de ser dito, não arquivo morto.
- `_process_pending` tem trava (`_processing_pending`): a sessão é rechecada a cada 10 minutos e emitiria `ok` de novo no meio do processamento.
- Se a conta cair de novo no meio da fila, o laço **para** e o que sobrou continua guardado.
- Gravar com a sessão bloqueada dispara um `session.check()`: se a conta voltar durante a fala, o `_stop_recording` já transcreve direto em vez de guardar (testado — acontece de verdade).

## Limite de gravação

`MAX_RECORDING_MS` (10 min) em `app.py`. Um toque rápido trava a gravação ligada, então dá pra esquecer ligada ou apertar sem querer e capturar por horas.

O timer chama `hotkey.stop_if_recording()`, **não** o `_stop_recording` direto: o listener precisa sair do modo travado junto, senão o próximo toque na tecla seria lido como "parar" e não começaria nada.

## Histórico de transcrições

`history.py` guarda as últimas `MAX_ITEMS` (5) transcrições em `history.json` (no mesmo diretório de dados do `.env`/log). A gravação acontece em `transcriber.py` **antes** da colagem, de propósito: se a colagem cair na janela errada ou falhar, o texto ainda dá pra recuperar pela aba Histórico do painel. Cada entrada nova empurra a mais antiga pra fora, então o arquivo não cresce. Erro de leitura/escrita nunca propaga — histórico quebrado vira lista vazia, pra não atrapalhar a transcrição em si.

Assim que a transcrição entra no histórico, `transcriber.py` avisa o app (`on_saved`) e o painel aberto atualiza na hora. O timer de 1,5s do painel fica só como rede de segurança.

## Detecção de campo de texto em foco

Antes de colar, `focus.py` responde `yes`, `no` ou `unknown` — e **só `no` deixa de colar** (mostra o balão de `notice.py` com Copiar / Ver no histórico). Errar pro lado do `no` num campo de texto de verdade quebraria o uso principal, então na dúvida cola:

- `no`: nada em foco, área de trabalho/barra de tarefas, cliente de acesso remoto (mstsc, RustDesk, AnyDesk, TeamViewer...), ou UI Automation dizendo que o foco é um tipo claramente não-texto (lista, botão, aba, menu, árvore).
- `yes`: terminal, janela com caret do Win32, ou elemento UIA do tipo Edit/Document ou com TextPattern.
- `unknown`: todo o resto. De propósito: Pane/Window/Custom (apps Java como o PyCharm aparecem como um bloco só), células de planilha (Excel aceita colar).

Pegadinhas que custaram caro descobrir:
- **Chrome/Electron** (VS Code, WhatsApp, Discord) só montam a árvore de acessibilidade depois da primeira consulta — até lá devolvem um painel genérico **sem foco de teclado**. Por isso: elemento sem `HasKeyboardFocus` é `unknown`, e `focus.warm_up()` consulta uma vez quando a gravação começa, pra checagem do fim já vir certa.
- **"Tem valor editável" não é campo de texto**: item de arquivo no Explorer declara ValuePattern editável (é o renomear).
- **COM**: o `comtypes` inicializa o COM na thread do primeiro import. `sys.coinit_flags` só é definido ali, em thread de fundo — nunca na thread do Qt.

A UIA roda numa thread com timeout de 1,5s (app travado do outro lado não segura a transcrição). Funciona empacotado no `.exe` (testado).

## "Iniciar com o Windows"

O checkbox no painel escreve/remove um valor em `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (`autostart.py`) — não precisa de admin, não usa atalho na pasta Startup.

O valor guarda o caminho do `.exe` de onde a opção foi ligada. Por isso `installer.install()` reescreve esse valor apontando pro `.exe` instalado: senão o Windows continuaria abrindo a cópia solta de onde você rodou — que não é o programa que está na lista.

## Instalação (lista de programas do Windows)

`installer.py`. É instalação **por usuário**: copia o `.exe` pra `%LOCALAPPDATA%\Programs\<APP_ID>` e registra em `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\<APP_ID>` (`DisplayName`, `DisplayVersion`, `Publisher`, `DisplayIcon`, `UninstallString`, `EstimatedSize`, `NoModify`/`NoRepair`). Sem admin, sem MSI, sem Inno Setup — e, justamente por ser HKCU, não afeta os outros usuários da máquina.

Como o Dev tem `APP_ID` próprio (`paths.py`), ele aparece como outro programa na lista e desinstala separado, sem encostar no app de verdade.

Caminhos de entrada (`app.py`):

| Comando | O que faz |
|---|---|
| (nenhum) | primeira vez rodando solto, oferece instalar; recusou, grava `INSTALL_DECLINED` e não pergunta mais |
| `--install [--quiet]` | instala e passa a bola pro `.exe` instalado |
| `--uninstall [--quiet]` | o que a lista de programas do Windows chama (`UninstallString`) |

Três detalhes que não são óbvios:

- **O `.exe` não consegue se apagar rodando.** A pasta da instalação é removida por um `.bat` solto no `%TEMP%` que tenta `rmdir` em loop até o processo morrer, e no fim apaga a si mesmo (`_schedule_self_delete`).
- **Desinstalar com o app aberto pede pra ele fechar direito**, sinalizando um evento nomeado do Windows (`QUIT_EVENT_NAME`) que o app espera numa thread (`_watch_quit_request`). `taskkill /F` é só o plano B: matando o processo, a pasta temporária do PyInstaller (centenas de MB) ficaria órfã no `%TEMP%`.
- **Não dá pra matar por nome de imagem.** No `.exe` onefile, o bootloader do PyInstaller é um processo *pai* com o mesmo nome do app — o `taskkill /IM` derrubaria o nosso também, no meio do desinstalar. Por isso `_instance_pids()` monta a árvore de processos (Toolhelp32) e exclui a própria linhagem.

## Sempre no topo

A bolinha e o aviso preso nela (`overlay.py`, `notice.py`) pedem o "sempre no topo" ao Qt (`WindowStaysOnTopHint`), e `topmost.reassert()` reafirma a cada 3s (`TOPMOST_REASSERT_MS`) e toda vez que qualquer janela vem pro primeiro plano (gancho `SetWinEventHook` em `overlay.py`).

Até a 1.5.0 essa reafirmação **falhava sempre**: o `SetWindowPos` era chamado pelo `ctypes.windll` cru, sem `argtypes`, e o ctypes passava o `HWND_TOPMOST` (-1) como int de 32 bits num parâmetro de 64. O Windows recebia um handle que não existe e devolvia erro 1400 — e ninguém olhava o retorno. A bolinha só ficava no topo pelo pedido inicial do Qt.

Quando alguma coisa tira ela da faixa do topo, ela continua marcada como topmost mas fica no meio das janelas comuns (visto em 02/12: debaixo do VS Code, Chrome, Parsec e WhatsApp). Não está claro o que dispara isso — as barras do próprio Explorer foram pro mesmo lugar junto, então é coisa do sistema; troca de tela pelo Parsec é o suspeito. E o `Win+D` traz a área de trabalho pra frente das janelas comuns: cobria a bolinha, e parecia que o app tinha fechado.

`topmost.reassert()`:

- chama `SetWindowPos` com os tipos declarados;
- confere se tem janela comum, visível e não escondida pelo DWM (*cloaked*) acima dela (`buried_under`); se continuar enterrada depois do `HWND_TOPMOST`, tira da faixa (`HWND_NOTOPMOST`) e põe de volta;
- devolve o que estava por cima e o erro, pro `overlay.py` registrar no log ("Bolinha foi parar debaixo de outra janela (…)" / "Bolinha de volta ao topo"; erro do Windows só uma vez por mensagem).

**Regra pra qualquer chamada nova à API do Windows:** declare `argtypes` e `restype`. Sem isso, `HWND`, ponteiros e handles especiais negativos chegam truncados, e a falha é silenciosa.

## Janelas que não minimizam

A bolinha e o aviso preso nela também usam o `NoMinimizeMixin` (`nominimize.py`). Elas não têm botão de minimizar, não aparecem na barra de tarefas e o app não tem pra onde "voltar" se sumirem — mas o "minimizar tudo" não faz essa distinção.

Os dois caminhos do Windows são tratados:

- `WM_SYSCOMMAND`/`SC_MINIMIZE` (menu da janela, atalhos): engolido no `nativeEvent`, nem começa a minimizar.
- `ShowWindow(SW_MINIMIZE)` direto: não dá pra vetar — chega como `WM_SIZE`/`SIZE_MINIMIZED` com o estrago feito, e aí desfaz no próximo giro do loop de eventos (desfazer dentro do próprio handler não funciona: o Windows ainda está no meio da troca de estado).

Volta sempre com `SW_SHOWNOACTIVATE`, nunca `SW_RESTORE`/`show()`: restaurar normal roubaria o foco de onde você está digitando.

Esse mixin nasceu achando que o `Win+D` minimizava a bolinha. No teste de 02/12 o `Win+D` não mandou mensagem nenhuma de minimizar pra ela — o sumiço era ela fora da faixa do topo (seção acima). O mixin fica como defesa pro "minimizar tudo".

## Observações técnicas

- Usa o endpoint interno `chatgpt.com/backend-api/transcribe` (não oficial/documentado) — pode mudar ou parar de funcionar sem aviso.
- Interface feita com PySide6 (Qt oficial pra Python, licença LGPL — de graça mesmo em uso comercial/fechado), tema escuro customizado (`theme.py`).
- O ícone (`assets/icon.ico`) é a logo em `assets/logo.png`, colocada sobre um fundo turquesa (`#14B8A6`) com cantos arredondados. A bolinha flutuante usa `assets/dog.png` (só o cachorro, sem o círculo) pra ficar nítida em qualquer tamanho.
- O painel não tem botão Salvar: cada campo grava sozinho ao mudar ou ao perder o foco (`settings_dialog.py`). Enquanto o campo do atalho espera uma tecla, o hook global fica `paused` — senão apertar a tecla que já estava valendo começava a gravar em vez de ser capturada — e só volta quando a tecla é solta.
- O passo a passo (`tour.py`) escurece o painel e recorta um buraco com o mesmo contorno arredondado do que está em foco; o recorte inclui a região do cartão, senão o próprio cartão sumia atrás do escurecido.
- Cada gravação fica registrada em `quase_nada_voz.log` (duração, pico do áudio, erro) — útil porque o app roda sem console.
- O microfone padrão do Windows é usado para gravação; troque o dispositivo padrão do sistema, ou escolha outro direto no painel de configurações.
