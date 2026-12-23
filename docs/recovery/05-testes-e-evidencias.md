# Testes e evidências

## Ambientes

| VM | Tela | Alvo | Rede | Uso |
|---|---|---|---|---|
| a | 1920×1080 | Big WindowMaker X11 | sem internet | Todas as telas, 200%, modo live |
| b | 1366×768 | Big WindowMaker Wayland | sem internet | Todas as telas |
| c | 800×600 | X11 e Wayland, um de cada vez | com internet | Atualização, instalação e núcleos |
| t | 1280×800 | X11 e Wayland, um de cada vez | com internet | Jornada completa em BIOS, com login automático |

QEMU/KVM com 4 processadores, disco Btrfs próprio e instantâneo antes dos testes.
As três primeiras usam UEFI, 4 GB e desenho por software; a quarta, BIOS e 8 GB.
Sistema instalado pela ISO da edição. O computador de uso diário não foi alterado.

Pacotes testados: `big-recovery 26.12.23-1533` e `labwc 0.20.3-2.1`, com o
`wlroots0.20 0.20.2-1` da distribuição. Nas quatro VMs, só um arquivo difere do
pacote, de propósito: `labwc.desktop`, que o gancho `big-recovery-hide-labwc-session`
esconde da tela de login. O conteúdo é o do repositório, sem `docs/` nem a árvore de
código no convidado.

As evidências E2 a E16 e E19 são do `26.12.22-2008`; E18, E20 e E21, do
`26.12.23-1511`. Depois do primeiro só mudaram as traduções, o nome lido pelo leitor
de tela nos códigos QR e, no último, a função do GLib que acompanha as janelas
abertas. Com o último, a barra foi conferida em c: abrir dois programas, trazer um
para a frente e fechar o outro.

## Evidências

| Código | O que foi feito | Onde |
|---|---|---|
| E1 | Varredura por acessibilidade: cada um dos 27 botões é pressionado, e a janela, a página ou a pergunta certa tem de aparecer (`tests/recovery-session-test`) | a, b, t |
| E2 | Disco quase cheio, rede desligada, trava antiga, pacman ativo, imagem sem driver e registro do pacman ausente, provocados um a um; a ação de cada aviso | a, b, c |
| E3 | Tela mudada para 800×600 pela ferramenta da edição; voltar ao recomendado; login; desfazer; login | a, b |
| E4 | Menu e preferências alterados; restaurar por partes; login; desfazer; login. O perfil da outra sessão ficou igual | a, b |
| E5 | Ponto criado, restaurado com reinício, arquivos vistos, ponto removido, agenda, explicação e versão | a, b |
| E6 | Limpeza real, com arquivos de teste apagados e o resto intacto; maiores pastas; Lixeira aberta e esvaziada; pontos antigos | a, b |
| E7 | `pamac-gtk`, `thunar` e `orca` removidos e instalados pela tela; recusa sem rede e com atualizações pendentes | c |
| E8 | Atualização real interrompida por queda da rede e por `SIGKILL` no serviço; tentar de novo; concluir | c; bloqueios em a, b |
| E9 | Um início sem driver e um com o núcleo anterior; o início seguinte volta ao normal | a, b; núcleo em c |
| E10 | Envio com sucesso, erro 503, servidor parado, cancelamento e programa ausente, com servidor local de imitação; mostrar e salvar | a, b |
| E11 | Programa que falha, que falta e que não abre janela; tentar de novo e abrir outro | a, b |
| E12 | F6, Esc, Tab, Alt+F4, Alt+Tab, Alt+F10, volume, minimizar, segundo clique | a, b |
| E13 | Voltar ao login, reiniciar e desligar pela barra; sessão comum depois | a, b |
| E14 | Orca ligado e desligado pela tela, conferido pelo processo | a, b |
| E15 | ISO em modo live: avisos, página da placa e restauração do sistema instalado | a |
| E16 | Sete estados de login: X11, Wayland, primeiro login, journal limpo, sessão removida, mais de uma sessão, dentro da sessão | a, b, c |
| E17 | `pytest` da árvore | computador e raiz limpa |
| E18 | Preferências do Window Maker abertas e fechadas em sequência | a, b |
| E19 | Rede Wi-Fi com duas placas simuladas pelo kernel (`mac80211_hwsim`) | a, b |
| E20 | Jornada em BIOS: início sem driver; ponto criado, um programa apagado e o ponto restaurado; Orca removido, atualização do sistema pela tela e Orca instalado de volta; `wmaker` e `wlmaker` quebrados com login automático; envio do relatório com o serviço inacessível | t |
| E21 | As nove páginas nos 29 idiomas, em 800×600 e 1280×720, com medida de texto cortado e de largura | computador, em sessão escondida |

O envio do relatório foi simulado. Uma tentativa anterior à simulação chegou ao
serviço real, com os dados da VM; o relatório foi apagado do serviço.

## Varredura das ações (E1)

Varreduras seguidas em cada VM principal, sem nenhuma falha:

| VM | `26.12.23-1511` | `26.12.23-1533` |
|---|---|---|
| a (alvo X11) | 3 de 3, com 27 ações cada | 2 de 2 |
| b (alvo Wayland) | 3 de 3 | 2 de 2 |
| t (BIOS) | 3 de 3 | só instalado |

Antes delas, uma varredura em t reprovou um passo, com o computador sobrecarregado e
logo após o login: a página de "Grande ou pequena demais" não apareceu em 8 segundos.
A causa não foi encontrada. O passo não falhou de novo em 14 repetições, em 23 rodadas
de navegação com os processadores ocupados nem em 22 inícios seguidos de clique
imediato.

## Automáticos

| Verificação | Resultado |
|---|---|
| `pytest` no computador | 105 aprovados, 115 subtestes |
| `pytest` em raiz limpa | 104 aprovados, 1 pulado: a raiz não tem o GRUB |
| Correções desfeitas de propósito (6) | os testes acusaram as 6 |
| `big-btrfs-snapshot-loop-test`, na VM | 124 aprovados, 0 falhas |
| `ruff`, `shellcheck`, `desktop-file-validate`, `xmllint`, `git diff --check` | sem aviso |
| `namcap` | 0 erros |
| Atualização do pacote 26.12.15-2235 e volta a ele | sem conflito, nenhum arquivo alterado |

## Preferências do Window Maker (E18)

Abertas e fechadas em sequência, com a biblioteca `wlroots0.20 0.20.2-1` da
distribuição (causa 14 em [01-diagnostico.md](01-diagnostico.md)):

| `labwc` | a (alvo X11) | b (alvo Wayland) | Total |
|---|---|---|---|
| 0.20.3-2 da distribuição | 9 de 10 | 6 de 10 | 15 de 20 |
| 0.20.3-2.1, corrigido | 20 de 20 | 20 de 20 | 40 de 40 |

## Área de trabalho quebrada com login automático (E20)

- Só o `wmaker` ausente: o login automático abre a sessão Wayland.
- `wmaker` e `wlmaker` falhando ao abrir: a tela de login aparece, diz quanto a
  sessão durou, e a recuperação abre por ela.

## O que não foi testado

- Computador físico e placas reais. O início sem driver foi testado com a placa
  virtual.
- Recusa do início escolhido em LVM e RAID: só nos testes automáticos.
- KDE, GNOME e BigDesktop em sessão real: só nos testes automáticos.
- O CI no GitHub e o `buildpkg`, que pede senha de administrador; no lugar deles, a
  suíte e a construção rodaram em uma raiz limpa.
- Traduções por falantes nativos. Os 28 idiomas além do português foram traduzidos e
  depois revisados por um segundo revisor, ambos automáticos; islandês, estoniano e
  hebraico são os que mais pedem um leitor nativo.

## Repetir

```bash
python3 -m pytest -q tests                       # com GDK_BACKEND=broadway, sem tela
tests/recovery-session-test                      # dentro da sessão de recuperação
sudo tests/big-btrfs-snapshot-loop-test          # só em máquina descartável
```
