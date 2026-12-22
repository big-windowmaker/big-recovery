# Interface

## Linguagem visual

- Cinza OpenStep, relevo de um pixel, barra de título escura e botões
  retangulares, como no tema OneStepBack da edição. Claro, escuro e alto
  contraste seguem a preferência da pessoa.
- As mesmas regras (`openstep.css`) valem para Recovery, Pontos de restauração e
  Liberar espaço dentro das sessões do Big WindowMaker e de recuperação. No KDE e
  no GNOME os dois programas mantêm a aparência da área de trabalho.
- Sem animação, sombra difusa ou transparência: a tela é desenhada pelo
  processador.
- As janelas têm minimizar, maximizar e fechar. A barra inferior lista as abertas.

## Organização

1. Diagnóstico: quatro verificações com marca de estado, texto e uma ação
   principal ao lado do título.
2. "O que está acontecendo?": quatro sintomas em linguagem comum.
3. Ferramentas.
4. Barra: Recuperação, rede, janelas abertas, Voltar ao login, Reiniciar,
   Desligar.

"Desconhecido" e "não verificado" nunca aparecem como "sem problemas". Uma falha
ou um resultado fica na tela até a pessoa agir; não há avisos que somem sozinhos.

## Teclado e leitor de tela

- Tab percorre a janela; F6 alterna com a barra; Alt+F4 pergunta antes de sair.
- Um diálogo que altera algo abre com o foco em Cancelar.
- Todos os controles têm nome. O resultado da verificação é anunciado.
- Orca foi ligado e desligado pela própria tela nas duas sessões.

## Tamanhos conferidos

800×600, 1024×768, 1366×768, 1920×1080 e 1920×1080 a 200%, em português, sem texto
cortado. Em telas estreitas os blocos passam para uma coluna, e a página rola.

## Medidas

Mesma VM (4 processadores virtuais, 4 GB, desenho por software), pacote antigo e
novo.

| Medida | Antes | Depois |
|---|---|---|
| Primeira imagem da janela | 347 ms | 356 ms |
| Diagnóstico completo | 380 ms | 380 ms |
| Processador gasto na abertura | 0,55 s | 0,57 s |
| Memória do programa (PSS) na VM | 186 MB | 82 MB |
| Memória do labwc | 23 MB | 21 MB |
| Processador parado, em 20 s | não medido | 0 |

A primeira imagem ficou 9 ms mais lenta, dentro da variação entre execuções. A
queda de memória vem de desenhar com Cairo em vez do OpenGL por software.

As capturas de antes e depois acompanham a entrega, fora do repositório.
