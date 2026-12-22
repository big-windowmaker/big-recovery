# Matriz de ações

Cada ponto de entrada da Recovery, das telas às janelas companheiras, testado no
Big WindowMaker em máquina virtual com o pacote final. As evidências (E1 a E19)
estão descritas em [05-testes-e-evidencias.md](05-testes-e-evidencias.md); os
números de causa são os de [01-diagnostico.md](01-diagnostico.md).

“X11” e “Wayland” são a área de trabalho em reparo. A tela de recuperação roda
sempre no `labwc`. “Funcionava” quer dizer que o clique já cumpria o que prometia
no pacote antigo.

## Totais

| Ambiente | Aprovadas | Reprovadas | Bloqueadas | Não testadas | Não se aplicam | Linhas |
|---|---|---|---|---|---|---|
| X11 | 90 | 1 | 0 | 0 | 1 | 92 |
| Wayland | 89 | 1 | 0 | 0 | 2 | 92 |

A reprovação é a de “Preferências do Window Maker”: com o `wlroots0.20 0.20.2` da
distribuição a janela abriu em 15 de 20 tentativas. Com a correção oficial da
biblioteca abriu em 40 de 40. A correção não está neste pacote (causa 14 em
[01-diagnostico.md](01-diagnostico.md)).

O que ficou fora da matriz (computador físico, outras áreas de trabalho) está em
[05-testes-e-evidencias.md](05-testes-e-evidencias.md).

## Barra de título

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Voltar | [`title_bar`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L199) | Volta à página anterior | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Área de trabalho a reparar | [`target_chosen`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L260) | Troca o alvo dos reparos e das ferramentas | interno | `big-recovery` | nenhum | não listava o Big WindowMaker; escolhia KDE | causa 1 | E16 | aprovada | aprovada |
| Verificar novamente | [`refresh`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L348) | Refaz as quatro verificações | interno | `big-recovery` | nenhum | respostas de rodadas diferentes podiam se misturar | causa 10 | E1, E2, E17 | aprovada | aprovada |

## Início: diagnóstico

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Liberar espaço (disco cheio) | [`check_problem`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L565) | Abre Liberar espaço | `big-free-space-gtk` | `big-recovery` | menos de 3 GiB ou de 5% livres | não havia | funcionava | E2 | aprovada | aprovada |
| Conectar (sem rede) | [`check_problem`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L565) | Abre as redes ao alcance | `big-wm-terminal -- nmtui connect` | `big-wm-session`, `networkmanager` | sem conexão | abria um módulo do KDE que não existe | causa 2 | E2 | aprovada | aprovada |
| Continuar a atualização | [`update_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1349) | Abre a página da atualização | interno | `big-recovery` | transação ou trava interrompida | não havia | funcionava | E2, E8 | aprovada | aprovada |
| Verificar novamente (outro gerenciador ativo) | [`refresh`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L348) | Verifica outra vez | interno | `big-recovery` | pacman ou Pamac trabalhando | uma trava antiga era lida como outro programa ativo | causa 11 | E2 | aprovada | aprovada |
| Verificar novamente (verificação que falhou) | [`check_done`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L481) | Mostra o motivo e verifica outra vez | interno | `big-recovery` | uma verificação dá erro | não havia | funcionava | E2, E17 | aprovada | aprovada |
| Ver opções (placa de vídeo) | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1437) | Abre a página da placa | interno | `big-recovery` | imagem sem o driver da placa | não havia | funcionava | E2 | aprovada | aprovada |

## Início: o que está acontecendo?

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Problema na tela | [`screen_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1706) | Abre os reparos da tela | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Problema na área de trabalho | [`desktop_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1617) | Abre os reparos; com alvo não confirmado, pergunta antes | interno | `big-recovery` | nenhum | não oferecia nada do Big WindowMaker | causa 4 | E1, E4, E16 | aprovada | aprovada |
| Voltar a um dia anterior | [`restore_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1726) | Abre a página dos pontos | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Pedir ajuda | [`help_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1752) | Abre a ajuda, com códigos para o celular | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |

## Início: ferramentas

O pré-requisito é o pacote. Quando ele falta, o botão continua na tela e abre a instalação assistida.

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Meus arquivos | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre a pasta pessoal | `big-wm-open files`; `thunar` | `big-wm-session`, `thunar` | nenhum | “não instalado” | causa 1 | E1, E7, E11 | aprovada | aprovada |
| Liberar espaço | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre Liberar espaço | `big-free-space-gtk` | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Programas | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre o Pamac | `pamac-manager` | `pamac-gtk` (opcional) | nenhum | abria atrás da tela de recuperação | causa 7 | E1, E7 | aprovada | aprovada |
| Drivers | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre o Big Driver Manager | `big-driver-manager` | `biglinux-driver-manager` (opcional) | nenhum | abria atrás da tela de recuperação | causa 7 | E1 | aprovada | aprovada |
| Informações do computador | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre o Big Hardware Info | `big-hardware-info` | `big-hardware-info` | nenhum | “não instalado” em perfil sem o pacote | causa 6 | E1 | aprovada | aprovada |
| Preferências do Window Maker | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre as preferências | `WPrefs` | `windowmaker` | nenhum | “Central de controle: não instalado”; depois, janela que às vezes não aparecia | causas 1 e 14 | E1, E18 | reprovada | reprovada |
| Terminal | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Abre um terminal | `big-wm-terminal`; `ashyterm`; `xterm` | `big-wm-session`, `ashyterm` | nenhum | “não instalado” | causa 1 | E1 | aprovada | aprovada |
| Leitor de tela | [`toggle_screen_reader`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1081) | Liga ou desliga o leitor | `orca --replace` | `orca` (opcional) | nenhum | sem o Orca, só um aviso que sumia | causa 9 | E14 | aprovada | aprovada |

## Ferramenta que falta ou falha

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Instalar… | [`explain_missing`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L992) | Mostra pacotes, repositórios e tamanho antes de instalar | `pacman -S --print PACOTE` | `pacman` | programa ausente | só avisava que faltava | causa 9 | E7 | aprovada | aprovada |
| Verificar novamente | [`explain_missing`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L992) | Procura o programa outra vez | interno | `big-recovery` | programa ausente | não havia | causa 9 | E11 | aprovada | aprovada |
| Abrir outro programa | [`explain_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L961) | Usa o próximo da lista | o seguinte da ferramenta | `big-recovery` | há alternativa instalada | não havia | causa 9 | E11 | aprovada | aprovada |
| Tentar de novo | [`explain_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L961) | Abre o mesmo programa | interno | `big-recovery` | o programa falhou | não havia | causa 9 | E11 | aprovada | aprovada |
| Fechar | [`explain_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L961) | Fecha o aviso | interno | `big-recovery` | nenhum | não havia | funcionava | E11 | aprovada | aprovada |
| Instalar | [`prepare_install`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1021) | Baixa e instala com senha; depois oferece Abrir | `pkexec /usr/lib/big-recovery/root-helper install-package PACOTE` | `pacman`, `polkit` | rede, espaço, nenhum outro gerenciador, sistema atualizado | não havia | causa 9 | E7 | aprovada | aprovada |
| Atualizar o sistema | [`prepare_install`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1021) | Oferece atualizar antes, sem atualização parcial | `pkexec /usr/lib/big-recovery/root-helper finish-update` | `pacman` | há atualizações pendentes | não havia | causa 9 | E7 | aprovada | aprovada |
| Verificar novamente (bloqueada) | [`prepare_install`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1021) | Refaz a conferência | interno | `big-recovery` | instalação bloqueada | não havia | causa 9 | E7 | aprovada | aprovada |
| Ver opções (nenhuma janela) | [`open_tool`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L903) | Explica e oferece tentar de novo | interno | `big-recovery` | 15 segundos sem janela | clique sem efeito nem aviso | causa 9 | E11 | aprovada | aprovada |

## Atualização interrompida

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Concluir atualização | [`finish_update`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1370) | Confere trava, espaço e rede; baixa e instala | `pkexec /usr/lib/big-recovery/root-helper finish-update`, em unidade própria do systemd | `pacman`, `polkit` | rede e espaço | prosseguia com outro gerenciador aberto | causa 11 | E8 | aprovada | aprovada |
| Liberar espaço / Conectar | [`finish_update`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1370) | Leva ao que falta | `big-free-space-gtk` ou a rede | `big-recovery` | disco cheio ou sem rede | não havia | funcionava | E8 | aprovada | aprovada |
| Tentar de novo | [`show_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1211) | Repete a ação depois da falha | interno | `big-recovery` | a ação falhou | não havia | funcionava | E8 | aprovada | aprovada |
| Pedir ajuda | [`show_failure`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1211) | Abre a ajuda | interno | `big-recovery` | a ação falhou | não havia | funcionava | E8 | aprovada | aprovada |
| Voltar ao início | [`show_result`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1199) | Volta à página inicial | interno | `big-recovery` | nenhum | não havia | funcionava | E8 | aprovada | aprovada |
| Reiniciar agora | [`restart_after`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1259) | Reinicia; pergunta se há programas abertos | `login1.Manager.Reboot` | `systemd` | nenhum | não havia | funcionava | E9, E13 | aprovada | aprovada |

## Placa de vídeo e próximo início

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Ver opções: A tela fica preta | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1437) | Abre a página da placa | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Abrir: Instalar de novo o programa da placa de vídeo | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1437) | Abre o gerenciador de drivers na página de vídeo | `big-driver-manager --page video` | `biglinux-driver-manager` (opcional) | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Preparar: Iniciar uma vez sem a placa de vídeo | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1437) | Vale só para o próximo início | `pkexec /usr/lib/big-recovery/root-helper next-boot-safe-graphics` | `grub` | GRUB fora de LVM e RAID; sistema instalado | em LVM, RAID e Btrfs sem bloco próprio podia valer para todos os inícios | causa 13 | E9, E17 | aprovada | aprovada |
| Escolher: Iniciar com uma versão anterior do sistema | [`kernel_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1514) | Lista os núcleos instalados | interno | `big-recovery` | dois núcleos instalados | não havia | funcionava | E9 | aprovada | aprovada |
| Usar | [`kernel_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1514) | O próximo início usa o núcleo escolhido | `pkexec /usr/lib/big-recovery/root-helper next-boot-kernel VERSÃO` | `grub` | GRUB fora de LVM e RAID | a mesma da linha anterior | causa 13 | E9, E17 | aprovada | aprovada |
| Voltar a um dia anterior (só um núcleo) | [`video_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1437) | Leva aos pontos de restauração | interno | `big-recovery` | um núcleo instalado | não havia | funcionava | E11 | aprovada | aprovada |

## Tamanho e posição da tela

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Ver opções: Grande ou pequena demais, virada ou com zoom | [`display_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1579) | Abre o reparo da tela | interno | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Voltar ao recomendado | [`display_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1579) | Remove resolução, escala, rotação e zoom salvos; guarda cópia | arquivos da pessoa, por sessão | `big-recovery` | há ajuste salvo | nada mudava | causa 3 | E3 | aprovada | aprovada |
| Desfazer | [`undo_choice`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1555) | Devolve a cópia guardada | arquivos da pessoa | `big-recovery` | há cópia | não havia | causa 3 | E3 | aprovada | aprovada |

## Área de trabalho

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Dock, Clip, gavetas e áreas de trabalho | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1644) | Volta ao original no próximo login | `WMState` ou `State.plist` | `big-recovery` | sessão de recuperação | não havia | causa 4 | E4 | aprovada | aprovada |
| Menu da área de trabalho | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1644) | Volta ao original no próximo login | `WMRootMenu` ou `RootMenu.plist` | `big-recovery` | sessão de recuperação | não havia | causa 4 | E4 | aprovada | aprovada |
| Preferências e atalhos do teclado | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1644) | Volta ao original no próximo login | `WindowMaker`, `WMGLOBAL` ou `Config.plist` | `big-recovery` | sessão de recuperação | não havia | causa 4 | E4 | aprovada | aprovada |
| Regras das janelas e seus ícones | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1644) | Volta ao original no próximo login | `WMWindowAttributes` | `big-recovery` | sessão de recuperação; o `wlmaker` não tem esse arquivo | não havia | causa 4 | E4 | aprovada | não se aplica |
| Restaurar | [`desktop_parts`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1644) | Aplica as partes marcadas e guarda cópia | `big-wm-firstrun` refaz os padrões no login | `big-wm-session` | uma parte marcada | não havia | causa 4 | E4 | aprovada | aprovada |
| Desfazer | [`undo_choice`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1555) | Devolve a cópia guardada | arquivos da pessoa | `big-recovery` | há cópia | não havia | causa 4 | E4 | aprovada | aprovada |
| Abrir: Restaurar as configurações de um programa | [`desktop_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1617) | Abre o Restaurar Configurações | `biglinux-config` | `biglinux-config` | nenhum | “não instalado” | causa 5 | E1 | aprovada | aprovada |
| Escolher um layout | [`desktop_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1617) | Abre os layouts prontos | `big-theme-gui`, `big-gnome-center` | do KDE e do GNOME | alvo KDE ou GNOME | não se aplica | o Big WindowMaker não tem layouts prontos | E17 | não se aplica | não se aplica |

## Pedir ajuda

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Abrir no navegador: Fórum do BigLinux | [`help_card`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1806) | Abre o fórum no navegador | `GtkUriLauncher` | navegador padrão | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Abrir no navegador: Grupo no Telegram | [`help_card`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1806) | Abre o grupo no navegador | `GtkUriLauncher` | navegador padrão | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Criar o link do relatório | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1844) | Pergunta, envia e mostra endereço e código | `big-hardware-info --upload-report` | `big-hardware-info` | internet | falhava sem dizer por quê | causa 6 | E10 | aprovada | aprovada |
| Só mostrar | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1844) | Abre o relatório no navegador | `big-hardware-info --save-report ARQUIVO` | `big-hardware-info` | nenhum | “não instalado” em perfil sem o pacote | causa 6 | E1, E10 | aprovada | aprovada |
| Salvar o relatório em um arquivo | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1844) | Pergunta onde e grava | `big-hardware-info --save-report ARQUIVO` | `big-hardware-info` | nenhum | não havia | causa 6 | E1, E10 | aprovada | aprovada |
| Cancelar | [`report_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1844) | Encerra o envio e os processos dele | interno | `big-recovery` | relatório em andamento | não havia | causa 6 | E10 | aprovada | aprovada |

## Barra inferior

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Recuperação | [`go_home`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L847) | Volta ao início e traz a janela para a frente | interno | `big-recovery` | nenhum | a janela não voltava para a frente | causa 7 | E12 | aprovada | aprovada |
| Internet por cabo | [`dock`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L682) | Abre as redes | `big-wm-terminal -- nmtui connect` | `big-wm-session`, `networkmanager` | nenhum | abria um módulo do KDE que não existe | causa 2 | E1 | aprovada | aprovada |
| Rede Wi-Fi | [`dock`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L682) | Lista as redes, pede a senha e conecta | `big-wm-terminal -- nmtui connect` | `big-wm-session`, `networkmanager` | placa Wi-Fi | a mesma da linha anterior | causa 2 | E19 | aprovada | aprovada |
| Janelas abertas | [`windows_changed`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L776) | Mostra, minimiza e traz a janela | `wlr-foreign-toplevel` | `labwc` | nenhum | não havia | causa 7 | E12 | aprovada | aprovada |
| Voltar ao login | [`on_close_request`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1307) | Pergunta e volta à tela de login | interno | `big-recovery` | nenhum | saía sem perguntar | causa 8 | E13 | aprovada | aprovada |
| Fechar a Recuperação (dentro de uma sessão) | [`on_close_request`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1307) | Fecha a janela sem perguntar | interno | `big-recovery` | aberta na sessão comum | não havia | funcionava | E13 | aprovada | aprovada |
| Reiniciar | [`power`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L875) | Pergunta e reinicia | `login1.Manager.Reboot` | `systemd` | nenhum | não havia | funcionava | E13 | aprovada | aprovada |
| Desligar | [`power`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L875) | Pergunta e desliga | `login1.Manager.PowerOff` | `systemd` | nenhum | não havia | funcionava | E13 | aprovada | aprovada |
| Cancelar | [`confirm`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L862) | Fecha a pergunta; é a resposta em foco | interno | `big-recovery` | nenhum | não havia | funcionava | E1, E13 | aprovada | aprovada |

## Teclado

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| F6 e Esc | [`focus_panel`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1323) | Vai à barra inferior e volta | interno | `big-recovery` | nenhum | não havia | funcionava | E12 | aprovada | aprovada |
| Alt+F4 na Recuperação | [`on_close_request`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1307) | Pergunta antes de sair | interno | `big-recovery` | nenhum | encerrava a sessão sem perguntar | causa 8 | E12 | aprovada | aprovada |
| Alt+Tab, Alt+F10, volume | [`panel_window`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1272) | Troca, minimiza e maximiza janelas; muda o volume | `labwc/rc.xml` | `labwc` | nenhum | não havia | causa 7 | E12 | aprovada | aprovada |

## Pontos de restauração

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Escolher um ponto de restauração | [`reload`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L576) | Abre a janela dos pontos | `big-btrfs-snapshot-gtk` | `big-recovery` | nenhum | não havia | funcionava | E1 | aprovada | aprovada |
| Criar | [`create_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1364) | Cria um ponto com nome opcional | `pkexec big-btrfs-snapshot create` | `big-recovery` | raiz em Btrfs | não havia | funcionava | E5 | aprovada | aprovada |
| Restaurar | [`restore_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1385) | Mostra o que muda, restaura e oferece reiniciar | `pkexec big-btrfs-snapshot restore PONTO` | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Ver arquivos | [`browse`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1918) | Abre os arquivos do ponto, só leitura | `pkexec big-btrfs-snapshot browse PONTO` | `big-recovery`, `thunar` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Remover | [`delete_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1557) | Pergunta, remove e mostra o espaço | `pkexec big-btrfs-snapshot delete PONTO` | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Liberar espaço | [`free_space_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1749) | Escolhe quantos manter e remove o resto | `pkexec big-btrfs-snapshot delete PONTO…` | `big-recovery` | dois pontos ou mais | não havia | funcionava | E5 | aprovada | aprovada |
| Configurar | [`settings_page`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1932) | Muda a agenda e quantos guardar | `pkexec big-btrfs-snapshot set` | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Como funciona | [`explain_page`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L1062) | Explica os pontos | interno | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Menu, Sobre | [`about_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L2222) | Mostra a versão instalada | interno | `big-recovery` | nenhum | não havia | funcionava | E5 | aprovada | aprovada |
| Sobre, Relatar um problema | [`about_dialog`](../../big-btrfs-snapshot/usr/share/big-btrfs-snapshot/big_btrfs_snapshot/window.py#L2222) | Abre a página de problemas no navegador | `GtkUriLauncher` | navegador padrão | nenhum | não havia | funcionava | E5 | aprovada | aprovada |

## Liberar espaço

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Liberar até … | [`confirm_cleanup`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L398) | Pergunta, limpa e mostra quanto liberou | `pkexec big-free-space PARTES` | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Ver o que será removido | [`cleanup_page`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L358) | Lista as partes, com chave em cada uma | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Ver o que ocupa o disco | [`folder_page`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L601) | Mostra as pastas por tamanho | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Abrir no gerenciador de arquivos | [`folder_page`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L601) | Abre a pasta | `GtkFileLauncher` | `thunar` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Pontos de restauração antigos | [`open_snapshots`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L448) | Abre Pontos de restauração | `big-btrfs-snapshot-gtk` | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Lixeira: abrir | [`open_trash`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L481) | Abre a Lixeira | `gio` com o programa de pastas padrão | `thunar` | nenhum | mostrava um seletor de aplicativos | causa 12 | E6 | aprovada | aprovada |
| Lixeira: esvaziar | [`confirm_trash`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L454) | Pergunta e esvazia | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |
| Menu, Sobre | [`about_dialog`](../../big-free-space/usr/share/big-free-space/big_free_space/window.py#L791) | Mostra a versão instalada | interno | `big-recovery` | nenhum | não havia | funcionava | E6 | aprovada | aprovada |

## Modo live

Uma única sessão live serve às duas áreas de trabalho; as duas colunas trazem o mesmo teste.

| Rótulo | Callback | Efeito esperado | Comando | Pacote | Pré-requisitos | Falha reproduzida | Causa e correção | Teste e evidência | X11 | Wayland |
|---|---|---|---|---|---|---|---|---|---|---|
| Espaço e Atualização | [`check_fact`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L544) | Dizem “não verificado: iniciado pela mídia” | interno | `big-recovery` | ISO em modo live | avaliavam a memória do modo live como se fosse o disco | `checks.py` reconhece o modo live | E15 | aprovada | aprovada |
| Página da placa | [`no_next_boot`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1504) | Explica que se escolhe no menu do próximo início | interno | `big-recovery` | ISO em modo live | não havia | funcionava | E15 | aprovada | aprovada |
| Pontos de outro disco | [`restore_page`](../../big-recovery/usr/share/big-recovery/big_recovery/window.py#L1726) | Lista os sistemas instalados e restaura | `pkexec /usr/lib/big-btrfs-snapshot/other-system` | `big-recovery` | disco com Btrfs | não havia | funcionava | E15 | aprovada | aprovada |
