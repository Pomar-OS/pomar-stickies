#!/usr/bin/env python3
"""Bilhetes: o app de notas autoadesivas do macOS (Stickies), cada bilhete na sua janelinha.

- Cada bilhete é uma janela pequena, sem moldura, com uma faixa fina no alto (fechar à esquerda, zoom à direita),
  nas seis cores do Mac (Amarelo, Azul, Verde, Rosa, Roxo, Cinza). Bilhete ▸ Flutuar sobre as janelas e
  Translúcido. Duplo clique na faixa recolhe o bilhete numa linha com o começo do texto; o canto redimensiona.
- Texto formatado: negrito, itálico, sublinhado, fontes, tamanhos, cores, listas, checklist e imagens coladas ou
  arrastadas; ortografia (Hunspell, a mesma do Editor de Texto) se estiver instalada.
- Um processo só para todos os bilhetes. Tudo é gravado sozinho em ~/.local/share/pomar/bilhetes (um .html por
  bilhete e indice.json com posição, tamanho, cor e estado) e volta ao entrar na sessão (--restaurar).
- Fechar um bilhete pergunta Salvar… / Apagar / Cancelar, como no Mac. Apagados ficam 30 dias em
  Arquivo ▸ Bilhetes Apagados (lixeira/), depois somem.
- Arquivo ▸ Importar Texto…, Exportar Texto… (⌘E) e Exportar Todos para Notas (no app Notas, pasta Bilhetes;
  sem o Notas, numa pasta). Janela ▸ Organizar por Cor / Conteúdo / Data, Expandir / Recolher Todos.
"""
import base64
import html as H
import json
import os
import re
import signal
import sys
import threading
import time
import uuid
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(AQUI, '..', 'comum'), '/usr/local/share/pomar/editor', os.path.join(AQUI, '..', 'editor')):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
try:
    import macmenu
except ImportError:
    macmenu = None
try:
    import marca
except ImportError:
    marca = None
try:
    import som                        # comum/som.py: sons do sistema (Ajustes ▸ Som)
except ImportError:
    som = None
if som:
    som.ligar_beep()                  # QApplication.beep() toca o som de alerta escolhido
try:
    import ortografia as O
except ImportError:
    O = None

from PyQt5.QtCore import QEvent, QFileSystemWatcher, QPoint, QPointF, QRect, QRectF, QSize, QTimer, QUrl, Qt  # noqa: E402
from PyQt5.QtGui import (QBrush, QColor, QCursor, QFont, QFontDatabase, QFontMetrics, QIcon, QImage,  # noqa: E402
                         QKeySequence, QPainter, QPalette, QPen, QPixmap, QPolygonF, QRegion, QSyntaxHighlighter, QTextBlockFormat,
                         QTextCharFormat, QTextCursor, QTextDocument, QTextImageFormat, QTextListFormat)
from PyQt5.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QColorDialog, QDialog, QFileDialog,  # noqa: E402
                             QFontDialog, QHBoxLayout, QStyleFactory, QInputDialog, QLabel, QListWidget, QListWidgetItem,
                             QMainWindow, QMenu, QMessageBox, QPushButton, QTextEdit, QVBoxLayout, QWidget)

__version__ = '1.0.0'
APP_ID = 'macbook-bilhetes'
DIAS_LIXO = 30
M = 14            # margem transparente em volta do bilhete (a sombra, e por onde também se redimensiona)
FAIXA = 18        # altura da faixa do título
CAIXA = 9         # lado das caixinhas de fechar e de zoom
MIN_L, MIN_A = 130, 70
PADRAO_L, PADRAO_A = 260, 220
DY_SOMBRA = 3
# As cores do Stickies: (id, nome, corpo, faixa)
CORES = [('amarelo', 'Amarelo', '#FEF49C', '#F7E77C'), ('azul', 'Azul', '#ADF4FF', '#90E4F4'),
         ('verde', 'Verde', '#B2FFA1', '#97EF86'), ('rosa', 'Rosa', '#FFC7C7', '#F6ADB1'),
         ('roxo', 'Roxo', '#B6CAFF', '#9DB2F6'), ('cinza', 'Cinza', '#EEEEEE', '#DADADA')]
COR = {c[0]: c for c in CORES}
ORDEM_COR = {c[0]: i for i, c in enumerate(CORES)}
# Cores de texto que se leem bem nos tons pastel
CORES_TEXTO = [('Preto', '#1D1D1F'), ('Vermelho', '#D70015'), ('Laranja', '#C93400'), ('Verde', '#248A3D'),
               ('Azul', '#0040DD'), ('Roxo', '#8944AB'), ('Cinza', '#6E6E73')]
TEXTO = '#1D1D1F'
TAMANHOS = [9, 10, 11, 12, 14, 18, 24, 36, 48]
FAMILIAS = ['Inter', 'SF Pro Text', 'Helvetica Neue', 'Ubuntu', 'Noto Sans', 'DejaVu Sans', 'Liberation Serif',
            'DejaVu Serif', 'Noto Serif', 'Ubuntu Mono', 'DejaVu Sans Mono', 'Comic Neue', 'URW Bookman']
TAM_PADRAO = 10.5   # pt: ~14 px a 96 ppp, como o Helvetica 12 do Mac
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
IMG = re.compile(r'src="(imagens/[0-9a-f]+\.png)"')


def nome_app():
    return marca.nome('bilhetes', 'Bilhetes') if marca else 'Bilhetes'


def servidor():
    return os.environ.get('MACBOOK_BILHETES_SERVIDOR') or f'{APP_ID}-{os.getuid()}'


def dir_dados():
    d = os.environ.get('POMAR_BILHETES_DADOS')
    if not d:
        base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        d = os.path.join(base, 'pomar', 'bilhetes')
    return d


def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


def tons(cor, escuro=None):
    """(corpo, faixa) da cor. No escuro o pastel fica um pouco mais baixo, para não ofuscar; o texto segue escuro."""
    _, _, corpo, faixa = COR.get(cor, CORES[0])
    corpo, faixa = QColor(corpo), QColor(faixa)
    if tema_escuro() if escuro is None else escuro:
        corpo, faixa = corpo.darker(109), faixa.darker(110)
    return corpo, faixa


def primeira_linha(texto):
    for l in (texto or '').split('\n'):
        l = l.replace('\ufffc', '').replace('\u2029', '').strip()
        if l:
            return l[:200]
    return ''


def gravar_atomico(caminho, dados):
    """Grava num .tmp, fsync e troca: uma queda de energia no meio não estraga o que já estava gravado."""
    tmp = caminho + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(dados.encode('utf-8') if isinstance(dados, str) else dados)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, caminho)


# ---------------------------------------------------------------- armazenamento

class Armazem:
    """indice.json (posição, tamanho, cor, estado de cada bilhete), um <id>.html por bilhete, imagens/ e lixeira/."""

    def __init__(self, pasta=None):
        self.dir = pasta or dir_dados()
        self.imagens = os.path.join(self.dir, 'imagens')
        self.lixo = os.path.join(self.dir, 'lixeira')
        for d in (self.dir, self.imagens, self.lixo):
            os.makedirs(d, exist_ok=True)
        self.indice = os.path.join(self.dir, 'indice.json')

    def novo_sistema(self):
        return not os.path.exists(self.indice)

    def carregar(self):
        """(bilhetes, padrão). Índice estragado: guarda uma cópia e refaz pelos .html que existirem."""
        dados = {}
        try:
            with open(self.indice, encoding='utf-8') as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                raise ValueError
        except FileNotFoundError:
            dados = {}
        except (OSError, ValueError):
            try:
                os.replace(self.indice, self.indice + '.estragado')
            except OSError:
                pass
            dados = {}
        lista = [b for b in dados.get('bilhetes', []) if isinstance(b, dict) and b.get('id')]
        vistos = {b['id'] for b in lista}
        # .html sem entrada no índice (queda entre gravar o texto e o índice): volta com o tamanho padrão
        for n in sorted(os.listdir(self.dir)):
            if n.endswith('.html') and n[:-5] not in vistos:
                i = n[:-5]
                t = os.path.getmtime(os.path.join(self.dir, n))
                lista.append(dict(id=i, cor='amarelo', x=None, y=None, w=PADRAO_L, h=PADRAO_A, criado=t, editado=t))
        lista = [b for b in lista if os.path.exists(self.caminho(b['id']))]
        for b in lista:
            normalizar(b)
        padrao = dados.get('padrao') if isinstance(dados.get('padrao'), dict) else {}
        return lista, padrao

    def gravar_indice(self, bilhetes, padrao=None):
        d = {'versao': 1, 'padrao': padrao or {}, 'bilhetes': bilhetes}
        gravar_atomico(self.indice, json.dumps(d, ensure_ascii=False, indent=1))

    def caminho(self, ident):
        return os.path.join(self.dir, ident + '.html')

    def ler_html(self, ident):
        try:
            with open(self.caminho(ident), encoding='utf-8') as f:
                return f.read()
        except OSError:
            return ''

    def gravar_html(self, ident, html):
        gravar_atomico(self.caminho(ident), html)

    def guardar_imagem(self, img):
        """QImage → imagens/<id>.png (no máximo 1600 px). Devolve o nome relativo usado no HTML."""
        if img.width() > 1600:
            img = img.scaledToWidth(1600, Qt.SmoothTransformation)
        nome = uuid.uuid4().hex[:16] + '.png'
        tmp = os.path.join(self.imagens, nome + '.tmp')
        img.save(tmp, 'PNG')
        os.replace(tmp, os.path.join(self.imagens, nome))
        return 'imagens/' + nome

    # ---------- lixeira (30 dias)
    def para_lixeira(self, meta, agora=None):
        ident = meta['id']
        m = dict(meta, apagado=agora or time.time())
        try:
            os.replace(self.caminho(ident), os.path.join(self.lixo, ident + '.html'))
        except FileNotFoundError:
            gravar_atomico(os.path.join(self.lixo, ident + '.html'), '')
        gravar_atomico(os.path.join(self.lixo, ident + '.json'), json.dumps(m, ensure_ascii=False))

    def lixeira(self):
        """[meta com 'apagado' e 'texto'], os mais recentes primeiro."""
        r = []
        for n in os.listdir(self.lixo):
            if not n.endswith('.json'):
                continue
            try:
                with open(os.path.join(self.lixo, n), encoding='utf-8') as f:
                    m = json.load(f)
            except (OSError, ValueError):
                continue
            if not isinstance(m, dict):
                continue
            m['id'] = n[:-5]
            try:
                with open(os.path.join(self.lixo, n[:-5] + '.html'), encoding='utf-8') as f:
                    m['texto'] = texto_do_html(f.read())
            except OSError:
                m['texto'] = ''
            r.append(m)
        r.sort(key=lambda m: -float(m.get('apagado') or 0))
        return r

    def recuperar(self, ident):
        """Volta da lixeira; devolve o meta (sem 'apagado') ou None."""
        j = os.path.join(self.lixo, ident + '.json')
        try:
            with open(j, encoding='utf-8') as f:
                m = json.load(f)
        except (OSError, ValueError):
            return None
        try:
            os.replace(os.path.join(self.lixo, ident + '.html'), self.caminho(ident))
        except FileNotFoundError:
            self.gravar_html(ident, '')
        os.remove(j)
        m.pop('apagado', None)
        m.pop('texto', None)
        m['id'] = ident
        return normalizar(m)

    def destruir(self, ident):
        for ext in ('.json', '.html'):
            try:
                os.remove(os.path.join(self.lixo, ident + ext))
            except OSError:
                pass

    def expirar(self, agora=None, dias=DIAS_LIXO):
        """Apaga de vez o que está na lixeira há mais de 30 dias e as imagens que ninguém mais usa."""
        limite = (agora or time.time()) - dias * 86400
        velhos = [m['id'] for m in self.lixeira() if float(m.get('apagado') or 0) < limite]
        for i in velhos:
            self.destruir(i)
        self.limpar_imagens()
        return len(velhos)

    def limpar_imagens(self):
        usadas = set()
        for pasta in (self.dir, self.lixo):
            for n in os.listdir(pasta):
                if n.endswith('.html'):
                    try:
                        with open(os.path.join(pasta, n), encoding='utf-8') as f:
                            usadas.update(os.path.basename(x) for x in IMG.findall(f.read()))
                    except OSError:
                        pass
        agora = time.time()
        for n in os.listdir(self.imagens):
            p = os.path.join(self.imagens, n)
            # imagem recém-colada pode ainda não estar no .html gravado: só some depois de 1 dia sem uso
            if n not in usadas and agora - os.path.getmtime(p) > 86400:
                try:
                    os.remove(p)
                except OSError:
                    pass


def normalizar(b):
    b.setdefault('cor', 'amarelo')
    if b['cor'] not in COR:
        b['cor'] = 'amarelo'
    for k, v in (('w', PADRAO_L), ('h', PADRAO_A)):
        try:
            b[k] = max(MIN_L if k == 'w' else MIN_A, int(b.get(k) or v))
        except (TypeError, ValueError):
            b[k] = v
    for k in ('x', 'y'):
        try:
            b[k] = None if b.get(k) is None else int(b[k])
        except (TypeError, ValueError):
            b[k] = None
    for k in ('recolhido', 'flutuar', 'translucido'):
        b[k] = bool(b.get(k))
    agora = time.time()
    b.setdefault('criado', agora)
    b.setdefault('editado', b['criado'])
    if not isinstance(b.get('marcas'), list):
        b['marcas'] = []
    return b


def texto_do_html(html):
    d = QTextDocument()
    d.setHtml(html or '')
    return d.toPlainText()


# ---------------------------------------------------------------- ortografia (opcional)

ORTO = {'obj': None, 'carregando': False, 'esperando': []}


def ortografia(callback):
    """Carrega o Hunspell uma vez, numa linha à parte (o dicionário leva ~1 s); sem ele, nada acontece."""
    if O is None or os.environ.get('MACBOOK_BILHETES_SEM_ORTOGRAFIA'):
        return
    if ORTO['obj']:
        callback(ORTO['obj'])
        return
    if ORTO['obj'] is False:
        return
    ORTO['esperando'].append(callback)
    if ORTO['carregando']:
        return
    ORTO['carregando'] = True
    caixa = {}
    t = threading.Thread(target=lambda: caixa.update(o=O.Ortografia.carregar()), daemon=True)
    t.start()

    def ver():
        if t.is_alive():
            QTimer.singleShot(150, ver)
            return
        ORTO['obj'] = caixa.get('o') or False
        for cb in ORTO['esperando']:
            if ORTO['obj']:
                cb(ORTO['obj'])
        ORTO['esperando'] = []
    QTimer.singleShot(150, ver)


class Sublinhado(QSyntaxHighlighter):
    def __init__(self, doc, ort):
        super().__init__(doc)
        self.ort = ort
        self.fmt = QTextCharFormat()
        self.fmt.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
        self.fmt.setUnderlineColor(QColor('#FF3B30'))

    def highlightBlock(self, texto):
        if self.ort and len(texto) < 20000:
            for ini, tam, _ in self.ort.erros(texto):
                self.setFormat(ini, tam, self.fmt)


# ---------------------------------------------------------------- o texto do bilhete

class Texto(QTextEdit):
    def __init__(self, bilhete):
        super().__init__()
        self.bilhete = bilhete
        self.sublinhado = None
        self.setAcceptRichText(True)
        self.setFrameStyle(0)
        # sem folha de estilo no QTextEdit (ela trocaria o estilo dos quadradinhos); só na barra de rolagem
        self.verticalScrollBar().setStyleSheet(
            'QScrollBar:vertical{background:transparent;width:8px;margin:2px 1px 14px 0;}'
            'QScrollBar::handle:vertical{background:rgba(0,0,0,0.28);border-radius:3px;min-height:24px;}'
            'QScrollBar::add-line,QScrollBar::sub-line{height:0;}'
            'QScrollBar::add-page,QScrollBar::sub-page{background:transparent;}')
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.viewport().setAutoFillBackground(False)
        self.setAutoFillBackground(False)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.document().setDocumentMargin(5)
        self.document().setIndentWidth(18)     # recuo das listas como no Mac (o do Qt é 40 px)
        self.document().setBaseUrl(QUrl.fromLocalFile(bilhete.app.arm.dir.rstrip('/') + '/'))
        f = QApplication.font()
        f.setPointSizeF(TAM_PADRAO)
        self.document().setDefaultFont(f)


    def cores(self, corpo, faixa):
        p = self.palette()
        self.corpo_cor = corpo
        p.setColor(QPalette.Base, QColor(0, 0, 0, 0))
        p.setColor(QPalette.Window, QColor(0, 0, 0, 0))
        p.setColor(QPalette.Text, QColor(TEXTO))
        p.setColor(QPalette.Highlight, faixa.darker(118))
        p.setColor(QPalette.HighlightedText, QColor(TEXTO))
        p.setColor(QPalette.Link, QColor('#0040DD'))
        self.setPalette(p)
        self.viewport().setPalette(p)

    # ---------- checklist: o estado não vai no HTML do Qt; guardamos [[bloco, 1|2]] no índice
    def marcas(self):
        out, b = [], self.document().begin()
        while b.isValid():
            m = b.blockFormat().marker()
            if m != QTextBlockFormat.MarkerType.NoMarker:
                out.append([b.blockNumber(), 2 if m == QTextBlockFormat.MarkerType.Checked else 1])
            b = b.next()
        return out

    def aplicar_marcas(self, marcas):
        for n, v in marcas or []:
            b = self.document().findBlockByNumber(int(n))
            if b.isValid() and b.textList():
                bf = b.blockFormat()
                bf.setMarker(QTextBlockFormat.MarkerType.Checked if v == 2 else QTextBlockFormat.MarkerType.Unchecked)
                QTextCursor(b).setBlockFormat(bf)

    def paintEvent(self, e):
        """Por cima dos quadradinhos crus do Qt, os nossos: cantos arredondados e o visto."""
        super().paintEvent(e)
        doc = self.document()
        lay = doc.documentLayout()
        dy = self.verticalScrollBar().value()
        alto = self.viewport().height()
        p = None
        b = self.cursorForPosition(QPoint(4, 2)).block()
        while b.isValid():
            r = lay.blockBoundingRect(b).translated(0, -dy)
            if r.top() > alto:
                break
            m = b.blockFormat().marker()
            if b.textList() and m != QTextBlockFormat.MarkerType.NoMarker and r.bottom() >= 0:
                if p is None:
                    p = QPainter(self.viewport())
                    p.setRenderHint(QPainter.Antialiasing)
                cr = self.cursorRect(QTextCursor(b))
                lado = max(10.0, min(14.0, cr.height() * 0.72))
                x1 = cr.left() - 3
                tampa = QRectF(x1 - lado - 8, cr.top(), lado + 8, cr.height())
                p.fillRect(tampa, getattr(self, 'corpo_cor', QColor('#FEF49C')))
                q = QRectF(x1 - lado - 2, cr.center().y() - lado / 2 + 0.5, lado, lado)
                if m == QTextBlockFormat.MarkerType.Checked:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(0, 0, 0, 150))
                    p.drawRoundedRect(q, 3.2, 3.2)
                    pen = QPen(QColor(255, 255, 255, 245), 1.7)
                    pen.setCapStyle(Qt.RoundCap)
                    pen.setJoinStyle(Qt.RoundJoin)
                    p.setPen(pen)
                    x, y, t = q.left(), q.top(), lado
                    p.drawPolyline(QPolygonF([QPointF(x + t * .26, y + t * .53), QPointF(x + t * .43, y + t * .70),
                                              QPointF(x + t * .75, y + t * .33)]))
                else:
                    p.setPen(QPen(QColor(0, 0, 0, 115), 1.1))
                    p.setBrush(QColor(255, 255, 255, 80))
                    p.drawRoundedRect(q.adjusted(0.5, 0.5, -0.5, -0.5), 3.2, 3.2)
            b = b.next()
        if p is not None:
            p.end()

    def _marcador_em(self, pos):
        c = self.cursorForPosition(pos)
        b = c.block()
        if not b.textList() or b.blockFormat().marker() == QTextBlockFormat.MarkerType.NoMarker:
            return None
        inicio = self.cursorRect(QTextCursor(b)).left()
        return b if pos.x() < inicio - 1 else None

    def alternar_marca(self, b):
        bf = b.blockFormat()
        marcado = bf.marker() == QTextBlockFormat.MarkerType.Checked
        bf.setMarker(QTextBlockFormat.MarkerType.Unchecked if marcado else QTextBlockFormat.MarkerType.Checked)
        QTextCursor(b).setBlockFormat(bf)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            b = self._marcador_em(e.pos())
            if b is not None:
                self.alternar_marca(b)
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not e.buttons():
            self.viewport().setCursor(Qt.PointingHandCursor if self._marcador_em(e.pos()) is not None
                                      else Qt.IBeamCursor)
        super().mouseMoveEvent(e)

    def keyPressEvent(self, e):
        if ORTO['obj'] is None:
            self.bilhete.app.ligar_ortografia()   # o dicionário (~35 MB) só entra quando alguém escreve
        c = self.textCursor()
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and c.block().textList() and not e.modifiers() & Qt.ShiftModifier:
            if not c.block().text().strip():
                # Enter numa linha vazia da lista encerra a lista, como no Mac
                lst = c.block().textList()
                lst.remove(c.block())
                bf = c.blockFormat()
                bf.setIndent(0)
                bf.setMarker(QTextBlockFormat.MarkerType.NoMarker)
                c.setBlockFormat(bf)
                return
            tinha = c.block().blockFormat().marker()
            super().keyPressEvent(e)
            if tinha != QTextBlockFormat.MarkerType.NoMarker:
                c = self.textCursor()
                bf = c.blockFormat()
                bf.setMarker(QTextBlockFormat.MarkerType.Unchecked)
                c.setBlockFormat(bf)
            return
        super().keyPressEvent(e)

    # ---------- imagens coladas ou arrastadas
    def canInsertFromMimeData(self, m):
        return m.hasImage() or m.hasUrls() or super().canInsertFromMimeData(m)

    def insertFromMimeData(self, m):
        if m.hasImage():
            img = QImage(m.imageData())
            if not img.isNull():
                self.inserir_imagem(img)
                return
        if m.hasUrls():
            imgs = [QImage(u.toLocalFile()) for u in m.urls() if u.isLocalFile()]
            imgs = [i for i in imgs if not i.isNull()]
            if imgs:
                for i in imgs:
                    self.inserir_imagem(i)
                return
            if not m.hasText():
                self.textCursor().insertText(' '.join(u.toString() for u in m.urls()))
                return
        super().insertFromMimeData(m)

    def inserir_imagem(self, img):
        nome = self.bilhete.app.arm.guardar_imagem(img)
        larg = max(40, min(img.width(), self.viewport().width() - 18 if self.isVisible() else 220))
        f = QTextImageFormat()
        f.setName(nome)
        f.setWidth(larg)
        f.setHeight(img.height() * larg / max(1, img.width()))
        self.textCursor().insertImage(f)
        return nome

    # ---------- menu do botão direito (com sugestões de ortografia)
    def _menu(self, pos):
        c = self.cursorForPosition(pos)
        if not self.textCursor().hasSelection():
            self.setTextCursor(c)
        m = macmenu.menu_texto(self) if macmenu and hasattr(macmenu, 'menu_texto') else self.createStandardContextMenu()
        ort = ORTO['obj'] if self.sublinhado else None
        if ort and O:
            cw, palavra = self._palavra(c)
            if cw is not None and not ort.correta(palavra):
                primeiro = m.actions()[0] if m.actions() else None
                novos = []
                for s in ort.sugestoes(palavra) or []:
                    a = QAction(s, m)
                    a.triggered.connect(lambda _=False, s=s, cw=cw: cw.insertText(s))
                    novos.append(a)
                if not novos:
                    a = QAction('Nenhuma Sugestão', m)
                    a.setEnabled(False)
                    novos.append(a)
                a = QAction('Aprender Ortografia', m)
                a.triggered.connect(lambda _=False, p=palavra: (ort.aprender(p), self.sublinhado.rehighlight()))
                novos.append(a)
                sep = QAction(m)
                sep.setSeparator(True)
                novos.append(sep)
                m.insertActions(primeiro, novos)
        f = getattr(m, 'mostrar', None)
        f(self.mapToGlobal(pos)) if f else m.exec_(self.mapToGlobal(pos))

    def _palavra(self, c):
        c = QTextCursor(c)
        bloco, pos = c.block().text(), c.positionInBlock()
        for m in O.PALAVRA.finditer(bloco):
            if m.start() <= pos <= m.end():
                c.setPosition(c.block().position() + m.start())
                c.setPosition(c.block().position() + m.end(), QTextCursor.KeepAnchor)
                return c, m.group(0)
        return None, ''

    def verificar(self, ort):
        if ort and self.sublinhado is None:
            self.sublinhado = Sublinhado(self.document(), ort)
        elif not ort and self.sublinhado is not None:
            self.sublinhado.setDocument(None)
            self.sublinhado = None


# ---------------------------------------------------------------- a janela do bilhete

class Grip(QWidget):
    """O canto de redimensionar (três riscos na diagonal, como no Stickies)."""

    def __init__(self, bilhete, pai):
        super().__init__(pai)
        self.bilhete = bilhete
        self.setFixedSize(14, 14)
        self.setCursor(Qt.SizeFDiagCursor)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        _, faixa = tons(self.bilhete.meta['cor'])
        p.setPen(QPen(faixa.darker(150), 1))
        for d in (4, 8, 12):
            p.drawLine(QPointF(13 - d + 0.5, 12.5), QPointF(12.5, 13 - d + 0.5))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.bilhete.redimensionar(Qt.RightEdge | Qt.BottomEdge, e.globalPos())

    def mouseMoveEvent(self, e):
        self.bilhete.arrastando(e.globalPos())

    def mouseReleaseEvent(self, e):
        self.bilhete.soltar()


class Corpo(QWidget):
    """Desenha a sombra, o papel e a faixa; cuida de mover, recolher, fechar, zoom e redimensionar pelas bordas."""

    def __init__(self, bilhete):
        super().__init__(bilhete)
        self.b = bilhete
        self.setMouseTracking(True)
        self.sobre = None         # 'fechar' | 'zoom' | None
        self.apertado = None
        self.inicio = None

    def nota(self):
        return QRectF(M, M, self.width() - 2 * M, self.height() - 2 * M)

    def caixa_fechar(self):
        r = self.nota()
        return QRectF(r.left() + 6, r.top() + (FAIXA - CAIXA) / 2, CAIXA, CAIXA)

    def caixa_zoom(self):
        r = self.nota()
        return QRectF(r.right() - 6 - CAIXA, r.top() + (FAIXA - CAIXA) / 2, CAIXA, CAIXA)

    def faixa_visivel(self):
        return self.b.isActiveWindow() or self.b.meta['recolhido'] or self.b.forcar_faixa

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.nota()
        corpo, faixa = tons(self.b.meta['cor'])
        ativo = self.b.isActiveWindow()
        escuro = tema_escuro()
        # sombra em camadas, só fora do papel (o translúcido não escurece)
        p.save()
        p.setClipRegion(QRegion(self.rect()).subtracted(QRegion(r.toRect())))
        p.setPen(Qt.NoPen)
        forte = (14 if ativo else 8) + (5 if escuro else 0)
        for i in range(M, 0, -1):
            a = int(forte * (1 - i / (M + 1)) ** 2.2)
            if a <= 0:
                continue
            p.setBrush(QColor(0, 0, 0, a))
            p.drawRoundedRect(r.adjusted(-i, -i + DY_SOMBRA, i, i + DY_SOMBRA), 3 + i, 3 + i)
        p.restore()
        # papel
        p.setPen(Qt.NoPen)
        p.setBrush(corpo)
        p.drawRoundedRect(r, 3, 3)
        if self.faixa_visivel():
            f = QRectF(r.left(), r.top(), r.width(), FAIXA)
            p.save()
            p.setClipRect(f)
            p.setBrush(faixa)
            p.drawRoundedRect(r, 3, 3)
            p.restore()
            p.setPen(QPen(faixa.darker(112), 1))
            p.drawLine(QPointF(r.left(), r.top() + FAIXA - 0.5), QPointF(r.right(), r.top() + FAIXA - 0.5))
            self._caixas(p, faixa)
            if self.b.meta['recolhido']:
                self._titulo(p, r)
        # contorno fino (separa o bilhete de um fundo da mesma cor)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 60 if escuro else 38), 1))
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)

    def _caixas(self, p, faixa):
        borda = faixa.darker(165)
        for nome, c in (('fechar', self.caixa_fechar()), ('zoom', self.caixa_zoom())):
            c = c.adjusted(0.5, 0.5, -0.5, -0.5)
            if self.apertado == nome:
                p.setBrush(faixa.darker(130))
            elif self.sobre == nome:
                p.setBrush(faixa.lighter(112))
            else:
                p.setBrush(Qt.NoBrush)
            p.setPen(QPen(borda, 1))
            p.drawRect(c)
            if nome == 'fechar' and self.sobre == 'fechar':
                p.setPen(QPen(borda.darker(120), 1.1))
                p.drawLine(c.topLeft() + QPointF(2, 2), c.bottomRight() - QPointF(2, 2))
                p.drawLine(c.topRight() + QPointF(-2, 2), c.bottomLeft() + QPointF(2, -2))
            elif nome == 'zoom':
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(c.left(), c.top(), 4.5, 4.5))

    def _titulo(self, p, r):
        f = QFont(QApplication.font())
        f.setPixelSize(11)
        f.setWeight(QFont.Medium)
        p.setFont(f)
        p.setPen(QColor(0, 0, 0, 170))
        x0 = self.caixa_fechar().right() + 8
        x1 = self.caixa_zoom().left() - 8
        t = QFontMetrics(f).elidedText(self.b.titulo() or ' ', Qt.ElideRight, int(x1 - x0))
        p.drawText(QRectF(x0, r.top(), x1 - x0, FAIXA - 1), Qt.AlignVCenter | Qt.AlignLeft, t)

    # ---------- onde está o ponteiro
    def bordas(self, pos):
        r = self.nota()
        x, y = pos.x(), pos.y()
        e = Qt.Edges()
        if x < r.left() + 2:
            e |= Qt.LeftEdge
        elif x > r.right() - 2:
            e |= Qt.RightEdge
        if not self.b.meta['recolhido']:
            if y < r.top() + 1:
                e |= Qt.TopEdge
            elif y > r.bottom() - 2:
                e |= Qt.BottomEdge
        return e

    def zona(self, pos):
        if self.faixa_visivel() and self.caixa_fechar().adjusted(-3, -4, 3, 4).contains(QPointF(pos)):
            return 'fechar'
        if self.faixa_visivel() and self.caixa_zoom().adjusted(-3, -4, 3, 4).contains(QPointF(pos)):
            return 'zoom'
        if int(self.bordas(pos)):
            return 'borda'
        r = self.nota()
        if r.top() <= pos.y() < r.top() + FAIXA:
            return 'faixa'
        return None

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            if self.apertado == 'faixa' and self.inicio is not None and \
                    (e.globalPos() - self.inicio).manhattanLength() > 3:
                self.apertado = None
                self.b.mover(e.globalPos(), self.inicio)
            else:
                self.b.arrastando(e.globalPos())
            return
        z = self.zona(e.pos())
        sobre = z if z in ('fechar', 'zoom') else None
        if sobre != self.sobre:
            self.sobre = sobre
            self.update()
        bd = self.bordas(e.pos()) if z == 'borda' else Qt.Edges()
        cur = Qt.ArrowCursor
        if bd in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            cur = Qt.SizeFDiagCursor
        elif bd in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            cur = Qt.SizeBDiagCursor
        elif bd & (Qt.LeftEdge | Qt.RightEdge):
            cur = Qt.SizeHorCursor
        elif bd & (Qt.TopEdge | Qt.BottomEdge):
            cur = Qt.SizeVerCursor
        self.setCursor(cur)

    def leaveEvent(self, e):
        if self.sobre:
            self.sobre = None
            self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.b.isActiveWindow() is False:
            self.b.activateWindow()
        z = self.zona(e.pos())
        self.apertado, self.inicio = z, e.globalPos()
        if z == 'borda':
            self.b.redimensionar(self.bordas(e.pos()), e.globalPos())
        elif z is None and not self.b.meta['recolhido']:
            self.b.texto.setFocus()
        self.update()

    def mouseReleaseEvent(self, e):
        z, self.apertado = self.apertado, None
        self.b.soltar()
        if z in ('fechar', 'zoom') and self.zona(e.pos()) == z:
            QTimer.singleShot(0, self.b.fechar if z == 'fechar' else self.b.zoom)
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.zona(e.pos()) == 'faixa':
            self.apertado = None
            self.b.alternar_recolher()


ESTILO_JANELA = {}


class Bilhete(QMainWindow):
    def __init__(self, app, meta, html=''):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint |
                         (Qt.WindowStaysOnTopHint if meta.get('flutuar') else Qt.Widget))
        self.app = app
        self.meta = meta
        self.forcar_faixa = False
        self._antes_zoom = None
        self._resize = None
        self._move = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        # O Kvantum (MacTahoe) borra o fundo de janelas translúcidas ativas: na margem da sombra isso vira um
        # retângulo embaçado. A janela em si usa o Fusion (os filhos continuam no estilo do sistema).
        if ESTILO_JANELA.get('s') is None:
            ESTILO_JANELA['s'] = QStyleFactory.create('Fusion')
        if ESTILO_JANELA['s'] is not None:
            self.setStyle(ESTILO_JANELA['s'])
        self.corpo = Corpo(self)
        self.setCentralWidget(self.corpo)
        lay = QVBoxLayout(self.corpo)
        lay.setContentsMargins(M + 1, M + FAIXA, M + 1, M + 2)
        lay.setSpacing(0)
        self.texto = Texto(self)
        lay.addWidget(self.texto)
        self.grip = Grip(self, self.corpo)
        self.carregar(html, meta.get('marcas'))
        self.texto.textChanged.connect(self._mudou)
        self.timer = QTimer(self, singleShot=True, interval=700)
        self.timer.timeout.connect(self.gravar)
        self.menus = montar_menus(self)
        self.menuBar().setVisible(False)    # com o menu global ela vai para a barra; sem ele, não ocupa o bilhete
        self.aplicar_cor()
        self.setWindowOpacity(0.78 if meta['translucido'] else 1.0)
        self.aplicar_geometria()
        if ORTO['obj']:
            self.texto.verificar(ORTO['obj'])
        self.atualizar_titulo()

    # ---------- texto
    def carregar(self, html, marcas):
        d = self.texto.document()
        d.blockSignals(True)
        if html:
            d.setHtml(html)
        self.texto.aplicar_marcas(marcas)
        d.blockSignals(False)
        d.setModified(False)
        d.clearUndoRedoStacks()

    def html(self):
        return self.texto.toHtml()

    def titulo(self):
        return primeira_linha(self.texto.toPlainText())

    def atualizar_titulo(self):
        """O título da janela é a primeira linha (aparece no Alt+Tab e em Janela), como no Mac."""
        t = self.titulo()[:60] or 'Bilhete'
        if t != self.windowTitle():
            self.setWindowTitle(t)

    def vazio(self):
        t = self.texto.toPlainText().replace('\ufffc', '').strip()
        return not t and not IMG.search(self.html())

    def _mudou(self):
        if self.texto.document().isModified():
            self.timer.start()
            if self.meta['recolhido']:
                self.corpo.update()

    def gravar(self):
        """Grava o texto (se mudou) e marca o índice para gravar."""
        self.timer.stop()
        if not self.texto.document().isModified():
            return False
        self.app.arm.gravar_html(self.meta['id'], self.html())
        self.meta['marcas'] = self.texto.marcas()
        self.meta['editado'] = time.time()
        self.texto.document().setModified(False)
        self.atualizar_titulo()
        self.app.indice_mudou()
        return True

    # ---------- geometria
    def aplicar_geometria(self):
        m = self.meta
        if m['x'] is None or m['y'] is None:
            m['x'], m['y'] = self.app.lugar_novo(m['w'], m['h'])
        x, y = self.app.na_tela(m['x'], m['y'], m['w'])
        m['x'], m['y'] = x, y
        a = FAIXA if m['recolhido'] else m['h']
        self.texto.setVisible(not m['recolhido'])
        self.grip.setVisible(not m['recolhido'])
        self.setMinimumSize(MIN_L + 2 * M, (FAIXA if m['recolhido'] else MIN_A) + 2 * M)
        self.setGeometry(x - M, y - M, m['w'] + 2 * M, a + 2 * M)
        self._grip()

    def _grip(self):
        self.grip.move(self.corpo.width() - M - self.grip.width() - 1, self.corpo.height() - M - self.grip.height() - 1)
        self.grip.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._grip()
        w, h = self.width() - 2 * M, self.height() - 2 * M
        if w != self.meta['w'] or (not self.meta['recolhido'] and h != self.meta['h']):
            self.meta['w'] = w
            if not self.meta['recolhido']:
                self.meta['h'] = h
            self.app.indice_mudou()

    def moveEvent(self, e):
        super().moveEvent(e)
        x, y = self.x() + M, self.y() + M
        if (x, y) != (self.meta['x'], self.meta['y']):
            self.meta['x'], self.meta['y'] = x, y
            self.app.indice_mudou()

    def mover(self, glob, inicio):
        h = self.windowHandle()
        if h is not None and QApplication.platformName() == 'xcb' and h.startSystemMove():
            return
        self._move = (inicio, self.pos())

    def redimensionar(self, bordas, glob):
        h = self.windowHandle()
        if h is not None and QApplication.platformName() == 'xcb' and h.startSystemResize(bordas):
            return
        self._resize = (bordas, glob, self.geometry())

    def arrastando(self, glob):
        """Plano B, sem o gerenciador de janelas (e nos testes): move e redimensiona à mão."""
        if self._move:
            ini, pos = self._move
            self.move(pos + glob - ini)
        elif self._resize:
            bd, ini, g = self._resize
            d = glob - ini
            g = QRect(g)
            if bd & Qt.RightEdge:
                g.setRight(g.right() + d.x())
            if bd & Qt.LeftEdge:
                g.setLeft(min(g.left() + d.x(), g.right() - self.minimumWidth()))
            if bd & Qt.BottomEdge:
                g.setBottom(g.bottom() + d.y())
            if bd & Qt.TopEdge:
                g.setTop(min(g.top() + d.y(), g.bottom() - self.minimumHeight()))
            g.setWidth(max(g.width(), self.minimumWidth()))
            g.setHeight(max(g.height(), self.minimumHeight()))
            self.setGeometry(g)

    def soltar(self):
        self._move = self._resize = None

    # ---------- estados
    def alternar_recolher(self, v=None):
        v = (not self.meta['recolhido']) if v is None else bool(v)
        if v == self.meta['recolhido']:
            return
        self.gravar()
        self.meta['recolhido'] = v
        self._antes_zoom = None
        self.aplicar_geometria()
        if not v:
            self.texto.setFocus()
        self.corpo.update()
        self.app.indice_mudou()
        self.atualizar_menus()

    def zoom(self):
        """Caixa da direita: aumenta até caber todo o texto; de novo, volta ao tamanho anterior."""
        if self.meta['recolhido']:
            self.alternar_recolher(False)
            return
        if self._antes_zoom:
            w, h = self._antes_zoom
            self._antes_zoom = None
        else:
            self._antes_zoom = (self.meta['w'], self.meta['h'])
            d = self.texto.document().clone()
            w = max(self.meta['w'], min(480, int(d.idealWidth()) + 30))
            d.setTextWidth(w - 4)
            ag = self.app.area()
            h = int(d.size().height()) + FAIXA + 14
            h = max(MIN_A, min(h, ag.bottom() - self.meta['y'] - 8))
        self.meta['w'], self.meta['h'] = w, h
        self.aplicar_geometria()
        self.app.indice_mudou()

    def definir_cor(self, cor):
        if cor in COR and cor != self.meta['cor']:
            self.meta['cor'] = cor
            self.aplicar_cor()
            self.app.indice_mudou()
        self.atualizar_menus()

    def aplicar_cor(self):
        corpo, faixa = tons(self.meta['cor'])
        self.texto.cores(corpo, faixa)
        self.corpo.update()
        self.grip.update()

    def definir_flutuar(self, v):
        v = bool(v)
        self.meta['flutuar'] = v
        g, vis = self.geometry(), self.isVisible()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, v)
        self.setGeometry(g)
        if vis:
            self.show()
            self.raise_()
            self.activateWindow()
        self.app.indice_mudou()
        self.atualizar_menus()

    def definir_translucido(self, v):
        self.meta['translucido'] = bool(v)
        self.setWindowOpacity(0.78 if v else 1.0)
        self.app.indice_mudou()
        self.atualizar_menus()

    def atualizar_menus(self):
        a = getattr(self, 'acoes', {})
        if 'flutuar' in a:
            a['flutuar'].setChecked(self.meta['flutuar'])
            a['translucido'].setChecked(self.meta['translucido'])
            a['recolher'].setText('Expandir Bilhete' if self.meta['recolhido'] else 'Recolher Bilhete')
            a['cor:' + self.meta['cor']].setChecked(True)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange:
            self.corpo.update()
            if self.isActiveWindow():
                self.app.ativo = self
            else:
                self.gravar()

    def fechar(self):
        self.app.fechar(self)

    def closeEvent(self, e):
        """Fechar pela barra/atalho do sistema: o mesmo diálogo do Mac. Ao sair do app, só grava."""
        if self.app.saindo:
            self.gravar()
            e.accept()
            return
        e.ignore()
        if veio_do_cmd_q(e):
            QTimer.singleShot(0, self.app.sair)   # ⌘Q encerra o app e guarda todos os bilhetes, sem perguntar
            return
        QTimer.singleShot(0, self.fechar)

    # ---------- formatação
    def cursor(self):
        return self.texto.textCursor()

    def formatar(self, f):
        c = self.cursor()
        if not c.hasSelection():
            self.texto.mergeCurrentCharFormat(f)
        else:
            c.mergeCharFormat(f)
        self.texto.setFocus()

    def negrito(self):
        f = QTextCharFormat()
        f.setFontWeight(QFont.Normal if self.texto.fontWeight() > QFont.Normal else QFont.Bold)
        self.formatar(f)

    def italico(self):
        f = QTextCharFormat()
        f.setFontItalic(not self.texto.fontItalic())
        self.formatar(f)

    def sublinhado(self):
        f = QTextCharFormat()
        f.setFontUnderline(not self.texto.fontUnderline())
        self.formatar(f)

    def tachado(self):
        f = QTextCharFormat()
        f.setFontStrikeOut(not self.cursor().charFormat().fontStrikeOut())
        self.formatar(f)

    def tamanho_atual(self):
        f = self.cursor().charFormat().font()
        if f.pointSizeF() > 0:
            return f.pointSizeF()
        if f.pixelSize() > 0:
            return f.pixelSize() * 0.75
        return TAM_PADRAO

    def tamanho(self, pt):
        f = QTextCharFormat()
        f.setFontPointSize(max(6, min(144, pt)))
        self.formatar(f)

    def tamanho_relativo(self, passo):
        t = self.tamanho_atual()
        if passo > 0:
            t = next((x for x in TAMANHOS if x > t + 0.01), t + 12)
        else:
            t = next((x for x in reversed(TAMANHOS) if x < t - 0.01), max(6, t - 1))
        self.tamanho(t)

    def familia(self, nome):
        f = QTextCharFormat()
        f.setFontFamily(nome)
        self.formatar(f)

    def mostrar_fontes(self):
        f, ok = QFontDialog.getFont(self.cursor().charFormat().font(), self, 'Fontes',
                                    QFontDialog.DontUseNativeDialog)
        if ok:
            c = QTextCharFormat()
            c.setFont(f)
            self.formatar(c)

    def cor_texto(self, cor):
        if cor is None:     # Automática: volta à cor do bilhete
            c = self.cursor()
            if not c.hasSelection():
                f = self.texto.currentCharFormat()
                f.clearForeground()
                self.texto.setCurrentCharFormat(f)
                return
            ini, fim = c.selectionStart(), c.selectionEnd()
            pos = ini
            while pos < fim:
                k = QTextCursor(self.texto.document())
                k.setPosition(pos)
                k.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                f = k.charFormat()
                f.clearForeground()
                k.setCharFormat(f)
                pos += 1
            return
        f = QTextCharFormat()
        f.setForeground(QColor(cor))
        self.formatar(f)

    def mostrar_cores(self):
        c = QColorDialog.getColor(self.texto.textColor(), self, 'Cores', QColorDialog.DontUseNativeDialog)
        if c.isValid():
            self.cor_texto(c.name())

    def alinhar(self, a):
        self.texto.setAlignment(a)

    def lista(self, estilo):
        """estilo: 'marcadores', 'numerada', 'checklist' ou None (tira da lista)."""
        c = self.cursor()
        c.beginEditBlock()
        atual = c.currentList()
        if estilo is None or (atual and estilo == 'checklist' and
                              c.blockFormat().marker() != QTextBlockFormat.MarkerType.NoMarker):
            ini, fim = c.selectionStart(), c.selectionEnd()
            b = self.texto.document().findBlock(ini)
            while b.isValid() and b.position() <= fim:
                if b.textList():
                    b.textList().remove(b)
                bf = b.blockFormat()
                bf.setIndent(0)
                bf.setMarker(QTextBlockFormat.MarkerType.NoMarker)
                QTextCursor(b).setBlockFormat(bf)
                b = b.next()
            c.endEditBlock()
            return
        lf = QTextListFormat()
        lf.setStyle(QTextListFormat.ListDecimal if estilo == 'numerada' else QTextListFormat.ListDisc)
        lf.setIndent(1)
        if atual:
            atual.setFormat(lf)
        else:
            c.createList(lf)
        ini, fim = c.selectionStart(), c.selectionEnd()
        b = self.texto.document().findBlock(ini)
        while b.isValid() and b.position() <= fim:
            bf = b.blockFormat()
            bf.setMarker(QTextBlockFormat.MarkerType.Unchecked if estilo == 'checklist'
                         else QTextBlockFormat.MarkerType.NoMarker)
            QTextCursor(b).setBlockFormat(bf)
            b = b.next()
        c.endEditBlock()

    def inserir_imagem_de_arquivo(self):
        p = self.app.escolher_abrir('Inserir Imagem', 'Imagens (*.png *.jpg *.jpeg *.gif *.webp *.bmp)')
        for c in p:
            img = QImage(c)
            if not img.isNull():
                self.texto.inserir_imagem(img)

    def imprimir(self):
        try:
            from PyQt5.QtPrintSupport import QPrintDialog, QPrinter
        except ImportError:
            return
        pr = QPrinter(QPrinter.HighResolution)
        if QPrintDialog(pr, self).exec_() == QDialog.Accepted:
            self.texto.document().print_(pr)


def veio_do_cmd_q(e):
    """O keyd entrega ⌘Q como Alt+F4, e o KWin o transforma no mesmo pedido de fechar do botão vermelho. A diferença
    é o teclado: no ⌘Q o Alt (ou o ⌘, que chega como Ctrl) ainda está apertado quando o pedido chega."""
    if not e.spontaneous():
        return False
    return bool(QApplication.queryKeyboardModifiers() & (Qt.AltModifier | Qt.ControlModifier))


# ---------------------------------------------------------------- menus (a barra de menus global do Plasma)

def montar_menus(b):
    app = b.app
    b.acoes = {}

    def acao(menu, nome, atalho, f, marcavel=False, chave=None):
        a = QAction(nome, b)
        if atalho:
            a.setShortcuts([QKeySequence(x) for x in (atalho if isinstance(atalho, (list, tuple)) else [atalho])])
            a.setShortcutContext(Qt.WindowShortcut)
        a.setCheckable(marcavel)
        a.triggered.connect(lambda *_: f())
        menu.addAction(a)
        b.addAction(a)
        if chave:
            b.acoes[chave] = a
        return a
    T = b.texto
    mb = b.menuBar()
    m = mb.addMenu('Arquivo')
    acao(m, 'Novo Bilhete', 'Ctrl+N', lambda: app.novo(perto=b))
    acao(m, 'Fechar', 'Ctrl+W', b.fechar)
    m.addSeparator()
    acao(m, 'Importar Texto…', None, lambda: app.importar())
    acao(m, 'Exportar Texto…', 'Ctrl+E', lambda: app.exportar_texto(b))
    acao(m, 'Exportar Todos para Notas…', None, app.exportar_para_notas)
    m.addSeparator()
    acao(m, 'Bilhetes Apagados…', None, app.mostrar_lixeira)
    m.addSeparator()
    acao(m, 'Imprimir…', 'Ctrl+P', b.imprimir)
    m.addSeparator()
    acao(m, f'Encerrar {nome_app()}', 'Ctrl+Q', app.sair)

    m = mb.addMenu('Editar')
    acao(m, 'Desfazer', 'Ctrl+Z', T.undo)
    acao(m, 'Refazer', 'Ctrl+Shift+Z', T.redo)
    m.addSeparator()
    acao(m, 'Recortar', ['Ctrl+X', 'Shift+Delete'], T.cut)
    acao(m, 'Copiar', ['Ctrl+C', 'Ctrl+Insert'], T.copy)
    acao(m, 'Colar', ['Ctrl+V', 'Shift+Insert'], T.paste)
    acao(m, 'Colar e Adequar Estilo', 'Ctrl+Alt+Shift+V',
         lambda: T.textCursor().insertText(QApplication.clipboard().text()))
    acao(m, 'Apagar', None, lambda: T.textCursor().removeSelectedText())
    acao(m, 'Selecionar Tudo', 'Ctrl+A', T.selectAll)
    m.addSeparator()
    acao(m, 'Inserir Imagem…', None, b.inserir_imagem_de_arquivo)
    m.addSeparator()
    e = m.addMenu('Encontrar')
    acao(e, 'Encontrar…', 'Ctrl+F', app.encontrar)
    acao(e, 'Encontrar Seguinte', 'Ctrl+G', lambda: app.encontrar_seguinte(True))
    acao(e, 'Encontrar Anterior', 'Ctrl+Shift+G', lambda: app.encontrar_seguinte(False))
    o = m.addMenu('Ortografia e Gramática')
    a = acao(o, 'Verificar Ortografia ao Digitar', None, app.alternar_ortografia, marcavel=True, chave='ortografia')
    a.setChecked(app.ort_ligada())
    if O is None or not O.dicionario():
        a.setEnabled(False)

    m = mb.addMenu('Fonte')
    acao(m, 'Mostrar Fontes…', 'Ctrl+T', b.mostrar_fontes)
    fam = m.addMenu('Família')
    banco = set(QFontDatabase().families())
    for n in [QApplication.font().family()] + FAMILIAS:
        if n in banco and not any(x.text() == n for x in fam.actions()):
            acao(fam, n, None, lambda n=n: b.familia(n))
    m.addSeparator()
    acao(m, 'Negrito', 'Ctrl+B', b.negrito)
    acao(m, 'Itálico', 'Ctrl+I', b.italico)
    acao(m, 'Sublinhado', 'Ctrl+U', b.sublinhado)
    acao(m, 'Tachado', None, b.tachado)
    m.addSeparator()
    acao(m, 'Maior', ['Ctrl++', 'Ctrl+='], lambda: b.tamanho_relativo(1))
    acao(m, 'Menor', 'Ctrl+-', lambda: b.tamanho_relativo(-1))
    tm = m.addMenu('Tamanho')
    for t in TAMANHOS:
        acao(tm, f'{t} pt', None, lambda t=t: b.tamanho(t))
    m.addSeparator()
    ct = m.addMenu('Cor do Texto')
    acao(ct, 'Automática', None, lambda: b.cor_texto(None))
    ct.addSeparator()
    for n, c in CORES_TEXTO:
        acao(ct, n, None, lambda c=c: b.cor_texto(c))
    acao(m, 'Mostrar Cores…', 'Ctrl+Shift+C', b.mostrar_cores)
    m.addSeparator()
    tx = m.addMenu('Texto')
    acao(tx, 'Alinhar à Esquerda', 'Ctrl+{', lambda: b.alinhar(Qt.AlignLeft | Qt.AlignAbsolute))
    acao(tx, 'Centralizar', 'Ctrl+|', lambda: b.alinhar(Qt.AlignHCenter))
    acao(tx, 'Justificar', None, lambda: b.alinhar(Qt.AlignJustify))
    acao(tx, 'Alinhar à Direita', 'Ctrl+}', lambda: b.alinhar(Qt.AlignRight | Qt.AlignAbsolute))
    li = m.addMenu('Listas')
    acao(li, 'Lista com Marcadores', 'Ctrl+Shift+7', lambda: b.lista('marcadores'))
    acao(li, 'Lista Numerada', 'Ctrl+Shift+9', lambda: b.lista('numerada'))
    acao(li, 'Checklist', 'Ctrl+Shift+L', lambda: b.lista('checklist'))
    li.addSeparator()
    acao(li, 'Sem Lista', None, lambda: b.lista(None))

    m = mb.addMenu('Bilhete')
    acao(m, 'Flutuar sobre as janelas', 'Ctrl+Alt+F', lambda: b.definir_flutuar(not b.meta['flutuar']),
         marcavel=True, chave='flutuar')
    acao(m, 'Translúcido', 'Ctrl+Alt+T', lambda: b.definir_translucido(not b.meta['translucido']),
         marcavel=True, chave='translucido')
    m.addSeparator()
    acao(m, 'Recolher Bilhete', 'Ctrl+M', b.alternar_recolher, chave='recolher')
    acao(m, 'Zoom', None, b.zoom)
    m.addSeparator()
    acao(m, 'Usar como Padrão', None, lambda: app.usar_como_padrao(b))

    m = mb.addMenu('Cor')
    g = QActionGroup(b)
    for i, (ident, nome, *_r) in enumerate(CORES):
        a = acao(m, nome, f'Ctrl+{i + 1}', lambda c=ident: b.definir_cor(c), marcavel=True, chave='cor:' + ident)
        g.addAction(a)

    m = mb.addMenu('Janela')
    acao(m, 'Minimizar', None, b.showMinimized)
    m.addSeparator()
    org = m.addMenu('Organizar por')
    acao(org, 'Cor', None, lambda: app.organizar('cor'))
    acao(org, 'Conteúdo', None, lambda: app.organizar('conteudo'))
    acao(org, 'Data', None, lambda: app.organizar('data'))
    m.addSeparator()
    acao(m, 'Expandir Todos', None, lambda: app.recolher_todos(False))
    acao(m, 'Recolher Todos', None, lambda: app.recolher_todos(True))
    m.addSeparator()
    acao(m, 'Trazer Todos para a Frente', None, app.trazer_todos)
    m.addSeparator()
    b.m_janela = m
    m.aboutToShow.connect(lambda: app.encher_janela(b))
    b.atualizar_menus()
    return mb


# ---------------------------------------------------------------- Bilhetes Apagados

class Lixeira(QDialog):
    def __init__(self, app):
        super().__init__(None, Qt.Dialog)
        self.app = app
        self.setWindowTitle('Bilhetes Apagados')
        self.resize(420, 360)
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        t = QLabel('Os bilhetes apagados ficam aqui por 30 dias; depois somem de vez.')
        t.setWordWrap(True)
        t.setStyleSheet('color: palette(mid);')
        v.addWidget(t)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QListWidget.ExtendedSelection)
        self.lista.itemDoubleClicked.connect(lambda *_: self.recuperar())
        v.addWidget(self.lista, 1)
        h = QHBoxLayout()
        self.b_apagar = QPushButton('Apagar Agora…')
        self.b_apagar.clicked.connect(self.apagar)
        h.addWidget(self.b_apagar)
        h.addStretch(1)
        f = QPushButton('Fechar')
        f.clicked.connect(self.close)
        h.addWidget(f)
        self.b_rec = QPushButton('Recuperar')
        self.b_rec.setDefault(True)
        self.b_rec.clicked.connect(self.recuperar)
        h.addWidget(self.b_rec)
        v.addLayout(h)
        self.encher()

    def encher(self):
        self.lista.clear()
        for m in self.app.arm.lixeira():
            corpo, _ = tons(m.get('cor'), False)
            quando = datetime.fromtimestamp(float(m.get('apagado') or 0)).strftime('%d/%m/%Y %H:%M')
            it = QListWidgetItem(f'{primeira_linha(m.get("texto")) or "Bilhete vazio"}\napagado em {quando}')
            it.setData(Qt.UserRole, m['id'])
            px = QImage(14, 14, QImage.Format_ARGB32)
            px.fill(corpo)
            it.setIcon(QIcon(QPixmap.fromImage(px)))
            self.lista.addItem(it)
        vazio = self.lista.count() == 0
        self.b_rec.setEnabled(not vazio)
        self.b_apagar.setEnabled(not vazio)

    def ids(self):
        return [i.data(Qt.UserRole) for i in self.lista.selectedItems()]

    def recuperar(self):
        for i in self.ids():
            self.app.recuperar(i)
        self.encher()

    def apagar(self):
        ids = self.ids()
        if ids and self.app.confirmar('Apagar de vez?', f'{len(ids)} bilhete(s) serão apagados para sempre. '
                                      'Não dá para desfazer.', 'Apagar'):
            for i in ids:
                self.app.arm.destruir(i)
            self.app.arm.limpar_imagens()
            self.encher()


# ---------------------------------------------------------------- o app

class App:
    """Um processo para todos os bilhetes: guarda a lista, o índice e os comandos que valem para todos."""

    def __init__(self, arm=None):
        self.arm = arm or Armazem()
        self.janelas = []
        self.ativo = None
        self.saindo = False
        self.busca = ''
        self.lixeira_dlg = None
        self.timer = QTimer(singleShot=True, interval=400)
        self.timer.timeout.connect(self.gravar_indice)
        self.expira = QTimer(interval=6 * 3600 * 1000)
        self.expira.timeout.connect(lambda: self.arm.expirar())
        self.expira.start()
        self.metas, self.padrao = self.arm.carregar()
        self.watch = QFileSystemWatcher()
        if os.path.isdir(CFG_DIR):
            self.watch.addPath(CFG_DIR)
        if os.path.exists(APARENCIA):
            self.watch.addPath(APARENCIA)
        self.watch.directoryChanged.connect(lambda *_: self._tema())
        self.watch.fileChanged.connect(lambda *_: self._tema())
        self._escuro = tema_escuro()

    # ---------- abrir
    def restaurar(self):
        """Abre todos os bilhetes gravados, na ordem de empilhamento (o de cima por último)."""
        self.arm.expirar()
        for m in sorted(self.metas, key=lambda m: m.get('z', 0)):
            self._abrir(m, self.arm.ler_html(m['id']))
        return self.janelas

    def _abrir(self, meta, html=''):
        b = Bilhete(self, meta, html)
        self.janelas.append(b)
        b.show()
        return b

    def novo(self, html='', texto=None, perto=None, cor=None, mostrar=True):
        p = self.padrao
        meta = normalizar(dict(id=uuid.uuid4().hex[:16], cor=cor or p.get('cor', 'amarelo'),
                               w=p.get('w', PADRAO_L), h=p.get('h', PADRAO_A), x=None, y=None,
                               flutuar=p.get('flutuar', False), translucido=p.get('translucido', False),
                               criado=time.time()))
        if perto is not None:
            meta['x'], meta['y'] = perto.meta['x'] + 24, perto.meta['y'] + 24
        else:
            meta['x'], meta['y'] = self.lugar_novo(meta['w'], meta['h'])
        self.metas.append(meta)
        if texto is not None and not html:
            html = '<p>' + H.escape(texto).replace('\n', '<br>') + '</p>'
        self.arm.gravar_html(meta['id'], '')
        b = Bilhete(self, meta, '')
        if not html and p.get('fonte'):
            f = QFont()
            if f.fromString(p['fonte']):
                cf = QTextCharFormat()
                cf.setFont(f)
                b.texto.setCurrentCharFormat(cf)
        if html:
            b.carregar(html, None)
            b.texto.document().setModified(True)
            b.gravar()
        self.janelas.append(b)
        if mostrar:
            b.show()
            b.raise_()
            b.activateWindow()
            b.texto.setFocus()
        self.indice_mudou()
        return b

    def boas_vindas(self):
        n = nome_app()
        b = self.novo(html=f'<p><b>{H.escape(n)}</b></p><p>Use os bilhetes para guardar lembretes, listas e ideias '
                      'à vista na mesa. Eles são gravados sozinhos e voltam quando você entrar de novo.</p>'
                      '<p>Duplo clique na faixa de cima recolhe o bilhete; o canto de baixo muda o tamanho; '
                      'o menu Cor troca a cor.</p>')
        return b

    def area(self, b=None):
        s = None
        if b is not None and b.windowHandle() is not None:
            s = b.windowHandle().screen()
        s = s or QApplication.primaryScreen()
        return s.availableGeometry() if s else QRect(0, 0, 1280, 800)

    def lugar_novo(self, w, h):
        """Como no Mac: em cascata a partir do canto de cima à esquerda, sem cair em cima de outro."""
        ag = self.area()
        x, y = ag.left() + 40, ag.top() + 40
        ocupados = {(m['x'], m['y']) for m in self.metas if m.get('x') is not None}
        while (x, y) in ocupados:
            x, y = x + 24, y + 24
            if y + h > ag.bottom() or x + w > ag.right():
                x, y = ag.left() + 40 + (x % 97), ag.top() + 40
                break
        return x, y

    def na_tela(self, x, y, w):
        """Bilhete que ficou fora da tela (outro monitor, resolução nova) volta para dentro."""
        telas = [s.availableGeometry() for s in QApplication.screens()] or [self.area()]
        for g in telas:
            if g.adjusted(-w + 40, 0, -40, -FAIXA).contains(x, y):
                return x, y
        g = telas[0]
        return min(max(x, g.left()), g.right() - w), min(max(y, g.top()), g.bottom() - 60)

    # ---------- gravar
    def indice_mudou(self):
        self.timer.start()

    def gravar_indice(self):
        self.timer.stop()
        vivos = {id(b.meta) for b in self.janelas}
        self.metas = [m for m in self.metas if id(m) in vivos]
        for z, b in enumerate(self.empilhamento()):
            b.meta['z'] = z
        self.arm.gravar_indice(self.metas, self.padrao)

    def empilhamento(self):
        """Janelas de baixo para cima (a ordem em que foram trazidas à frente)."""
        return sorted(self.janelas, key=lambda b: b.meta.get('z', 0))

    def gravar_tudo(self):
        for b in list(self.janelas):
            b.gravar()
        self.gravar_indice()

    # ---------- fechar e apagar
    def perguntar_fechar(self, b):
        """'salvar' | 'apagar' | 'cancelar' (os testes trocam esta função)."""
        cx = QMessageBox(b)
        cx.setIcon(QMessageBox.Warning)
        cx.setWindowTitle(nome_app())
        cx.setText('Deseja salvar o conteúdo deste bilhete antes de fechá-lo?')
        cx.setInformativeText('Se apagar, ele fica 30 dias em Arquivo ▸ Bilhetes Apagados.')
        s = cx.addButton('Salvar…', QMessageBox.AcceptRole)
        a = cx.addButton('Apagar', QMessageBox.DestructiveRole)
        c = cx.addButton('Cancelar', QMessageBox.RejectRole)
        cx.setDefaultButton(s)
        cx.setEscapeButton(c)
        cx.exec_()
        return {id(s): 'salvar', id(a): 'apagar'}.get(id(cx.clickedButton()), 'cancelar')

    def fechar(self, b):
        b.gravar()
        if b.vazio():
            self._remover(b, lixeira=False)
            return 'vazio'
        r = self.perguntar_fechar(b)
        if r == 'cancelar':
            return r
        if r == 'salvar' and not self.exportar_texto(b):
            return 'cancelar'
        self._remover(b, lixeira=True)
        return r

    def _remover(self, b, lixeira=True):
        b.timer.stop()
        if lixeira:
            self.arm.para_lixeira(b.meta)
        else:
            try:
                os.remove(self.arm.caminho(b.meta['id']))   # vazio: nada a guardar
            except OSError:
                pass
        if b in self.janelas:
            self.janelas.remove(b)
        if self.ativo is b:
            self.ativo = None
        self.gravar_indice()
        b.saindo_ok = True
        b.hide()
        b.deleteLater()
        if not self.janelas and not self.saindo and not getattr(self, 'manter_vivo', False):
            QTimer.singleShot(0, QApplication.quit)

    def recuperar(self, ident):
        m = self.arm.recuperar(ident)
        if not m:
            return None
        self.metas.append(m)
        b = self._abrir(m, self.arm.ler_html(ident))
        b.raise_()
        self.gravar_indice()
        return b

    def mostrar_lixeira(self):
        if self.lixeira_dlg is None:
            self.lixeira_dlg = Lixeira(self)
        self.lixeira_dlg.encher()
        self.lixeira_dlg.show()
        self.lixeira_dlg.raise_()
        self.lixeira_dlg.activateWindow()
        return self.lixeira_dlg

    # ---------- diálogos (os testes trocam estas funções)
    def escolher_salvar(self, titulo, sugestao, filtro):
        c, _ = QFileDialog.getSaveFileName(None, titulo, sugestao, filtro)
        return c

    def escolher_abrir(self, titulo, filtro):
        c, _ = QFileDialog.getOpenFileNames(None, titulo, os.path.expanduser('~'), filtro)
        return c

    def escolher_pasta(self, titulo):
        return QFileDialog.getExistingDirectory(None, titulo, os.path.expanduser('~/Documentos'))

    def avisar(self, titulo, texto):
        QMessageBox.information(self.ativo, titulo, texto)

    def confirmar(self, titulo, texto, botao):
        cx = QMessageBox(QMessageBox.Warning, titulo, texto, QMessageBox.NoButton, self.ativo)
        ok = cx.addButton(botao, QMessageBox.DestructiveRole)
        cx.addButton('Cancelar', QMessageBox.RejectRole)
        cx.exec_()
        return cx.clickedButton() is ok

    # ---------- importar e exportar
    def exportar_texto(self, b, caminho=None):
        """.txt, .md (com [x]) ou .html (imagens embutidas). Devolve o caminho ou None."""
        b.gravar()
        nome = re.sub(r'[\\/:*?"<>|\n]+', ' ', b.titulo())[:60].strip() or 'Bilhete'
        if caminho is None:
            caminho = self.escolher_salvar('Exportar Texto', os.path.join(os.path.expanduser('~/Documentos')
                                           if os.path.isdir(os.path.expanduser('~/Documentos'))
                                           else os.path.expanduser('~'), nome + '.txt'),
                                           'Texto (*.txt);;Markdown (*.md);;Página HTML (*.html)')
        if not caminho:
            return None
        gravar_atomico(caminho, conteudo_exportado(b, caminho, self.arm))
        return caminho

    def importar(self, caminhos=None):
        caminhos = caminhos or self.escolher_abrir('Importar Texto', 'Texto (*.txt *.md *.markdown *.html *.htm)')
        novos = []
        for c in caminhos or []:
            try:
                with open(c, encoding='utf-8', errors='replace') as f:
                    bruto = f.read()
            except OSError:
                continue
            d = QTextDocument()
            ext = os.path.splitext(c)[1].lower()
            if ext in ('.md', '.markdown'):
                d.setMarkdown(bruto)
            elif ext in ('.html', '.htm'):
                d.setHtml(bruto)
            else:
                d.setPlainText(bruto)
            b = self.novo(html=d.toHtml(), perto=novos[-1] if novos else None)
            # marcas de checklist que o Markdown trouxe
            marcas, blk = [], d.begin()
            while blk.isValid():
                mk = blk.blockFormat().marker()
                if mk != QTextBlockFormat.MarkerType.NoMarker:
                    marcas.append([blk.blockNumber(), 2 if mk == QTextBlockFormat.MarkerType.Checked else 1])
                blk = blk.next()
            if marcas:
                b.texto.aplicar_marcas(marcas)
                b.gravar()
            novos.append(b)
        return novos

    def exportar_para_notas(self, pasta=None):
        """Cada bilhete vira uma nota no app Notas (pasta com o nome deste app). Sem o Notas: arquivos numa pasta."""
        self.gravar_tudo()
        N = modulo_notas()
        if N is not None and pasta is None:
            try:
                return self._para_notas(N)
            except Exception as e:      # noqa: BLE001 — banco do Notas indisponível: cai para a pasta
                print('bilhetes: Notas indisponível:', e, file=sys.stderr)
        pasta = pasta or self.escolher_pasta('Exportar Todos os Bilhetes')
        if not pasta:
            return 0
        os.makedirs(pasta, exist_ok=True)
        n = 0
        for b in self.ordenados('data'):
            base = re.sub(r'[\\/:*?"<>|\n]+', ' ', b.titulo())[:60].strip() or 'Bilhete'
            c, k = os.path.join(pasta, base + '.html'), 2
            while os.path.exists(c):
                c, k = os.path.join(pasta, f'{base} {k}.html'), k + 1
            gravar_atomico(c, conteudo_exportado(b, c, self.arm))
            n += 1
        self.avisar('Exportar Todos', f'{n} bilhete(s) exportado(s) para {pasta}.')
        return n

    def _para_notas(self, N):
        banco = N.Banco()
        nome = nome_app()
        pasta = next((p['id'] for p in banco.pastas() if p['nome'] == nome), None) or banco.nova_pasta(nome)
        n = 0
        for b in self.ordenados('data'):
            html = b.html()
            for rel in set(IMG.findall(html)):
                img = QImage(os.path.join(self.arm.dir, rel))
                if not img.isNull():
                    html = html.replace(f'src="{rel}"', f'src="anexo:{banco.guardar_imagem(img)}"')
            ident = banco.nova_nota(pasta, html, b.texto.toPlainText(), b.texto.marcas())
            with banco.db:
                banco.db.execute('UPDATE notas SET criada=?, editada=? WHERE id=?',
                                 (b.meta['criado'], b.meta['editado'], ident))
            n += 1
        nome_notas = 'Notas'
        self.avisar('Exportar Todos para Notas', f'{n} bilhete(s) exportado(s) para o app {nome_notas}, '
                    f'na pasta "{nome}".')
        return n

    # ---------- organizar
    def ordenados(self, por):
        js = list(self.janelas)
        if por == 'cor':
            js.sort(key=lambda b: (ORDEM_COR.get(b.meta['cor'], 9), b.meta['criado']))
        elif por == 'conteudo':
            import unicodedata

            def chave(b):
                t = unicodedata.normalize('NFD', b.titulo().lower())
                return ''.join(c for c in t if unicodedata.category(c) != 'Mn')
            js.sort(key=chave)
        else:
            js.sort(key=lambda b: b.meta['criado'])
        return js

    def organizar(self, por):
        """Janela ▸ Organizar por: uma cascata no canto de cima à esquerda, cada faixa à vista."""
        ag = self.area(self.ativo)
        x, y = ag.left() + 16, ag.top() + 16
        passo = FAIXA + 6
        js = self.ordenados(por)
        for b in js:
            if y + FAIXA + 60 > ag.bottom():
                x, y = x + 300, ag.top() + 16
            b.meta['x'], b.meta['y'] = x, y
            b.aplicar_geometria()
            y += passo
        for z, b in enumerate(js):
            b.meta['z'] = z
            b.raise_()
        self.gravar_indice()
        return js

    def recolher_todos(self, v):
        for b in self.janelas:
            b.alternar_recolher(v)

    def trazer_todos(self):
        for b in self.empilhamento():
            b.show()
            b.showNormal()
            b.raise_()

    def encher_janela(self, b):
        m = b.m_janela
        for a in list(m.actions()):
            if a.property('bilhete'):
                m.removeAction(a)
        for j in self.ordenados('data'):
            a = QAction(j.titulo()[:50] or 'Bilhete vazio', m)
            a.setProperty('bilhete', True)
            a.setCheckable(True)
            a.setChecked(j is b)
            a.triggered.connect(lambda _=False, j=j: (j.showNormal(), j.raise_(), j.activateWindow()))
            m.addAction(a)

    def usar_como_padrao(self, b):
        self.padrao = dict(cor=b.meta['cor'], w=b.meta['w'], h=b.meta['h'], flutuar=b.meta['flutuar'],
                           translucido=b.meta['translucido'], fonte=b.cursor().charFormat().font().toString())
        self.gravar_indice()

    # ---------- encontrar
    def encontrar(self):
        t, ok = QInputDialog.getText(self.ativo, 'Encontrar', 'Encontrar nos bilhetes:', text=self.busca)
        if ok and t:
            self.busca = t
            self.encontrar_seguinte(True)

    def encontrar_seguinte(self, frente=True):
        if not self.busca or not self.janelas:
            return None
        js = self.ordenados('data')
        ini = js.index(self.ativo) if self.ativo in js else 0
        ordem = js[ini:] + js[:ini] + js[ini:ini + 1]
        if not frente:
            ordem = [js[ini]] + list(reversed(js[:ini])) + list(reversed(js[ini + 1:])) + [js[ini]]
        primeiro = True
        for b in ordem:
            d = b.texto.document()
            c = b.texto.textCursor() if primeiro else QTextCursor(d)
            if not primeiro and not frente:
                c.movePosition(QTextCursor.End)
            primeiro = False
            r = d.find(self.busca, c, QTextDocument.FindFlags() if frente else QTextDocument.FindBackward)
            if not r.isNull():
                b.alternar_recolher(False)
                b.texto.setTextCursor(r)
                b.show()
                b.raise_()
                b.activateWindow()
                self.ativo = b
                return b
        QApplication.beep()
        return None

    # ---------- ortografia e tema
    def ort_ligada(self):
        return self.padrao.get('ortografia', True)

    def ligar_ortografia(self):
        if self.ort_ligada() and ORTO['obj'] is None:
            ortografia(lambda o: [b.texto.verificar(o) for b in self.janelas])

    def alternar_ortografia(self):
        v = not self.ort_ligada()
        self.padrao['ortografia'] = v
        if v:
            self.ligar_ortografia()
        for b in self.janelas:
            b.texto.verificar(ORTO['obj'] if v else None)
            if 'ortografia' in b.acoes:
                b.acoes['ortografia'].setChecked(v)
        self.indice_mudou()

    def _tema(self):
        if os.path.exists(APARENCIA) and APARENCIA not in self.watch.files():
            self.watch.addPath(APARENCIA)
        e = tema_escuro()
        if e != self._escuro:
            self._escuro = e
            for b in self.janelas:
                b.aplicar_cor()

    # ---------- sair
    def sair(self):
        self.saindo = True
        self.gravar_tudo()
        for b in list(self.janelas):
            b.close()
        QApplication.quit()


def conteudo_exportado(b, caminho, arm):
    ext = os.path.splitext(caminho)[1].lower()
    if ext in ('.md', '.markdown'):
        return b.texto.document().toMarkdown()
    if ext in ('.html', '.htm'):
        html = b.html()
        for rel in set(IMG.findall(html)):
            try:
                with open(os.path.join(arm.dir, rel), 'rb') as f:
                    dado = base64.b64encode(f.read()).decode()
                html = html.replace(f'src="{rel}"', f'src="data:image/png;base64,{dado}"')
            except OSError:
                pass
        return html
    return b.texto.toPlainText().replace('\ufffc', '') + '\n'


def modulo_notas():
    """O app Notas do projeto, se instalado: o Banco dele (SQLite) recebe as notas novas."""
    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_file_location
    for c in (os.environ.get('POMAR_NOTAS_MODULO'), '/usr/local/bin/macbook-notas',
              os.path.join(AQUI, '..', 'notas', 'notas.py')):
        if c and os.path.isfile(c):
            try:
                spec = spec_from_file_location('pomar_notas', c, loader=SourceFileLoader('pomar_notas', c))
                mod = module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, 'Banco'):
                    return mod
            except Exception as e:      # noqa: BLE001
                print('bilhetes: não carreguei o Notas:', e, file=sys.stderr)
    return None


# ---------------------------------------------------------------- início

def main():
    if '--version' in sys.argv:
        print(f'{APP_ID} {__version__}')
        return
    args = sys.argv[1:]
    pedido = {'acao': 'restaurar' if '--restaurar' in args else 'novo' if '--novo' in args else 'abrir'}
    arqs = [os.path.abspath(a) for a in args if not a.startswith('-') and os.path.isfile(a)]
    if arqs:
        pedido['importar'] = arqs
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    # Sem o "fechar todas as janelas" do Qt no fim da sessão: ele chamaria o diálogo de cada bilhete e
    # cancelaria a saída. Gravamos no commitData e saímos no SIGTERM.
    QApplication.setFallbackSessionManagementEnabled(False)
    app = QApplication(sys.argv)
    s = QLocalSocket()
    s.connectToServer(servidor())
    if s.waitForConnected(300):
        s.write(json.dumps(pedido).encode() + b'\n')
        s.waitForBytesWritten(1000)
        s.disconnectFromServer()
        return
    QLocalServer.removeServer(servidor())
    srv = QLocalServer()
    srv.listen(servidor())
    app.setApplicationName(nome_app())
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(QIcon.fromTheme(APP_ID))
    if macmenu:
        macmenu.instalar(app)
    arm = Armazem()
    primeira = arm.novo_sistema()
    A = App(arm)
    A.restaurar()

    def atender(p):
        if p.get('importar'):
            A.importar(p['importar'])
        elif p.get('acao') == 'novo' or (p.get('acao') == 'abrir' and not A.janelas):
            if primeira and not A.janelas and not p.get('acao') == 'novo':
                A.boas_vindas()
            else:
                A.novo()
        elif p.get('acao') == 'abrir':
            A.trazer_todos()
            topo = A.empilhamento()[-1]
            topo.activateWindow()

    if pedido['acao'] == 'restaurar' and not A.janelas and not arqs:
        return
    if pedido['acao'] != 'restaurar' or arqs:
        if not (pedido['acao'] == 'abrir' and A.janelas and not arqs):
            atender(pedido)

    def chegou():
        c = srv.nextPendingConnection()

        def ler():
            if c.canReadLine():
                try:
                    atender(json.loads(bytes(c.readLine()).decode()))
                except ValueError:
                    pass
        c.readyRead.connect(ler)
        if c.bytesAvailable():
            ler()
    srv.newConnection.connect(chegou)
    app._srv = srv

    def sessao(gerente):
        # a sessão do KDE não reabre o app sozinha (quem reabre é o autostart --restaurar); só gravamos tudo
        from PyQt5.QtGui import QSessionManager
        A.gravar_tudo()
        gerente.setRestartHint(QSessionManager.RestartNever)
    app.commitDataRequest.connect(sessao)
    app.saveStateRequest.connect(sessao)
    app.aboutToQuit.connect(lambda: (setattr(A, 'saindo', True), A.gravar_tudo()))
    signal.signal(signal.SIGTERM, lambda *_: A.sair())
    signal.signal(signal.SIGINT, lambda *_: A.sair())
    t = QTimer()
    t.start(500)
    t.timeout.connect(lambda: None)     # deixa o Python tratar o SIGTERM do fim da sessão
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
