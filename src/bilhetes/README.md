# Bilhetes

As notas autoadesivas do macOS (Stickies), em PyQt5. Binário: `macbook-bilhetes`. Nome visível pela marca
(`marca.nome('bilhetes', 'Bilhetes')`; na marca `apple`, "Notas Autoadesivas").

- **Cada bilhete é uma janelinha** sem moldura, com sombra e uma faixa fina no alto que só aparece no bilhete
  ativo: caixa de fechar à esquerda, zoom à direita (cresce até caber o texto; de novo, volta). Seis cores do Mac:
  Amarelo, Azul, Verde, Rosa, Roxo e Cinza (⌘1…⌘6). Bilhete ▸ **Flutuar sobre as janelas** (⌥⌘F) e
  **Translúcido** (⌥⌘T); Usar como Padrão (cor, tamanho, fonte e estados dos novos).
- **Duplo clique na faixa recolhe** o bilhete numa linha com o começo do texto (⌘M também); o canto de baixo e as
  bordas redimensionam; arrastar a faixa move (pelo KWin, `startSystemMove`).
- **Texto formatado**: negrito, itálico, sublinhado, tachado, fontes (⌘T), tamanhos, cores, alinhamento, listas com
  marcadores e numeradas, **checklist** (⇧⌘L, clique no quadradinho marca) e imagens coladas, arrastadas ou
  inseridas. Ortografia em português ao digitar, com o `ortografia.py` do Editor de Texto (Hunspell); o dicionário só
  é carregado na primeira tecla digitada.
- **Fechar** pergunta *Salvar… / Apagar / Cancelar*, como no Mac (Salvar… exporta e fecha). Bilhete vazio fecha sem
  perguntar. Apagados ficam **30 dias** em Arquivo ▸ Bilhetes Apagados (Recuperar / Apagar Agora…), depois somem.
- **Arquivo**: Novo Bilhete (⌘N), Importar Texto… (.txt, .md, .html), Exportar Texto… (⌘E: .txt, .md com `[x]`,
  .html com as imagens embutidas), **Exportar Todos para Notas…** (cada bilhete vira uma nota no app Notas, na pasta
  "Bilhetes", com imagens e checklist; sem o Notas, um .html por bilhete numa pasta), Imprimir (⌘P).
- **Janela**: Organizar por Cor / Conteúdo / Data (cascata no canto de cima à esquerda), Expandir / Recolher
  Todos, Trazer Todos para a Frente e a lista dos bilhetes. Encontrar em todos (⌘F, ⌘G).
- **Um processo só** para todos os bilhetes (instância única por `QLocalServer`). Chamar `macbook-bilhetes` de novo
  traz todos para a frente (ou abre um novo, se não houver nenhum); `--novo` abre um bilhete novo.
- **Claro/escuro**: os bilhetes continuam em pastel (no escuro, um tom mais baixo) e o texto fica escuro, legível
  no papel; segue `~/.config/macbook-aparencia` ao vivo.

Dados: `~/.local/share/pomar/bilhetes/` — `indice.json` (posição, tamanho, cor, recolhido, flutuar, translúcido,
datas, marcas da checklist, ordem), um `<id>.html` por bilhete, `imagens/` e `lixeira/`. Gravação automática 0,7 s
depois de digitar, atômica e com `fsync` (o MacBook roda sem bateria). Índice estragado: guarda uma cópia
`.estragado` e refaz a lista pelos `.html`. Ao entrar na sessão, `/etc/xdg/autostart/macbook-bilhetes-sessao.desktop`
roda `macbook-bilhetes --restaurar` (sem bilhetes, não fica nada aberto). O app pede ao KDE para não ser reaberto
pela sessão salva (quem reabre é o autostart) e grava tudo no fim da sessão (SIGTERM / commitData).

Instalar: `sudo bash instalar.sh <usuário>` (remover: `--remover [usuário]`). Testes:
`python3 teste_bilhetes.py [/usr/local/bin/macbook-bilhetes]`.
