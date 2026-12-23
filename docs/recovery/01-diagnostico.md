# Diagnóstico

Estado inicial do Recovery no Big WindowMaker, causas confirmadas e correções.
Cada botão, com o que fazia, o que faz e a evidência, está em
[02-matriz-de-acoes.md](02-matriz-de-acoes.md).

## Revisões e versões

| Item | Valor |
|---|---|
| Repositório | `big-windowmaker/big-recovery`, `main` em `bb829d2` |
| Pacote antigo reproduzido | `big-recovery 26.12.15-2235`, do repositório `biglinux-stable` |
| Suíte antes da mudança | 43 testes, todos aprovados |
| Sessões do Big WindowMaker | `big-wm-session 1.4.0`, `windowmaker 0.96.0 -29`, `wlmaker 0.8 -29`, `wdm 1.28-20` |
| Bibliotecas | GTK 4.24, libadwaita 1.10, labwc 0.20.3 |

A suíte passava e a tela falhava: nenhum teste cobria a escolha da área de
trabalho, a abertura dos programas ou a janela.

## Qual código chega ao usuário

- O `PKGBUILD` do fork baixava `biglinux/big-recovery`. Um pacote gerado a partir
  do fork continha, portanto, o código do outro repositório. A fonte passou a ser
  `big-windowmaker/big-recovery`; `BIGLINUX_GIT_BRANCH` continua escolhendo o
  branch, e `BIG_RECOVERY_SOURCE` empacota uma cópia local.
- O repositório `[big-wm]` não publicava o `big-recovery`, e a lista de pacotes da
  ISO não o nomeava. Ele entrava na imagem só como dependência do
  `big-grub-config`, vindo do `biglinux-stable`.
- Para o usuário receber esta versão são necessárias três mudanças fora deste
  repositório. Elas estão descritas em [06-entrega-e-reversao.md](06-entrega-e-reversao.md).
- A receita junta `big-recovery/usr`, `big-btrfs-snapshot/usr` e
  `big-free-space/usr`. O pacote construído foi comparado arquivo a arquivo com a
  árvore de trabalho e, depois, com o sistema instalado: 250 arquivos, nenhum
  diferente. `docs/` não faz parte do pacote.

## Causas confirmadas

| # | O que se via | Causa | Correção |
|---|---|---|---|
| 1 | "Não instalado" em Meus arquivos, Terminal e Central de controle | O Big WindowMaker não existia na lista de áreas de trabalho, a detecção respondia KDE e os comandos procurados eram `dolphin`, `konsole` e `systemsettings` | `desktop.py` conhece as duas sessões, X11 e Wayland, com as ferramentas de cada uma |
| 2 | Rede abria um módulo que não existe | Mesmo motivo: `kcmshell6 kcm_networkmanagement` | `nmtui` no terminal da edição, que lista as redes Wi-Fi ao alcance; `nm-connection-editor` como alternativa |
| 3 | "Voltar ao recomendado" não mudava nada | O reparo apagava arquivos do KDE | O reparo age nos perfis de tela de cada sessão, com cópia e desfazer |
| 4 | O reparo da área de trabalho não oferecia nada próprio | Não havia ação para Dock, Clip, menu e preferências | Escolha por partes, com cópia e desfazer |
| 5 | "Restaurar as configurações de um programa" não abria | `biglinux-config` não era dependência | Dependência do pacote |
| 6 | O relatório falhava sem explicação | `big-hardware-info` não era dependência, e a falha do envio não era tratada | Dependência do pacote; cada falha é explicada, e há cancelar, só mostrar e salvar |
| 7 | Programa aberto atrás da tela de recuperação, sem voltar | Não havia lista de janelas nem ativação | Token de ativação, lista das janelas abertas na barra, segundo clique traz a janela para a frente |
| 8 | Alt+F4 encerrava a sessão sem perguntar | O fechamento da janela encerrava o programa | Pergunta antes de sair; bloqueado durante uma alteração |
| 9 | Clicar sem efeito, sem aviso | O resultado do processo iniciado não era lido | Todo clique termina em janela, resultado ou explicação do motivo |
| 10 | "Verificar novamente" podia misturar respostas de duas verificações | As verificações pendentes não eram ligadas à rodada que as pediu | Cada rodada descarta respostas da anterior |
| 11 | A atualização continuava com outro gerenciador aberto | A trava do pacman não era distinguida de um processo ativo | Trava de antes da última inicialização é resto, mesmo com o serviço do Pamac ocioso; processo ativo impede a ação |
| 12 | Abrir a Lixeira, em Liberar espaço, mostrava um seletor de aplicativos | O Thunar não registra o esquema `trash:` | O endereço abre no programa de pastas padrão |
| 13 | Início seguro e núcleo anterior podiam ficar presos em LVM, RAID ou Btrfs | O GRUB não consegue apagar `next_entry` nesses discos sem o bloco próprio | A ação recusa nesses casos e explica |

## Falha corrigida em outro pacote

**14. Preferências do Window Maker às vezes sem janela.** O programa abre, e a
janela não aparece. O `WPrefs` usa X11, e o wlroots 0.20.2, que o `labwc` usa, tem
uma corrida: o Xwayland fala com ele por dois canais, e, quando o primeiro desenho
chega antes do aviso que liga o desenho à janela, `xwayland_surface_associate`
não a mostra. O Xwayland espera a resposta desse desenho para mandar outro, e a
janela nunca aparece. O registro do protocolo na VM mostra essa ordem.

- Atinge qualquer programa X11 na recuperação, nas duas sessões alvo.
- O projeto original corrigiu no commit `08a9f9f1`, lançado no wlroots 0.20.3. O
  Arch já tem essa versão; o Manjaro estável ainda entrega a 0.20.2.
- A correção vai no `labwc`, que na edição só a recuperação usa: quando a ligação
  chega e o desenho já existe, ele mostra a janela. O pacote é o
  `labwc 0.20.3-2.1`, do repositório `packages`; a biblioteca continua a do Manjaro.
- Trocar a biblioteca foi descartado: ela serve a todos os compositores, e um
  pacote próprio dela travaria a atualização do sistema quando o Manjaro mudasse
  uma dependência. A opção `xwaylandPersistence` do `labwc` não resolveu.
- Com um `labwc` sem a correção, a tela avisa em 15 segundos que nenhuma janela
  apareceu, e “Ver opções” oferece tentar de novo.

## O que não foi alterado

A restauração em Bash (`big-btrfs-snapshot`), o serviço independente da
atualização, a proteção contra desligamento, as políticas polkit, a autenticação
separada para outro disco e a compatibilidade com Timeshift e Pamac.
