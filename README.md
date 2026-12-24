🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Bilhetes

As notas autoadesivas do macOS: bilhetes coloridos na mesa, cada um na sua janelinha, que voltam quando você entra de novo.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Bilhetes](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/bilhetes.webp)

## O que faz

- Seis cores do Mac (⌘1…⌘6), Flutuar sobre as janelas (⌥⌘F) e Translúcido (⌥⌘T)
- Duplo clique na faixa recolhe o bilhete numa linha; o canto muda o tamanho; o zoom cabe todo o texto
- Texto formatado: fontes (⌘T), tamanhos, cores, listas, checklist (⇧⌘L) e imagens coladas ou arrastadas
- Ortografia em português ao digitar, com sugestões no clique direito
- Importar e exportar texto (.txt, .md, .html) e Exportar Todos para o app Notas
- Organizar por cor, conteúdo ou data; Expandir e Recolher Todos; tudo gravado sozinho
- Fechar pergunta Salvar…/Apagar/Cancelar; os apagados ficam 30 dias em Bilhetes Apagados

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘N | novo bilhete |
| ⌘W | fechar |
| ⌘E | exportar texto |
| ⌘1…⌘6 | cores |
| ⌥⌘F | flutuar sobre as janelas |
| ⌥⌘T | translúcido |
| ⌘M | recolher / expandir |
| ⌘T | fontes |
| ⌘B / ⌘I / ⌘U | negrito / itálico / sublinhado |
| ⇧⌘7 / ⇧⌘9 / ⇧⌘L | marcadores / numerada / checklist |
| ⌘F / ⌘G | encontrar / seguinte |
| ⌘P | imprimir |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

