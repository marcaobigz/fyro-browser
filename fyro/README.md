# Fyro Browser

Navegador da BigZ Studio feito sobre o [ungoogled-chromium](https://github.com/ungoogled-software/ungoogled-chromium-windows) para Windows.

- **Escudo nativo**: bloqueio de anúncios e rastreadores dentro do navegador, com motor em Rust (`escudo-rust`, feito com o adblock-rust). As listas se atualizam sozinhas uma vez por dia. Também esconde os espaços de anúncio e pode ser desligado por site.
- **Painel do Fyro**: um botão na barra abre o painel lateral com escudo, modos, jogo, memória por aba e o relatório do que você economizou.
- **Golpes**: avisa antes de abrir um site da lista Bizu Golpes BR e envia denúncias anônimas (só o domínio e o que você escreveu).
- **Modos**: Default, Gamer, Clean e Work, cada um com a sua cor. O Gamer limita a rede e, com um jogo aberto em tela cheia, baixa a prioridade, põe um teto de CPU nas abas e deixa os downloads em espera.
- **Economia**: abas paradas dormem e liberam memória.
- **Atualização automática**: o Fyro procura versões novas nos Releases deste repositório a cada 6 horas, baixa e instala. Depois é só reiniciar.

## Instalar

Baixe `fyro_<versão>_instalador_x64.exe` na página de [Releases](https://github.com/marcaobigz/fyro-browser/releases). Ele instala na sua pasta de usuário e não pede administrador. O instalador ainda não é assinado, então o Windows pode mostrar o aviso do SmartScreen: clique em "Mais informações" e depois em "Executar assim mesmo".

## Como compilar

| Pasta | O que tem |
| --- | --- |
| `compilar.py` | Baixa o código do ungoogled-chromium, aplica o Fyro e compila |
| `bizu/aplicar.py` | Todas as mudanças no código do Chromium (marca, ícones, modos, escudo, traduções) |
| `bizu/empacotar.py` | Monta o zip e o instalador em `saida/` |
| `escudo-rust/` | Motor do escudo (`fyro_escudo.dll`); `baixar_listas.py` baixa as listas |
| `bizu/nativo/`, `bizu/nativo.py` | Ferramentas nativas: painel, abas dormindo, jogo, aviso de golpe e o escudo dentro das páginas |
| `painel-nativo/` | Páginas do painel (`chrome://fyro`) e do aviso de golpe |
| `testes/` | Testes automáticos (modos, abas, escudo, atualização) |

Precisa de Windows, Visual Studio 2022 ou mais novo com o SDK do Windows, Python 3 e Rust, e cerca de 100 GB livres. Uma compilação completa leva várias horas.

## Versões

O número segue o Chromium, com a revisão do Fyro no fim: o Fyro 1.1 é `159.0.8154.5802` (Chromium 159.0.8154.58, revisão 2). Cada Release usa a tag `v<número completo>`, que é o que o atualizador compara.

## Licença

O código do Fyro é MPL-2.0. O Chromium e o ungoogled-chromium têm as próprias licenças (BSD e outras).
