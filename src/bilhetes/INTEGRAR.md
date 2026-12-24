# Integrar: Bilhetes (Stickies)

Tudo está em `scripts/remote/arquivos/bilhetes/`. Fora desta pasta nada foi alterado. Testado na VM (instalado
com `instalar.sh`, sessão X11 do usuário teste).

## 1. Marca (pacotes de marca — não editei)

Chave nova `bilhetes` (o app usa `marca.nome('bilhetes', 'Bilhetes')`; o `.desktop` tem `X-Pomar-Nome=bilhetes`):

```
# marca/pomar/nomes  (e o PADRAO de comum/marca.py, que o teste confere igual)
bilhetes=Bilhetes
bilhetes.genero=m
palavras.bilhetes=bilhete;

# marca/apple/nomes
bilhetes=Notas Autoadesivas
bilhetes.genero=f
palavras.bilhetes=stickies;notas autoadesivas;
```

Sem a chave o app já mostra "Bilhetes". Os textos com o nome evitam artigo ("Encerrar Bilhetes" / "Encerrar Notas
Autoadesivas"), porque o nome é plural.

## 2. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (perto do Notas, antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Bilhetes (Stickies): um processo, cada bilhete numa janela; reabre os bilhetes ao entrar na sessão
bash "$ARQ/bilhetes/instalar.sh" "$DESKTOP_USER" || aviso "Bilhetes não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/bilhetes/instalar.sh" --remover "$DESKTOP_USER" || true
```

Sem pacote novo (`python3-pyqt5`; a ortografia usa o `hunspell-pt-br` que o Editor de Texto já instala).

**Autostart** (o instalar.sh já põe; fica só nesta pasta, não em arquivo compartilhado):
`/etc/xdg/autostart/macbook-bilhetes-sessao.desktop` → `Exec=macbook-bilhetes --restaurar`, `NoDisplay=true`,
`X-KDE-autostart-phase=2`. Sem bilhetes gravados o processo sai na hora (não fica residente à toa).

## 3. Apps e Dock (não editei)

`macos/launchpad.py`, dicionário `MAPA` (bloco "Produtividade e Finanças"):

```python
    'macbook-bilhetes.desktop': PRODUTIVIDADE,
```

(O `.desktop` tem `Categories=Office;Utility;`.) Na Dock não entra por padrão, como no Mac.

## 4. Testes (85-testes.sh)

```bash
teste_app "Bilhetes"             bilhetes/teste_bilhetes.py /usr/local/bin/macbook-bilhetes
```

Captura (`--novo` abre um bilhete vazio, que fecha sem perguntar quando o `fechar_novas` fecha a janela):

```bash
  app 47e-bilhetes               macbook-bilhetes --novo
```

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Bilhetes próprios (`macbook-bilhetes`, PyQt5) no lugar de KNotes/Plasma "Notas" | Igual ao Stickies: janelinhas sem moldura com faixa fina, seis cores, recolher na faixa, flutuar e translúcido; o KNotes traz Akonadi e visual do KDE |
| 2026-12-24 | Um processo para todos os bilhetes (instância única por `QLocalServer`) | Leve: ~60 MB de PSS com 6 bilhetes abertos; a ortografia (~35 MB) só carrega na primeira tecla |
| 2026-12-24 | Guardar em `~/.local/share/pomar/bilhetes` como um `.html` por bilhete + `indice.json`, gravação atômica com `fsync` | Fácil de ler e recuperar; queda de energia (MacBook sem bateria) não estraga; índice estragado se refaz pelos `.html` |
| 2026-12-24 | Fechar pergunta Salvar…/Apagar/Cancelar; apagados vão para `lixeira/` por 30 dias | Como no Mac, mas nada some sem volta; bilhete vazio fecha sem perguntar |
| 2026-12-24 | Reabrir pelo autostart `--restaurar` e pedir `RestartNever` à sessão do KDE | Evita abrir duas vezes (sessão salva + autostart); a posição de cada bilhete vem do índice |
| 2026-12-24 | Janela do bilhete no estilo Fusion (os filhos seguem o Kvantum) | O Kvantum do MacTahoe borra o fundo de janelas translúcidas ativas e a margem da sombra virava um retângulo embaçado |
| 2026-12-24 | Quadradinhos da checklist desenhados pelo app; estado guardado no índice (`marcas`) | O Qt 5.15 desenha caixas cruas e o HTML dele não grava o estado da checklist |
| 2026-12-24 | "Exportar Todos para Notas" grava direto no banco do Notas (`Banco` de `macbook-notas`, pasta "Bilhetes") | O Notas usa SQLite em WAL, aceita outro processo gravando; sem o Notas, exporta .html numa pasta |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-stickies', nome='Bilhetes', en='Stickies', pagina='bilhetes',
         papel='Notas Autoadesivas', papel_en='Stickies',
         fontes=['bilhetes'], bin='macbook-bilhetes',
         imagens=['bilhetes', 'bilhetes-escuro', 'bilhetes-fechar'],
         resumo='As notas autoadesivas do macOS: bilhetes coloridos na mesa, cada um na sua janelinha, que voltam quando você entra de novo.',
         resumo_en='The macOS Stickies app: colourful notes on the desktop, each in its own little window, back every time you log in.',
         itens=['Seis cores do Mac (⌘1…⌘6), Flutuar sobre as janelas (⌥⌘F) e Translúcido (⌥⌘T)',
                'Duplo clique na faixa recolhe o bilhete numa linha; o canto muda o tamanho; o zoom cabe todo o texto',
                'Texto formatado: fontes (⌘T), tamanhos, cores, listas, checklist (⇧⌘L) e imagens coladas ou arrastadas',
                'Ortografia em português ao digitar, com sugestões no clique direito',
                'Importar e exportar texto (.txt, .md, .html) e Exportar Todos para o app Notas',
                'Organizar por cor, conteúdo ou data; Expandir e Recolher Todos; tudo gravado sozinho',
                'Fechar pergunta Salvar…/Apagar/Cancelar; os apagados ficam 30 dias em Bilhetes Apagados'],
         itens_en=['The six Mac colours (⌘1…⌘6), Float on Top (⌥⌘F) and Translucent (⌥⌘T)',
                   'Double-click the title strip to collapse a note to one line; resize from the corner; zoom fits all the text',
                   'Rich text: fonts (⌘T), sizes, colours, lists, checklists (⇧⌘L) and pasted or dropped images',
                   'Portuguese spell checking as you type, with suggestions on right-click',
                   'Import and export text (.txt, .md, .html) and Export All to the Notes app',
                   'Arrange by colour, content or date; Expand and Collapse All; everything saves itself',
                   'Closing asks Save…/Delete/Cancel; deleted notes stay 30 days in Deleted Notes'],
         atalhos=[('⌘N', 'novo bilhete', 'new note'), ('⌘W', 'fechar', 'close'),
                  ('⌘E', 'exportar texto', 'export text'), ('⌘1…⌘6', 'cores', 'colours'),
                  ('⌥⌘F', 'flutuar sobre as janelas', 'float on top'), ('⌥⌘T', 'translúcido', 'translucent'),
                  ('⌘M', 'recolher / expandir', 'collapse / expand'), ('⌘T', 'fontes', 'fonts'),
                  ('⌘B / ⌘I / ⌘U', 'negrito / itálico / sublinhado', 'bold / italic / underline'),
                  ('⇧⌘7 / ⇧⌘9 / ⇧⌘L', 'marcadores / numerada / checklist', 'bullets / numbered / checklist'),
                  ('⌘F / ⌘G', 'encontrar / seguinte', 'find / next'), ('⌘P', 'imprimir', 'print')]),
```

Capturas para a página (tiradas na VM; trocar pelas do MacBook quando houver):
`capturas/apps/bilhetes.png` (claro), `capturas/apps/bilhetes-escuro.png`, `capturas/apps/bilhetes-fechar.png`
(o diálogo Salvar…/Apagar/Cancelar). Na VM ficaram em `/tmp/bil-claro.png`, `/tmp/bil-escuro.png`,
`/tmp/bil-fechar.png`, `/tmp/bil-menu-fonte.png` (a sessão é compartilhada: outras janelas aparecem atrás).

## 7. EQUIVALENCIAS (macOS → Pomar)

publico/docs/EQUIVALENCIAS.md:

| No macOS | No Pomar OS | Observação |
|---|---|---|
| Notas Autoadesivas (Stickies) | [**Bilhetes**](apps/bilhetes.md) | bilhetes coloridos na mesa, recolher, flutuar, translúcido; exporta para o Notas |
| Stickies ▸ Janela ▸ Flutuar sobre as janelas | Bilhete ▸ Flutuar sobre as janelas (⌥⌘F) | no Mac fica no menu Janela; aqui, no menu Bilhete |
| Stickies ▸ Arquivo ▸ Exportar Tudo para Notas | Arquivo ▸ Exportar Todos para Notas… | vão para a pasta "Bilhetes" do Notas |

publico/docs/EQUIVALENCES.en.md:

| On macOS | On Pomar OS | Notes |
|---|---|---|
| Stickies | [**Bilhetes**](apps/bilhetes.en.md) (Stickies) | colourful notes on the desktop, collapse, float on top, translucent; exports to Notes |
| Stickies ▸ Window ▸ Float on Top | Bilhete ▸ Flutuar sobre as janelas (⌥⌘F) | in the Note menu instead of Window |
| Stickies ▸ File ▸ Export All to Notes | Arquivo ▸ Exportar Todos para Notas… | into a "Bilhetes" folder in Notas |

## 8. Limitações

- Sem RTF/RTFD (importa e exporta .txt, .md e .html); sem "Copiar Estilo/Colar Estilo" nem régua.
- Os atalhos na barra de menus global aparecem como "Ctrl+…" (é o applet do Plasma que desenha; igual aos outros apps).
- O diálogo de fechar é uma janela de diálogo comum (não uma "folha" presa ao bilhete).
- Flutuar troca a flag `WindowStaysOnTopHint` e reabre a janela (pisca uma vez).
