# Sessões e pacotes

## Como a área de trabalho é escolhida

`desktop.py` compara dois registros e usa o mais recente:

1. o que o WDM guarda por conta em `/var/lib/wdm/sessions/<conta>`;
2. a última linha de início de sessão no journal da pessoa, lida com uma única
   consulta, limitada a 5 segundos, antes de existir janela.

As duas sessões do Big WindowMaker iniciam a mesma unidade. O registro do WDM as
separa; sem ele, vale o registro do `wlmaker`, que cada login Wayland regrava.

| Situação | Resposta |
|---|---|
| Último login no X11 ou no Wayland | A sessão certa, confirmada |
| Primeiro login, journal limpo ou indisponível, uma área instalada | Essa área, confirmada |
| Mesma situação, duas ou mais instaladas | A primeira, marcada "(não confirmada)"; antes de qualquer reparo a pessoa escolhe |
| Sessão registrada já removida | Tratada como não registrada |
| Aberto dentro de uma sessão comum | A sessão em uso |

A pessoa pode trocar o alvo a qualquer momento no botão da barra de título.

## A sessão de recuperação

- Para o Big WindowMaker o compositor é o labwc, desenhado pelo processador
  (`WLR_RENDERER=pixman`, `GSK_RENDERER=cairo`), com configuração própria em
  `/usr/share/big-recovery/labwc`. O `wmaker` e o `wlmaker` podem ser o que está
  quebrado, por isso não participam.
- O teclado é o configurado na edição.
- O barramento D-Bus recebe as variáveis da sessão, e o agente do
  `polkit-gnome` pede a senha.
- As alterações vão para as configurações da pessoa; o compositor segue com as
  limpas.
- Ao sair, a tela de login volta e a próxima sessão é a do alvo.

O WDM 1.28-19 ou mais novo não guarda a sessão "System Recovery" como a última
usada, e o login seguinte volta sozinho ao Big WindowMaker. Um WDM anterior a
guarda: a detecção usa o journal, e a pessoa escolhe a sessão na tela de login.

## Reparos por sessão

| Reparo | X11 | Wayland |
|---|---|---|
| Tela | perfis `x11` de `~/.config/big-wm/display-resolution/profiles.json`, `~/.config/big-wm/monitors`, `~/.screenlayout` | perfis `wayland` do mesmo arquivo, `~/.config/wlmaker/OutputState.plist` |
| Dock, Clip, gavetas e áreas | `WMState` | `State.plist` |
| Menu | `WMRootMenu` | `RootMenu.plist` |
| Preferências e atalhos | `WindowMaker`, `WMGLOBAL` | `Config.plist` |
| Regras de janelas | `WMWindowAttributes` | não se aplica |

O perfil da outra sessão fica intacto. O reparo guarda uma cópia em
`~/.local/state/big-recovery/backups`, e a mesma página oferece
devolver cada uma. Os padrões da
edição são refeitos no login seguinte pelo `big-wm-firstrun`.

## Ferramentas e quem as fornece

| Ferramenta | Comando, em ordem | Pacote | Garantia |
|---|---|---|---|
| Rede | `big-wm-terminal -- nmtui connect`; `nm-connection-editor` | `big-wm-session` + `networkmanager`; `nm-connection-editor` | edição; opcional |
| Meus arquivos | `big-wm-open files`; `big-wm-fileviewer` | `big-wm-session` + `big-wm-fileviewer` | edição |
| Terminal | `big-wm-terminal`; `ashyterm`; `xterm` | `big-wm-session` + terminal | edição |
| Preferências do Window Maker | `WPrefs` | `windowmaker` | edição |
| Programas | `pamac-manager` | `pamac-gtk` | opcional |
| Drivers | `big-driver-manager` | `biglinux-driver-manager` | opcional |
| Informações do computador | `big-hardware-info` | `big-hardware-info` | dependência |
| Configurações de um programa | `biglinux-config` | `biglinux-config` | dependência |
| Leitor de tela | `orca --replace` | `orca` | opcional |
| Liberar espaço, Pontos de restauração | `big-free-space-gtk`, `big-btrfs-snapshot-gtk` | `big-recovery` | o próprio pacote |

Os opcionais não são obrigatórios porque a recuperação precisa instalar em um
perfil mínimo. Um que falte continua com o botão e oferece a instalação.

## Instalação assistida

1. O pacote, os que vêm junto, os repositórios e o tamanho são mostrados antes.
2. Ela não começa com outro gerenciador ativo, atualização interrompida, disco
   cheio, sem rede ou com atualizações pendentes. O último caso evita uma
   atualização parcial e oferece atualizar o sistema.
3. A pessoa confirma e dá a senha. O `root-helper` aceita só os pacotes da tabela
   acima e chama o pacman sem atualizar a lista sozinha.
4. A verificação e a mensagem não dependem do programa ausente.
