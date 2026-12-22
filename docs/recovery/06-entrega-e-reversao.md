# Entrega e reversão

## O que muda neste repositório

| Parte | Mudança |
|---|---|
| `big-recovery/…/desktop.py` | Reconhece as sessões X11 e Wayland do Big WindowMaker; escolhe pelo registro mais recente |
| `tools.py` | Resolve, abre e acompanha cada programa; explica a falha; planeja a instalação |
| `actions.py`, `backups.py` | Reparos da tela e da área de trabalho, com cópia e desfazer |
| `windows.py` | Janelas abertas na barra inferior |
| `window.py`, `widgets.py`, `openstep.css`, `style.py` | Telas e aparência |
| `checks.py` | Trava antiga, outro gerenciador ativo e modo live |
| `root-helper` | Instala só pacotes de uma lista fechada; recusa a escolha de um início em LVM e RAID |
| `session`, `labwc/` | Teclado, janelas, senha e saída da sessão |
| `big-btrfs-snapshot-gtk`, `big-free-space-gtk` | Só a aparência e a abertura da Lixeira; o Bash da restauração não mudou |
| `pkgbuild/PKGBUILD`, `ci.yml` | Fonte deste repositório e dependências das telas |

## Gerar e instalar

```bash
cd pkgbuild
BIG_RECOVERY_SOURCE="git+file://$(git rev-parse --show-toplevel)#commit=$(git rev-parse HEAD)" makepkg
sudo pacman -U big-recovery-*.pkg.tar.zst
```

Sem `BIG_RECOVERY_SOURCE`, a receita usa `big-windowmaker/big-recovery`, no branch
de `BIGLINUX_GIT_BRANCH` ou em `main`. `docs/` e `tests/` não entram no pacote.

## O que depende de outros repositórios

Os remendos acompanham a entrega. A ordem é esta, porque cada um lê o anterior:

| Ordem | Repositório | Revisão | Arquivo | Mudança |
|---|---|---|---|---|
| 1 | `big-recovery` | este branch | todos | O CI em `main` gera o artefato `big-recovery-packages` |
| 2 | `repo` | `83a227f` | `.github/workflows/publicar.yml` | Publica o pacote em `[big-wm]` e exige a presença dele |
| 3 | `iso-profiles` | `7e284b4` | `bigcommunity/wmaker/Packages-Desktop` | Nomeia `big-recovery` na imagem |
| 4 | `build-iso` | `08ede63` | `.github/workflows/build-iso.yml` | Traz o pacote para a imagem e exige a presença dele |

`[big-wm]` vem antes do `biglinux-stable` no `pacman.conf` da edição; por isso o
pacote dele vale. Sem os passos 2 a 4, o usuário continua com o pacote do
`biglinux-stable`, que não conhece o Big WindowMaker.

Testes feitos: `actionlint` sem aviso novo; os 98 testes do `iso-profiles`; o
script do `repo` montou e assinou um repositório local, com chave descartável, e o
pacote estava nele. Os fluxos em si não foram executados no GitHub.

O **wlroots 0.20.3** resolve a causa 14 e virá do Manjaro. Quem não quiser esperar
pode aplicar o commit `08a9f9f1` ao 0.20.2; ele entra sem conflito.

## Reverter

Voltar ao pacote do `biglinux-stable`:

```bash
sudo pacman -S biglinux-stable/big-recovery
```

Ou ao arquivo guardado: `sudo pacman -U /var/cache/pacman/pkg/big-recovery-26.12.15-2235-any.pkg.tar.zst`.
Nenhum arquivo de configuração do sistema é alterado pela instalação. As cópias
dos reparos ficam em `~/.local/state/big-recovery/backups` e podem ser devolvidas à
mão ou pelo botão “Desfazer”.

O início escolhido vale uma vez. Para cancelar antes de reiniciar:
`sudo grub-editenv /boot/grub/grubenv unset next_entry`.
