#!/usr/bin/env python3
"""Testes dos Bilhetes, sem tela e com um HOME falso: criar, gravar e restaurar (posição, tamanho, cor), recolher,
flutuar e translúcido, texto formatado de ida e volta (com checklist e imagem), lixeira e expiração em 30 dias,
fechar (Salvar…/Apagar/Cancelar), importar e exportar texto, Exportar Todos para Notas, organizar e menus.
Uso: python3 teste_bilhetes.py [caminho/do/bilhetes]     SO=trecho filtra os casos; DEPURAR=1 mostra o erro."""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

TMP = tempfile.mkdtemp(prefix='teste-bilhetes-')
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['QT_LOGGING_RULES'] = 'qt.qpa.*=false'
os.environ['HOME'] = TMP
os.environ['XDG_DATA_HOME'] = os.path.join(TMP, 'dados')
os.environ['XDG_CONFIG_HOME'] = os.path.join(TMP, 'config')
os.environ['MACBOOK_APARENCIA'] = 'claro'
os.environ['MACBOOK_BILHETES_SERVIDOR'] = 'teste-bilhetes-' + str(os.getpid())
os.environ['MACBOOK_BILHETES_SEM_ORTOGRAFIA'] = '1'
os.environ['POMAR_NOTAS_DADOS'] = os.path.join(TMP, 'notas-dados')
os.environ.pop('POMAR_BILHETES_DADOS', None)
APP = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name('bilhetes.py'))
casos = []


def caso(f):
    casos.append(f)
    return f


def main():
    from PyQt5.QtCore import QMimeData, Qt
    from PyQt5.QtGui import QColor, QFont, QImage, QTextBlockFormat, QTextCursor
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import qInstallMessageHandler
    qInstallMessageHandler(lambda t, c, m: None if m.startswith('This plugin does not support') else print(m))
    app = QApplication(sys.argv)
    spec = spec_from_file_location('bilhetes', str(APP), loader=SourceFileLoader('bilhetes', str(APP)))
    B = module_from_spec(spec)
    spec.loader.exec_module(B)
    n = [0]

    def novo_app(pasta=None):
        if pasta is None:
            n[0] += 1
            pasta = os.path.join(TMP, f'b{n[0]}')
        a = B.App(B.Armazem(pasta))
        a.manter_vivo = True
        a.avisos = []
        a.avisar = lambda t, x: a.avisos.append((t, x))
        return a

    def reabrir(a):
        a.gravar_tudo()
        for b in list(a.janelas):
            b.hide()
            b.deleteLater()
        a2 = novo_app(a.arm.dir)
        a2.restaurar()
        return a2

    def escrever(b, texto):
        c = b.texto.textCursor()
        c.movePosition(QTextCursor.End)
        b.texto.setTextCursor(c)
        b.texto.textCursor().insertText(texto)

    def selecionar(b, ini, fim):
        c = b.texto.textCursor()
        c.setPosition(ini)
        c.setPosition(fim, QTextCursor.KeepAnchor)
        b.texto.setTextCursor(c)

    @caso
    def dados_no_lugar_certo():
        os.environ.pop('POMAR_BILHETES_DADOS', None)
        assert B.dir_dados() == os.path.join(TMP, 'dados', 'pomar', 'bilhetes'), B.dir_dados()

    @caso
    def criar_gravar_e_restaurar_posicao_tamanho_cor():
        a = novo_app()
        b = a.novo()
        escrever(b, 'Comprar pão\nLigar para o banco')
        b.setGeometry(300 - B.M, 200 - B.M, 280 + 2 * B.M, 190 + 2 * B.M)
        b.definir_cor('rosa')
        b2 = a.novo(cor='verde')
        escrever(b2, 'Outro')
        a.gravar_tudo()
        idx = json.load(open(os.path.join(a.arm.dir, 'indice.json')))
        m = next(x for x in idx['bilhetes'] if x['id'] == b.meta['id'])
        assert (m['x'], m['y'], m['w'], m['h'], m['cor']) == (300, 200, 280, 190, 'rosa'), m
        assert os.path.isfile(os.path.join(a.arm.dir, b.meta['id'] + '.html'))
        a2 = reabrir(a)
        assert len(a2.janelas) == 2, len(a2.janelas)
        r = next(x for x in a2.janelas if x.meta['id'] == b.meta['id'])
        assert r.texto.toPlainText() == 'Comprar pão\nLigar para o banco'
        assert (r.x() + B.M, r.y() + B.M, r.width() - 2 * B.M, r.height() - 2 * B.M) == (300, 200, 280, 190)
        assert r.meta['cor'] == 'rosa' and r.titulo() == 'Comprar pão'
        corpo, _ = B.tons('rosa')
        assert corpo == QColor('#FFC7C7')

    @caso
    def gravacao_automatica_depois_de_digitar():
        a = novo_app()
        b = a.novo()
        escrever(b, 'automático')
        assert b.timer.isActive(), 'não agendou a gravação'
        b.timer.timeout.emit()
        assert 'automático' in a.arm.ler_html(b.meta['id'])

    @caso
    def recolher_pela_faixa_e_restaurar_recolhido():
        a = novo_app()
        b = a.novo()
        escrever(b, 'Primeira linha do bilhete\nsegunda')
        a.gravar_tudo()
        h = b.height()
        b.alternar_recolher()
        assert b.meta['recolhido'] and b.height() == B.FAIXA + 2 * B.M, b.height()
        assert not b.texto.isVisibleTo(b)
        assert b.meta['h'] == h - 2 * B.M, 'perdeu a altura de antes'
        a2 = reabrir(a)
        r = a2.janelas[0]
        assert r.meta['recolhido'] and r.height() == B.FAIXA + 2 * B.M
        r.alternar_recolher()
        assert r.height() == h and r.texto.isVisibleTo(r)
        # duplo clique na faixa
        from PyQt5.QtCore import QPoint
        from PyQt5.QtTest import QTest
        QTest.mouseDClick(r.corpo, Qt.LeftButton, Qt.NoModifier, QPoint(B.M + 60, B.M + 8))
        assert r.meta['recolhido'], 'duplo clique na faixa não recolheu'

    @caso
    def zoom_cabe_o_texto_e_volta():
        a = novo_app()
        b = a.novo()
        escrever(b, '\n'.join(f'linha {i}' for i in range(40)))
        b.meta['h'] = 120
        b.aplicar_geometria()
        b.zoom()
        assert b.meta['h'] > 120
        b.zoom()
        assert b.meta['h'] == 120

    @caso
    def flutuar_e_translucido_persistem():
        a = novo_app()
        b = a.novo()
        escrever(b, 'x')
        b.definir_flutuar(True)
        b.definir_translucido(True)
        assert b.windowFlags() & Qt.WindowStaysOnTopHint
        assert b.windowFlags() & Qt.FramelessWindowHint
        assert abs(b.windowOpacity() - 0.78) < 0.01
        assert b.acoes['flutuar'].isChecked() and b.acoes['translucido'].isChecked()
        a2 = reabrir(a)
        r = a2.janelas[0]
        assert r.meta['flutuar'] and r.windowFlags() & Qt.WindowStaysOnTopHint
        assert abs(r.windowOpacity() - 0.78) < 0.01
        r.definir_flutuar(False)
        assert not r.windowFlags() & Qt.WindowStaysOnTopHint

    @caso
    def texto_formatado_ida_e_volta():
        a = novo_app()
        b = a.novo()
        escrever(b, 'Negrito itálico sublinhado grande vermelho')
        selecionar(b, 0, 7)
        b.negrito()
        selecionar(b, 8, 15)
        b.italico()
        selecionar(b, 16, 26)
        b.sublinhado()
        selecionar(b, 27, 33)
        b.tamanho(24)
        selecionar(b, 34, 42)
        b.cor_texto('#D70015')
        escrever(b, '\nitem um')
        b.lista('marcadores')
        escrever(b, '\ntarefa feita')
        b.lista('checklist')
        bloco = b.texto.textCursor().block()
        b.texto.alternar_marca(bloco)
        from PyQt5.QtTest import QTest
        c = b.texto.textCursor()
        c.movePosition(QTextCursor.End)
        b.texto.setTextCursor(c)
        QTest.keyClick(b.texto, Qt.Key_Return)
        QTest.keyClicks(b.texto, 'nova')
        assert b.texto.textCursor().blockFormat().marker() == QTextBlockFormat.MarkerType.Unchecked, \
            'item novo depois de um marcado devia vir desmarcado'
        img = QImage(40, 20, QImage.Format_RGB32)
        img.fill(QColor('#0a84ff'))
        md = QMimeData()
        md.setImageData(img)
        b.texto.insertFromMimeData(md)
        a2 = reabrir(a)
        r = a2.janelas[0]
        d = r.texto.document()

        def fmt(pos):
            c = QTextCursor(d)
            c.setPosition(pos + 1)
            return c.charFormat()
        assert fmt(1).fontWeight() == QFont.Bold
        assert fmt(9).fontItalic()
        assert fmt(17).fontUnderline()
        assert abs(fmt(28).fontPointSize() - 24) < 0.1, fmt(28).fontPointSize()
        assert fmt(35).foreground().color() == QColor('#D70015')
        blocos = [d.findBlockByNumber(i) for i in range(d.blockCount())]
        assert blocos[1].textList() is not None and blocos[1].text() == 'item um'
        assert blocos[2].blockFormat().marker() == QTextBlockFormat.MarkerType.Checked, 'checklist perdeu a marca'
        assert blocos[3].blockFormat().marker() == QTextBlockFormat.MarkerType.Unchecked
        html = r.html()
        imgs = B.IMG.findall(html)
        assert len(imgs) == 1 and os.path.isfile(os.path.join(a.arm.dir, imgs[0])), html[-400:]

    @caso
    def cor_automatica_tira_a_cor():
        a = novo_app()
        b = a.novo()
        escrever(b, 'abc')
        selecionar(b, 0, 3)
        b.cor_texto('#0040DD')
        b.cor_texto(None)
        c = QTextCursor(b.texto.document())
        c.setPosition(2)
        assert not c.charFormat().hasProperty(c.charFormat().ForegroundBrush)

    @caso
    def clicar_no_quadradinho_marca_a_checklist():
        a = novo_app()
        b = a.novo()
        b.resize(300, 260)
        b.show()
        escrever(b, 'tarefa')
        b.lista('checklist')
        QApplication.processEvents()
        bloco = b.texto.document().findBlockByNumber(0)
        r = b.texto.cursorRect(QTextCursor(bloco))
        from PyQt5.QtCore import QPoint
        from PyQt5.QtTest import QTest
        QTest.mouseClick(b.texto.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(max(2, r.left() - 8), r.center().y()))
        assert b.texto.document().findBlockByNumber(0).blockFormat().marker() == QTextBlockFormat.MarkerType.Checked

    @caso
    def fechar_pergunta_salvar_apagar_cancelar():
        a = novo_app()
        b = a.novo()
        escrever(b, 'importante')
        a.perguntar_fechar = lambda b: 'cancelar'
        assert a.fechar(b) == 'cancelar' and b in a.janelas
        destino = os.path.join(TMP, 'salvo.txt')
        a.perguntar_fechar = lambda b: 'salvar'
        a.escolher_salvar = lambda *x: destino
        assert a.fechar(b) == 'salvar' and b not in a.janelas
        assert open(destino).read().strip() == 'importante'
        assert [m['id'] for m in a.arm.lixeira()] == [b.meta['id']], 'Salvar… também guarda na lixeira'
        b2 = a.novo()
        escrever(b2, 'rascunho')
        a.perguntar_fechar = lambda b: 'apagar'
        assert a.fechar(b2) == 'apagar'
        assert not os.path.exists(a.arm.caminho(b2.meta['id']))
        assert len(a.arm.lixeira()) == 2
        idx = json.load(open(os.path.join(a.arm.dir, 'indice.json')))
        assert idx['bilhetes'] == []
        vazio = a.novo()
        a.perguntar_fechar = lambda b: 1 / 0
        assert a.fechar(vazio) == 'vazio', 'bilhete vazio fecha sem perguntar'
        assert len(a.arm.lixeira()) == 2

    @caso
    def cmd_q_alt_f4_encerra_o_app():
        # o keyd entrega ⌘Q como Alt+F4: o pedido de fechar chega com Alt/Ctrl apertado e encerra o app (guardando);
        # o botão vermelho (sem teclas) só fecha o bilhete, com a pergunta
        a = novo_app()
        b = a.novo()
        escrever(b, 'guardar')
        chamados = []
        a.sair = lambda: chamados.append('sair')
        a.fechar = lambda x: chamados.append('fechar')

        class Pedido:
            def __init__(self, espontaneo=True):
                self.esp = espontaneo

            def spontaneous(self):
                return self.esp

            def ignore(self):
                pass

            def accept(self):
                pass
        original = QApplication.queryKeyboardModifiers
        try:
            for mods, esperado in ((Qt.AltModifier, 'sair'), (Qt.ControlModifier, 'sair'), (Qt.NoModifier, 'fechar')):
                chamados.clear()
                QApplication.queryKeyboardModifiers = staticmethod(lambda m=mods: m)
                b.closeEvent(Pedido())
                QApplication.processEvents()
                assert chamados == [esperado], (mods, chamados)
            chamados.clear()
            QApplication.queryKeyboardModifiers = staticmethod(lambda: Qt.AltModifier)
            b.closeEvent(Pedido(espontaneo=False))       # close() do próprio app: nunca encerra tudo
            QApplication.processEvents()
            assert chamados == ['fechar']
        finally:
            QApplication.queryKeyboardModifiers = original

    @caso
    def lixeira_recupera_e_expira_em_30_dias():
        a = novo_app()
        b = a.novo()
        escrever(b, 'volta')
        img = QImage(10, 10, QImage.Format_RGB32)
        img.fill(QColor('red'))
        b.texto.inserir_imagem(img)
        b.definir_cor('azul')
        a.perguntar_fechar = lambda b: 'apagar'
        a.fechar(b)
        lx = a.arm.lixeira()
        assert len(lx) == 1 and lx[0]['texto'].startswith('volta') and lx[0]['cor'] == 'azul'
        r = a.recuperar(lx[0]['id'])
        assert r in a.janelas and r.texto.toPlainText().startswith('volta') and r.meta['cor'] == 'azul'
        assert a.arm.lixeira() == []
        a.fechar(r)
        imgs = os.listdir(a.arm.imagens)
        assert len(imgs) == 1
        assert a.arm.expirar(agora=time.time() + 29 * 86400) == 0
        antigo = time.time() - 2 * 86400
        os.utime(os.path.join(a.arm.imagens, imgs[0]), (antigo, antigo))
        assert a.arm.expirar(agora=time.time() + 31 * 86400) == 1
        assert a.arm.lixeira() == [] and os.listdir(a.arm.imagens) == [], 'imagem órfã ficou'
        dlg = a.mostrar_lixeira()
        assert dlg.lista.count() == 0 and not dlg.b_rec.isEnabled()
        dlg.close()

    @caso
    def indice_estragado_se_refaz_pelos_html():
        a = novo_app()
        b = a.novo()
        escrever(b, 'sobrevive')
        a.gravar_tudo()
        open(os.path.join(a.arm.dir, 'indice.json'), 'w').write('{quebrado')
        a2 = novo_app(a.arm.dir)
        a2.restaurar()
        assert len(a2.janelas) == 1 and a2.janelas[0].texto.toPlainText() == 'sobrevive'
        assert os.path.exists(os.path.join(a.arm.dir, 'indice.json.estragado'))

    @caso
    def importar_e_exportar_texto():
        a = novo_app()
        pt = os.path.join(TMP, 'imp.txt')
        open(pt, 'w').write('Lista\nleite\n')
        pm = os.path.join(TMP, 'imp.md')
        open(pm, 'w').write('# Tarefas\n\n- [x] feito\n- [ ] falta\n')
        ph = os.path.join(TMP, 'imp.html')
        open(ph, 'w').write('<p><b>Forte</b> e fraco</p>')
        novos = a.importar([pt, pm, ph])
        assert [x.titulo() for x in novos] == ['Lista', 'Tarefas', 'Forte e fraco'], [x.titulo() for x in novos]
        assert novos[1].texto.marcas() == [[1, 2], [2, 1]], novos[1].texto.marcas()
        md = os.path.join(TMP, 'exp.md')
        a.exportar_texto(novos[1], md)
        t = open(md).read()
        assert '[x] feito' in t and '[ ] falta' in t, t
        img = QImage(8, 8, QImage.Format_RGB32)
        img.fill(QColor('green'))
        novos[2].texto.inserir_imagem(img)
        hp = os.path.join(TMP, 'exp.html')
        a.exportar_texto(novos[2], hp)
        h = open(hp).read()
        assert 'data:image/png;base64,' in h and 'font-weight' in h
        tx = os.path.join(TMP, 'exp.txt')
        a.exportar_texto(novos[0], tx)
        assert open(tx).read() == 'Lista\nleite\n\n' or open(tx).read().startswith('Lista\nleite')

    @caso
    def exportar_todos_para_notas():
        notas = Path(__file__).resolve().parent.parent / 'notas' / 'notas.py'
        if not notas.is_file():
            print('      (sem notas/notas.py: pulado)')
            return
        os.environ['POMAR_NOTAS_MODULO'] = str(notas)
        a = novo_app()
        b = a.novo()
        escrever(b, 'Para o Notas\ncorpo')
        img = QImage(8, 8, QImage.Format_RGB32)
        img.fill(QColor('blue'))
        b.texto.inserir_imagem(img)
        b2 = a.novo()
        escrever(b2, 'Segundo')
        assert a.exportar_para_notas() == 2
        N = B.modulo_notas()
        bd = N.Banco()
        pasta = next(p for p in bd.pastas() if p['nome'] == B.nome_app())  # a pasta leva o nome da marca ativa
        ns = bd.notas(pasta['id'])
        assert sorted(x['titulo'] for x in ns) == ['Para o Notas', 'Segundo'], ns
        h = next(x for x in ns if x['titulo'] == 'Para o Notas')['html']
        assert 'src="anexo:' in h, 'a imagem não foi para os anexos do Notas'
        assert a.avisos and 'Notas' in a.avisos[-1][1]
        # sem o Notas: vai para uma pasta
        os.environ['POMAR_NOTAS_MODULO'] = '/nao/existe'
        B.AQUI_ORIG = B.AQUI
        B.AQUI = '/nao/existe'
        try:
            destino = os.path.join(TMP, 'export-pasta')
            achou = B.modulo_notas()
            if achou is None:
                a.escolher_pasta = lambda t: destino
                assert a.exportar_para_notas() == 2
                assert sorted(os.listdir(destino)) == ['Para o Notas.html', 'Segundo.html']
        finally:
            B.AQUI = B.AQUI_ORIG
            os.environ.pop('POMAR_NOTAS_MODULO', None)

    @caso
    def organizar_por_cor_conteudo_e_data():
        a = novo_app()
        for t, c in (('Zebra', 'cinza'), ('abacate', 'azul'), ('Mamão', 'amarelo'), ('banana', 'rosa')):
            b = a.novo(cor=c)
            escrever(b, t)
            time.sleep(0.01)
        js = a.organizar('cor')
        assert [b.meta['cor'] for b in js] == ['amarelo', 'azul', 'rosa', 'cinza']
        ys = [b.meta['y'] for b in js]
        assert ys == sorted(ys) and len(set(ys)) == 4 and len({b.meta['x'] for b in js}) == 1
        assert [b.meta['z'] for b in js] == [0, 1, 2, 3]
        assert [b.titulo() for b in a.organizar('conteudo')] == ['abacate', 'banana', 'Mamão', 'Zebra']
        assert [b.titulo() for b in a.organizar('data')] == ['Zebra', 'abacate', 'Mamão', 'banana']
        a.recolher_todos(True)
        assert all(b.meta['recolhido'] for b in a.janelas)
        a.recolher_todos(False)
        assert not any(b.meta['recolhido'] for b in a.janelas)

    @caso
    def encontrar_em_todos_os_bilhetes():
        a = novo_app()
        b1 = a.novo()
        escrever(b1, 'primeiro')
        b2 = a.novo()
        escrever(b2, 'tem a palavra agulha aqui')
        b2.alternar_recolher(True)
        a.ativo = b1
        a.busca = 'agulha'
        r = a.encontrar_seguinte(True)
        assert r is b2 and not b2.meta['recolhido'] and b2.texto.textCursor().selectedText() == 'agulha'

    @caso
    def menus_em_portugues_com_atalhos_do_mac():
        a = novo_app()
        b = a.novo()
        tit = [m.title() for m in b.menuBar().findChildren(type(b.menuBar().addMenu('x'))) if m.parent() is b.menuBar()]
        for t in ('Arquivo', 'Editar', 'Fonte', 'Bilhete', 'Cor', 'Janela'):
            assert t in tit, tit
        txt = {x.text(): x.shortcut().toString() for x in b.actions()}
        assert txt['Novo Bilhete'] == 'Ctrl+N' and txt['Exportar Texto…'] == 'Ctrl+E'
        assert txt['Amarelo'] == 'Ctrl+1' and txt['Cinza'] == 'Ctrl+6'
        for k in ('Importar Texto…', 'Exportar Todos para Notas…', 'Expandir Todos', 'Recolher Todos',
                  'Flutuar sobre as janelas', 'Translúcido', 'Bilhetes Apagados…', 'Checklist'):
            assert k in txt, k
        b.acoes['cor:verde'].trigger()
        assert b.meta['cor'] == 'verde'
        assert not b.menuBar().isVisible(), 'a barra de menus não pode ocupar o bilhete'

    @caso
    def usar_como_padrao_vale_para_os_novos():
        a = novo_app()
        b = a.novo()
        b.definir_cor('roxo')
        b.definir_translucido(True)
        a.usar_como_padrao(b)
        n2 = a.novo()
        assert n2.meta['cor'] == 'roxo' and n2.meta['translucido']
        a2 = novo_app(a.arm.dir)
        assert a2.padrao['cor'] == 'roxo'

    @caso
    def tema_escuro_mantem_o_pastel_e_texto_escuro():
        os.environ['MACBOOK_APARENCIA'] = 'escuro'
        try:
            corpo, _ = B.tons('amarelo')
            assert corpo.lightness() > 170 and corpo != QColor('#FEF49C'), corpo.name()
            a = novo_app()
            b = a.novo()
            assert b.texto.palette().color(b.texto.palette().Text) == QColor(B.TEXTO)
        finally:
            os.environ['MACBOOK_APARENCIA'] = 'claro'

    @caso
    def fora_da_tela_volta_para_dentro():
        a = novo_app()
        x, y = a.na_tela(99999, 99999, 200)
        g = QApplication.primaryScreen().availableGeometry()
        assert g.contains(x, y), (x, y)

    @caso
    def nome_pela_marca():
        d = os.path.join(TMP, 'marca-apple')
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'nomes'), 'w').write('bilhetes=Notas Autoadesivas\nbilhetes.genero=f\n')
        if B.marca is None:
            return
        os.environ['POMAR_MARCA_DIR'] = d
        B.marca.limpar_cache()
        try:
            assert B.nome_app() == 'Notas Autoadesivas'
            a = novo_app()
            b = a.novo()
            assert 'Encerrar Notas Autoadesivas' in [x.text() for x in b.actions()]
        finally:
            os.environ.pop('POMAR_MARCA_DIR')
            B.marca.limpar_cache()
        # sem o pacote de teste, volta ao nome da marca ativa (Bilhetes no Pomar)
        assert B.nome_app() == B.marca.nome('bilhetes', 'Bilhetes')

    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    bilhetes: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA bilhetes: {c.__name__.replace("_", " ")}\n        → {e!r}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Bilhetes: {ok}/{len(sel)} OK')
    shutil.rmtree(TMP, ignore_errors=True)
    sys.stdout.flush()
    os._exit(0 if ok == len(sel) else 1)


if __name__ == '__main__':
    main()
