# Matriz de ações

Cada ponto de entrada da Recovery, das telas às janelas companheiras, testado no
Big WindowMaker em máquina virtual, parte com a versão final e parte com
anteriores. As evidências (E1 a E23) e a versão de cada uma estão em
[05-testes-e-evidencias.md](05-testes-e-evidencias.md); os números de causa são os de [01-diagnostico.md](01-diagnostico.md).

“X11” e “Wayland” são a área de trabalho em reparo. A tela de recuperação roda
sempre no `labwc`. “Funcionava” quer dizer que o clique já cumpria o que prometia
no pacote antigo.

## Totais

| Ambiente | Aprovadas | Reprovadas | Bloqueadas | Não testadas | Não se aplicam | Linhas |
|---|---|---|---|---|---|---|
| X11 | 91 | 0 | 0 | 0 | 1 | 92 |
| Wayland | 90 | 0 | 0 | 0 | 2 | 92 |

“Preferências do Window Maker” depende do pacote `labwc 0.20.3-2.1`, do repositório
`packages`: com ele abriu em 40 de 40 tentativas; com o `labwc` da distribuição, em
15 de 20 (causa 14 em [01-diagnostico.md](01-diagnostico.md)).

O que ficou fora da matriz (computador físico, outras áreas de trabalho) está em
[05-testes-e-evidencias.md](05-testes-e-evidencias.md).

## Barra de título

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Voltar | [`title_bar`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta à página anterior | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Área de trabalho a reparar | [`target_chosen`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Troca o alvo dos reparos e das ferramentas | interno | `big-recovery` | nenhum | não listava o Big WindowMaker; escolhia KDE | causa 1 | E16 | aprovada | aprovada |
| Verificar novamente | [`refresh`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Refaz as quatro verificações | interno | `big-recovery` | nenhum | respostas de rodadas diferentes podiam se misturar | causa 10 | E1, E2, E17 | aprovada | aprovada |

## Início: diagnóstico

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Liberar espaço (disco cheio) | [`check_problem`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre Liberar espaço | `big-free-space-gtk` | `big-recovery` | menos de 3 GiB ou de 5% livres | não havia | funcionava | E2 | aprovada | aprovada |
| Conectar (sem rede) | [`check_problem`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre as redes ao alcance | `big-wm-terminal -- nmtui connect` | `big-wm-session`, `networkmanager` | sem conexão | abria um módulo do KDE que não existe | causa 2 | E2 | aprovada | aprovada |
| Continuar a atualização | [`update_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a página da atualização | interno | `big-recovery` | transação ou trava interrompida | não havia | funcionava | E2, E8 | aprovada | aprovada |
| Verificar novamente (outro gerenciador ativo) | [`refresh`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Verifica outra vez | interno | `big-recovery` | pacman ou Pamac trabalhando | uma trava antiga era lida como outro programa ativo | causa 11 | E2 | aprovada | aprovada |
| Verificar novamente (verificação que falhou) | [`check_done`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Mostra o motivo e verifica outra vez | interno | `big-recovery` | uma verificação dá erro | não havia | funcionava | E2, E17 | aprovada | aprovada |
| Ver opções (placa de vídeo) | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a página da placa | interno | `big-recovery` | imagem sem o driver da placa | não havia | funcionava | E2 | aprovada | aprovada |

## Início: o que está acontecendo?

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Problema na tela | [`screen_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre os reparos da tela | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Problema na área de trabalho | [`desktop_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre os reparos; com alvo não confirmado, pergunta antes | interno | `big-recovery` | nenhum | não oferecia nada do Big WindowMaker | causa 4 | E1, E4, E16 | aprovada | aprovada |
| Voltar a um dia anterior | [`restore_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a página dos pontos | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Pedir ajuda | [`help_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a ajuda, com códigos para o celular | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |

## Início: ferramentas

O pré-requisito é o pacote. Quando ele falta, o botão continua na tela e abre a instalação assistida.

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Meus arquivos | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a pasta pessoal | `big-wm-open files`; `big-wm-fileviewer` | `big-wm-session`, `big-wm-fileviewer` | nenhum | “não instalado” | causa 1 | E1, E7 (instalação, com o `thunar` de antes), E11 | aprovada | aprovada |
| Liberar espaço | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre Liberar espaço | `big-free-space-gtk` | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Programas | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o Pamac | `pamac-manager` | `pamac-gtk` (opcional) | nenhum | abria atrás da tela de recuperação | causa 7 | E1, E7 | aprovada | aprovada |
| Drivers | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o Big Driver Manager | `big-driver-manager` | `biglinux-driver-manager` (opcional) | nenhum | abria atrás da tela de recuperação | causa 7 | E1 | aprovada | aprovada |
| Informações do computador | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o Big Hardware Info | `big-hardware-info` | `big-hardware-info` | nenhum | “não instalado” em perfil sem o pacote | causa 6 | E1 | aprovada | aprovada |
| Preferências do Window Maker | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre as preferências | `WPrefs` | `windowmaker` | nenhum | “Central de controle: não instalado”; depois, janela que às vezes não aparecia | causas 1 e 14 | E1, E18 | aprovada | aprovada |
| Terminal | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre um terminal | `big-wm-terminal`; `ashyterm`; `xterm` | `big-wm-session`, `ashyterm` | nenhum | “não instalado” | causa 1 | E1 | aprovada | aprovada |
| Leitor de tela | [`toggle_screen_reader`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Liga ou desliga o leitor | `orca --replace` | `orca` (opcional) | nenhum | sem o Orca, só um aviso que sumia | causa 9 | E14 | aprovada | aprovada |

## Ferramenta que falta ou falha

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Instalar… | [`explain_missing`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Mostra pacotes, repositórios e tamanho antes de instalar | `pacman -S --print PACOTE` | `pacman` | programa ausente | só avisava que faltava | causa 9 | E7 | aprovada | aprovada |
| Verificar novamente | [`explain_missing`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Procura o programa outra vez | interno | `big-recovery` | programa ausente | não havia | causa 9 | E11 | aprovada | aprovada |
| Abrir outro programa | [`explain_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Usa o próximo da lista | o seguinte da ferramenta | `big-recovery` | há alternativa instalada | não havia | causa 9 | E11 | aprovada | aprovada |
| Tentar de novo | [`explain_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o mesmo programa | interno | `big-recovery` | o programa falhou | não havia | causa 9 | E11 | aprovada | aprovada |
| Fechar | [`explain_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Fecha o aviso | interno | `big-recovery` | nenhum | não havia | funcionava | E11 | aprovada | aprovada |
| Instalar | [`prepare_install`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Baixa e instala com senha; depois oferece Abrir | `pkexec /usr/lib/big-recovery/root-helper install-package PACOTE` | `pacman`, `polkit` | rede, espaço, nenhum outro gerenciador, sistema atualizado | não havia | causa 9 | E7 | aprovada | aprovada |
| Atualizar o sistema | [`prepare_install`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Oferece atualizar antes, sem atualização parcial | `pkexec /usr/lib/big-recovery/root-helper finish-update` | `pacman` | há atualizações pendentes | não havia | causa 9 | E7 | aprovada | aprovada |
| Verificar novamente (bloqueada) | [`prepare_install`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Refaz a conferência | interno | `big-recovery` | instalação bloqueada | não havia | causa 9 | E7 | aprovada | aprovada |
| Ver opções (nenhuma janela) | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Explica e oferece tentar de novo | interno | `big-recovery` | 15 segundos sem janela | clique sem efeito nem aviso | causa 9 | E11 | aprovada | aprovada |

## Atualização interrompida

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Concluir atualização | [`finish_update`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Confere trava, espaço e rede; baixa e instala | `pkexec /usr/lib/big-recovery/root-helper finish-update`, em unidade própria do systemd | `pacman`, `polkit` | rede e espaço | prosseguia com outro gerenciador aberto | causa 11 | E8 | aprovada | aprovada |
| Liberar espaço / Conectar | [`finish_update`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Leva ao que falta | `big-free-space-gtk` ou a rede | `big-recovery` | disco cheio ou sem rede | não havia | funcionava | E8 | aprovada | aprovada |
| Tentar de novo | [`show_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Repete a ação depois da falha | interno | `big-recovery` | a ação falhou | não havia | funcionava | E8 | aprovada | aprovada |
| Pedir ajuda | [`show_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a ajuda | interno | `big-recovery` | a ação falhou | não havia | funcionava | E8 | aprovada | aprovada |
| Voltar ao início | [`show_result`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta à página inicial | interno | `big-recovery` | nenhum | não havia | funcionava | E8 | aprovada | aprovada |
| Reiniciar agora | [`restart_after`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Reinicia; pergunta se há programas abertos | `login1.Manager.Reboot` | `systemd` | nenhum | não havia | funcionava | E9, E13 | aprovada | aprovada |

## Placa de vídeo e próximo início

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Ver opções: A tela fica preta | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre a página da placa | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Abrir: Instalar de novo o programa da placa de vídeo | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o gerenciador de drivers na página de vídeo | `big-driver-manager --page video` | `biglinux-driver-manager` (opcional) | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Preparar: Iniciar uma vez sem a placa de vídeo | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Vale só para o próximo início; sem uma entrada assim no menu, acrescenta uma a `/boot/grub/custom.cfg` | `pkexec /usr/lib/big-recovery/root-helper next-boot-safe-graphics` | `grub` | GRUB fora de LVM, RAID e Btrfs sem bloco próprio; sistema instalado | em LVM, RAID e Btrfs sem bloco próprio podia valer para todos os inícios | causa 13 | E9, E17 | aprovada | aprovada |
| Escolher: Iniciar com uma versão anterior do sistema | [`kernel_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Lista os núcleos instalados | interno | `big-recovery` | dois núcleos instalados | não havia | funcionava | E9 | aprovada | aprovada |
| Usar | [`kernel_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | O próximo início usa o núcleo escolhido | `pkexec /usr/lib/big-recovery/root-helper next-boot-kernel VERSÃO` | `grub` | GRUB fora de LVM, RAID e Btrfs sem bloco próprio | a mesma da linha anterior | causa 13 | E9, E17 | aprovada | aprovada |
| Voltar a um dia anterior (só um núcleo) | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Leva aos pontos de restauração | interno | `big-recovery` | um núcleo instalado | não havia | funcionava | E11 | aprovada | aprovada |

## Tamanho e posição da tela

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Ver opções: Grande ou pequena demais, virada ou com zoom | [`display_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o reparo da tela | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Voltar ao recomendado | [`display_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Remove resolução, escala, rotação e zoom salvos; guarda cópia | arquivos da pessoa, por sessão | `big-recovery` | há ajuste salvo | nada mudava | causa 3 | E3 | aprovada | aprovada |
| Desfazer | [`undo_choice`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Devolve a cópia escolhida; há uma linha para cada cópia guardada | arquivos da pessoa | `big-recovery` | há cópia | não havia | causa 3 | E3 | aprovada | aprovada |

## Área de trabalho

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Dock, Clip, gavetas e áreas de trabalho | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta ao original no próximo login | `WMState` ou `State.plist` | `big-recovery` | sessão de recuperação | não havia | causa 4 | E4 | aprovada | aprovada |
| Menu da área de trabalho | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta ao original no próximo login | `WMRootMenu` ou `RootMenu.plist` | `big-recovery` | sessão de recuperação | não havia | causa 4 | E4 | aprovada | aprovada |
| Preferências e atalhos do teclado | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta ao original no próximo login | `WindowMaker`, `WMGLOBAL` ou `Config.plist` | `big-recovery` | sessão de recuperação | não havia | causa 4 | E4 | aprovada | aprovada |
| Regras das janelas e seus ícones | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta ao original no próximo login | `WMWindowAttributes` | `big-recovery` | sessão de recuperação; o `wlmaker` não tem esse arquivo | não havia | causa 4 | E4 | aprovada | não se aplica |
| Restaurar | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Aplica as partes marcadas e guarda cópia | `big-wm-firstrun` refaz os padrões no login | `big-wm-session` | uma parte marcada | não havia | causa 4 | E4 | aprovada | aprovada |
| Desfazer | [`undo_choice`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Devolve a cópia escolhida; há uma linha para cada cópia guardada | arquivos da pessoa | `big-recovery` | há cópia | não havia | causa 4 | E4, E22 | aprovada | aprovada |
| Abrir: Restaurar as configurações de um programa | [`desktop_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o Restaurar Configurações | `biglinux-config` | `biglinux-config` | nenhum | “não instalado” | causa 5 | E1 | aprovada | aprovada |
| Escolher um layout | [`desktop_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre os layouts prontos | `big-theme-gui`, `big-gnome-center` | do KDE e do GNOME | alvo KDE ou GNOME | não se aplica | o Big WindowMaker não tem layouts prontos | E17 | não se aplica | não se aplica |

## Pedir ajuda

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Abrir no navegador: Fórum do BigLinux | [`help_card`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o fórum no navegador | `GtkUriLauncher` | navegador padrão | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Abrir no navegador: Grupo no Telegram | [`help_card`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o grupo no navegador | `GtkUriLauncher` | navegador padrão | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Criar o link do relatório | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Pergunta, envia e mostra endereço e código | `big-hardware-info --upload-report` | `big-hardware-info` | internet | falhava sem dizer por quê | causa 6 | E10 | aprovada | aprovada |
| Só mostrar | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre o relatório no navegador | `big-hardware-info --save-report ARQUIVO` | `big-hardware-info` | nenhum | “não instalado” em perfil sem o pacote | causa 6 | E1, E10 | aprovada | aprovada |
| Salvar o relatório em um arquivo | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Pergunta onde e grava | `big-hardware-info --save-report ARQUIVO` | `big-hardware-info` | nenhum | não havia | causa 6 | E1, E10 | aprovada | aprovada |
| Cancelar | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Encerra o envio e os processos dele | interno | `big-recovery` | relatório em andamento | não havia | causa 6 | E10 | aprovada | aprovada |

## Barra inferior

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Recuperação | [`go_home`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Volta ao início e traz a janela para a frente | interno | `big-recovery` | nenhum | a janela não voltava para a frente | causa 7 | E12 | aprovada | aprovada |
| Internet por cabo | [`dock`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Abre as redes | `big-wm-terminal -- nmtui connect` | `big-wm-session`, `networkmanager` | nenhum | abria um módulo do KDE que não existe | causa 2 | E1 | aprovada | aprovada |
| Rede Wi-Fi | [`dock`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Lista as redes, pede a senha e conecta | `big-wm-terminal -- nmtui connect` | `big-wm-session`, `networkmanager` | placa Wi-Fi | a mesma da linha anterior | causa 2 | E19 | aprovada | aprovada |
| Janelas abertas | [`windows_changed`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Mostra, minimiza e traz a janela | `wlr-foreign-toplevel` | `labwc` | nenhum | não havia | causa 7 | E12 | aprovada | aprovada |
| Voltar ao login | [`on_close_request`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Pergunta e volta à tela de login | interno | `big-recovery` | nenhum | saía sem perguntar | causa 8 | E13 | aprovada | aprovada |
| Fechar a Recuperação (dentro de uma sessão) | [`on_close_request`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Fecha a janela sem perguntar | interno | `big-recovery` | aberta na sessão comum | não havia | funcionava | E13 | aprovada | aprovada |
| Reiniciar | [`power`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Pergunta e reinicia | `login1.Manager.Reboot` | `systemd` | nenhum | não havia | funcionava | E13 | aprovada | aprovada |
| Desligar | [`power`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Pergunta e desliga | `login1.Manager.PowerOff` | `systemd` | nenhum | não havia | funcionava | E13 | aprovada | aprovada |
| Cancelar | [`confirm`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Fecha a pergunta; é a resposta em foco | interno | `big-recovery` | nenhum | não havia | funcionava | E1, E13 | aprovada | aprovada |

## Teclado

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| F6 e Esc | [`focus_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Vai à barra inferior e volta | interno | `big-recovery` | nenhum | não havia | funcionava | E12 | aprovada | aprovada |
| Alt+F4 na Recuperação | [`on_close_request`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Pergunta antes de sair | interno | `big-recovery` | nenhum | encerrava a sessão sem perguntar | causa 8 | E12 | aprovada | aprovada |
| Alt+Tab, Alt+F10, volume | [`panel_window`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Troca, minimiza e maximiza janelas; muda o volume | `labwc/rc.xml` | `labwc` | nenhum | não havia | causa 7 | E12 | aprovada | aprovada |

## Pontos de restauração

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Escolher um ponto de restauração | [`reload`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Abre a janela dos pontos | `big-btrfs-snapshot-gtk` | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Criar | [`create_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Cria um ponto com nome opcional | `pkexec big-btrfs-snapshot create` | `big-recovery` | raiz em Btrfs | não havia | funcionava | E5 | aprovada | aprovada |
| Restaurar | [`restore_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Mostra o que muda, restaura e oferece reiniciar | `pkexec big-btrfs-snapshot restore PONTO` | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Ver arquivos | [`browse`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Abre os arquivos do ponto, só leitura | `pkexec big-btrfs-snapshot browse PONTO` | `big-recovery`, `thunar` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Remover | [`delete_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Pergunta, remove e mostra o espaço | `pkexec big-btrfs-snapshot delete PONTO` | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Liberar espaço | [`free_space_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Escolhe quantos manter e remove o resto | `pkexec big-btrfs-snapshot delete PONTO…` | `big-recovery` | dois pontos ou mais | não havia | funcionava | E5 | aprovada | aprovada |
| Configurar | [`settings_page`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Muda a agenda e quantos guardar | `pkexec big-btrfs-snapshot set` | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Como funciona | [`explain_page`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Explica os pontos | interno | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Menu, Sobre | [`about_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Mostra a versão instalada | interno | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Sobre, Relatar um problema | [`about_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py) | Abre a página de problemas no navegador | `GtkUriLauncher` | navegador padrão | nenhum | não havia | funcionava | E5 | aprovada | aprovada |

## Liberar espaço

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Liberar até … | [`confirm_cleanup`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Pergunta, limpa e mostra quanto liberou | `pkexec big-free-space PARTES` | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Ver o que será removido | [`cleanup_page`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Lista as partes, com chave em cada uma | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Ver o que ocupa o disco | [`folder_page`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Mostra as pastas por tamanho | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Abrir no gerenciador de arquivos | [`folder_page`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Abre a pasta | `GtkFileLauncher` | o programa de pastas padrão (na edição, `big-wm-fileviewer`) | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Pontos de restauração antigos | [`open_snapshots`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Abre Pontos de restauração | `big-btrfs-snapshot-gtk` | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Lixeira: abrir | [`open_trash`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Abre a Lixeira | `gio` com o programa de pastas padrão | o programa de pastas padrão (na edição, `big-wm-fileviewer`) | nenhum | mostrava um seletor de aplicativos | causa 12 | E6 | aprovada | aprovada |
| Lixeira: esvaziar | [`confirm_trash`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Pergunta e esvazia | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Menu, Sobre | [`about_dialog`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py) | Mostra a versão instalada | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |

## Modo live

Uma única sessão live serve às duas áreas de trabalho; as duas colunas trazem o mesmo teste.

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Espaço e Atualização | [`check_fact`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Dizem “não verificado: iniciado pela mídia” | interno | `big-recovery` | ISO em modo live | avaliavam a memória do modo live como se fosse o disco | `checks.py` reconhece o modo live | E15 | aprovada | aprovada |
| Página da placa | [`no_next_boot`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Explica que se escolhe no menu do próximo início | interno | `big-recovery` | ISO em modo live | não havia | funcionava | E15 | aprovada | aprovada |
| Pontos de outro disco | [`restore_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py) | Lista os sistemas instalados e restaura | `pkexec /usr/lib/big-btrfs-snapshot/other-system` | `big-recovery` | disco com Btrfs | não havia | funcionava | E15 | aprovada | aprovada |
