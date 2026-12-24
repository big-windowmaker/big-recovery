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
| `root-helper` | Instala só pacotes de uma lista fechada; recusa a escolha de um início em LVM, RAID e Btrfs sem bloco próprio; acrescenta a entrada sem a placa a `/boot/grub/custom.cfg` quando o menu não tem uma |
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

A receita exige o `labwc 0.20.3-2.1` ou mais novo. A ordem é esta, porque cada um lê o anterior:

| Ordem | Repositório | Arquivo | Mudança |
|---|---|---|---|
| 1 | `big-recovery` | todos | O CI em `main` gera o artefato `big-recovery-packages` |
| 1 | `packages` | `labwc/`, `README.md` | O CI em `main` gera o artefato `packages-labwc` |
| 2 | `repo` | `.github/workflows/publicar.yml` | Publica os dois pacotes em `[big-wm]` e exige a presença deles |
| 3 | `iso-profiles` | `bigcommunity/wmaker/Packages-Desktop` | Nomeia `big-recovery` na imagem |
| 4 | `build-iso` | `.github/workflows/build-iso.yml`, `README.md` | Traz os dois pacotes para a imagem e exige a presença do `big-recovery`, que puxa o `labwc` |

`[big-wm]` vem antes do `biglinux-stable` no `pacman.conf` da edição; por isso o
pacote dele vale. Sem os passos 2 a 4, o usuário continua com o pacote do
`biglinux-stable`, que não conhece o Big WindowMaker.

Testes feitos: `actionlint` sem aviso novo; os 98 testes do `iso-profiles`; o
script do `repo` montou e assinou um repositório local, com chave descartável, e o
pacote estava nele. Os fluxos em si não foram executados no GitHub.

O **wlroots 0.20.3** resolve a causa 14 na origem. Quando o Manjaro o entregar, o
`labwc` próprio pode sair do `[big-wm]`, junto com a versão mínima que o `PKGBUILD` pede; até lá, os dois podem conviver, porque a
correção não faz nada em uma janela que já apareceu.

## Reverter

Voltar aos pacotes da distribuição:

```bash
sudo pacman -S biglinux-stable/big-recovery extra/labwc
```

Ou ao arquivo guardado: `sudo pacman -U /var/cache/pacman/pkg/big-recovery-26.12.15-2235-any.pkg.tar.zst`.
Nenhum arquivo de configuração do sistema é alterado pela instalação. As cópias
dos reparos ficam em `~/.local/state/big-recovery/backups` e podem ser devolvidas à
mão ou pelo botão “Desfazer”.

O início escolhido vale uma vez. Para cancelar antes de reiniciar:
`sudo grub-editenv /boot/grub/grubenv unset next_entry`.

A entrada sem a placa fica em `/boot/grub/custom.cfg`, entre as linhas
`### big-recovery-safe-graphics begin` e `end`, e só aparece no início para o qual foi
escolhida. Para retirá-la, apague essas linhas.
