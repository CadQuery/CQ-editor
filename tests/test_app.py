from path import Path
import os, sys, asyncio
from time import perf_counter

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from multiprocessing import Process

import pytest
import pytestqt
import cadquery as cq

from PyQt5.QtCore import Qt, QSettings, QPoint, QEvent, QSize, QRect
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QMessageBox,
    QStyle,
    QStyleFactory,
)
from PyQt5.QtGui import QMouseEvent, QPalette

from cq_editor.__main__ import MainWindow
from cq_editor.main_window import DockSeparatorStyle
from cq_editor.widgets.editor import Editor
from cq_editor.cq_utils import export, get_occ_color
from cq_editor.display import DisplayMode, GlobalMode, effective_mode, NAME_COL

code = """import cadquery as cq
result = cq.Workplane("XY" )
result = result.box(3, 3, 0.5)
result = result.edges("|Z").fillet(0.125)"""

code_bigger_object = """import cadquery as cq
result = cq.Workplane("XY" )
result = result.box(20, 20, 0.5)
result = result.edges("|Z").fillet(0.125)
"""

code_show_Workplane = """import cadquery as cq
result = cq.Workplane("XY" )
result = result.box(3, 3, 0.5)
result = result.edges("|Z").fillet(0.125)

show_object(result)
"""

code_show_Workplane_named = """import cadquery as cq
result = cq.Workplane("XY" )
result = result.box(3, 3, 0.5)
result = result.edges("|Z").fillet(0.125)

log('test')
show_object(result,name='test')
"""

code_show_Shape = """import cadquery as cq
result = cq.Workplane("XY" )
result = result.box(3, 3, 0.5)
result = result.edges("|Z").fillet(0.125)

show_object(result.val())
"""

code_debug_Workplane = """import cadquery as cq
result = cq.Workplane("XY" )
result = result.box(3, 3, 0.5)
result = result.edges("|Z").fillet(0.125)

debug(result)
"""

code_multi = """import cadquery as cq
result1 = cq.Workplane("XY" ).box(3, 3, 0.5)
result2 = cq.Workplane("XY" ).box(3, 3, 0.5).translate((0,15,0))
"""

code_nested_top = """import test_nested_bottom
"""

code_many_shapes = """from cadquery.func import *

num = 20

for i in range(1, num + 1, 1):
    for j in range(1, num + 1, 1):
        globals()[f"b_{i}_{j}"] = box(1, 1, 1).move(
            x=1.1 * i,
            y=1.1 * j,
            z=0,
        )
"""

code_nested_bottom = """a=1
"""

code_reload_issue = """wire0 = cq.Workplane().lineTo(5, 5).lineTo(10, 0).close().val()
solid1 = cq.Solid.extrudeLinear(cq.Face.makeFromWires(wire0), cq.Vector(0, 0, 1))
r1 = cq.Workplane(solid1).translate((10, 0, 0))
"""

code_show_all = """import cadquery as cq
b = cq.Workplane().box(1,1,1)
sh = b.val()
a = cq.Assembly().add(sh)
sk = cq.Sketch().rect(1,1)
"""


def _modify_file(code, path="test.py"):
    with open(path, "w", 1) as f:
        f.write(code)


def modify_file(code, path="test.py"):
    p = Process(target=_modify_file, args=(code, path))
    p.start()
    p.join()


def get_center(widget):

    pos = widget.pos()
    pos.setX(pos.x() + widget.width() // 2)
    pos.setY(pos.y() + widget.height() // 2)

    return pos


def get_bottom_left(widget):

    pos = widget.pos()
    pos.setY(pos.y() + widget.height())

    return pos


def get_rgba(ais):

    alpha = ais.Transparency()
    color = get_occ_color(ais)

    return color.redF(), color.greenF(), color.blueF(), alpha


@pytest.fixture
def main(qtbot, mocker):

    mocker.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes)
    mocker.patch.object(QMessageBox, "warning", return_value=QMessageBox.Discard)

    win = MainWindow()
    win.show()

    qtbot.addWidget(win)

    editor = win.components["editor"]
    editor.set_text(code)

    debugger = win.components["debugger"]
    debugger._actions["Run"][0].triggered.emit()

    return qtbot, win


@pytest.fixture
def main_clean(qtbot, mocker):

    mocker.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes)
    mocker.patch.object(QMessageBox, "warning", return_value=QMessageBox.Discard)

    win = MainWindow()
    win.show()

    qtbot.addWidget(win)

    with qtbot.waitExposed(win):
        editor = win.components["editor"]
        editor.set_text(code)

    return qtbot, win


@pytest.fixture
def main_clean_do_not_close(qtbot, mocker):

    mocker.patch.object(QMessageBox, "question", return_value=QMessageBox.No)
    mocker.patch.object(QMessageBox, "warning", return_value=QMessageBox.Cancel)

    win = MainWindow()
    win.show()

    qtbot.addWidget(win)

    with qtbot.waitExposed(win):
        editor = win.components["editor"]
        editor.set_text(code)

    return qtbot, win


@pytest.fixture
def main_multi(qtbot, mocker):

    mocker.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes)
    mocker.patch.object(QMessageBox, "warning", return_value=QMessageBox.Discard)
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=("out.step", ""))

    win = MainWindow()
    win.show()

    qtbot.addWidget(win)

    with qtbot.waitExposed(win):
        editor = win.components["editor"]
        editor.set_text(code_multi)

        debugger = win.components["debugger"]
        debugger._actions["Run"][0].triggered.emit()

    return qtbot, win


def test_render(main):

    qtbot, win = main

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]
    log = win.components["log"]

    # enable CQ reloading
    debugger.preferences["Reload CQ"] = False

    # check that object was rendered
    assert obj_tree_comp.CQ.childCount() == 1

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_show_Workplane)
    debugger._actions["Run"][0].triggered.emit()

    assert obj_tree_comp.CQ.childCount() == 1

    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that cq.Shape object was rendered using explicit show_object call
    editor.set_text(code_show_Shape)
    debugger._actions["Run"][0].triggered.emit()

    assert obj_tree_comp.CQ.childCount() == 1

    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # test rendering via console
    console.execute(code_show_Workplane)
    assert obj_tree_comp.CQ.childCount() == 1

    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    console.execute(code_show_Shape)
    assert obj_tree_comp.CQ.childCount() == 1

    # check object rendering using show_object call with a name specified and
    # debug call
    editor.set_text(code_show_Workplane_named)
    debugger._actions["Run"][0].triggered.emit()

    qtbot.wait(100)
    assert obj_tree_comp.CQ.child(0).text(NAME_COL) == "test"
    assert "test" in log.toPlainText().splitlines()[-1]

    # cq reloading check
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    editor.set_text(code_reload_issue)
    debugger._actions["Run"][0].triggered.emit()

    qtbot.wait(100)
    assert obj_tree_comp.CQ.childCount() == 3

    debugger._actions["Run"][0].triggered.emit()
    qtbot.wait(100)
    assert obj_tree_comp.CQ.childCount() == 3


def test_many_shapes_render_and_erase_time(main_clean):
    qtbot, win = main_clean

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]

    debugger.preferences["Reload CQ"] = False
    object_tree.preferences["Clear all before each run"] = True
    viewer.preferences["Fit automatically"] = True
    editor.set_text(code_many_shapes)

    start = perf_counter()
    debugger._actions["Run"][0].triggered.emit()
    render_elapsed = perf_counter() - start

    assert object_tree.CQ.childCount() == 20 * 20

    start = perf_counter()
    object_tree.removeObjects()
    erase_elapsed = perf_counter() - start

    assert object_tree.CQ.childCount() == 0
    assert render_elapsed < 2, f"400-shape render took {render_elapsed:.3f}s"
    assert erase_elapsed < 2, f"400-shape erase took {erase_elapsed:.3f}s"


def test_export(main, mocker):

    qtbot, win = main

    debugger = win.components["debugger"]
    debugger._actions["Run"][0].triggered.emit()

    # set focus
    obj_tree = win.components["object_tree"].tree
    obj_tree_comp = win.components["object_tree"]
    qtbot.mouseClick(obj_tree, Qt.LeftButton)
    qtbot.keyClick(obj_tree, Qt.Key_Down)
    qtbot.keyClick(obj_tree, Qt.Key_Down)

    # export STL
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=("out.stl", ""))
    obj_tree_comp._export_STL_action.triggered.emit()
    assert os.path.isfile("out.stl")

    # export STEP
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=("out.step", ""))
    obj_tree_comp._export_STEP_action.triggered.emit()
    assert os.path.isfile("out.step")

    # clean
    os.remove("out.step")
    os.remove("out.stl")


def number_visible_items(viewer):

    from OCP.AIS import AIS_ListOfInteractive

    l = AIS_ListOfInteractive()

    viewer_ctx = viewer._get_context()
    viewer_ctx.DisplayedObjects(l)

    # exclude the navigation cube and its rotation arrows - they are always
    # displayed furniture, not rendered CQ objects
    furniture = [viewer.canvas.view_cube, *viewer.canvas.rotate_arrows]
    return sum(1 for o in l if all(o != f for f in furniture))


def test_inspect(main):

    qtbot, win = main

    # select the rendered object - three steps down past the global-mode row
    # and the CQ root
    obj_tree = win.components["object_tree"].tree
    qtbot.mouseClick(obj_tree, Qt.LeftButton)
    qtbot.keyClick(obj_tree, Qt.Key_Down)
    qtbot.keyClick(obj_tree, Qt.Key_Down)
    qtbot.keyClick(obj_tree, Qt.Key_Down)

    # hide it via its display mode - the per-object visibility control that
    # replaced the name-column checkbox
    win.components["object_tree"].CQ.child(0).display_mode = DisplayMode.HIDDEN

    # enable object inspector
    insp = win.components["cq_object_inspector"]
    insp._toolbar_actions[0].toggled.emit(True)

    # check if all stack items are visible in the tree
    assert insp.root.childCount() == 3

    # check if correct number of items is displayed
    viewer = win.components["viewer"]

    insp.setCurrentItem(insp.root.child(0))
    assert number_visible_items(viewer) == 4

    insp.setCurrentItem(insp.root.child(1))
    assert number_visible_items(viewer) == 7

    insp.setCurrentItem(insp.root.child(2))
    assert number_visible_items(viewer) == 4

    insp._toolbar_actions[0].toggled.emit(False)
    assert number_visible_items(viewer) == 3


class event_loop(object):
    """Used to mock the QEventLoop for the debugger component"""

    def __init__(self, callbacks):

        self.callbacks = callbacks
        self.i = 0

    def exec_(self):

        if self.i < len(self.callbacks):
            self.callbacks[self.i]()
            self.i += 1

    def exit(self, *args):

        pass


def patch_debugger(debugger, event_loop_mock):

    debugger.inner_event_loop.exec_ = event_loop_mock.exec_
    debugger.inner_event_loop.exit = event_loop_mock.exit


def test_debug(main, mocker):

    # store the tracing function
    trace_function = sys.gettrace()

    def assert_func(x):
        """Neddedd to perform asserts in lambdas"""
        assert x

    qtbot, win = main

    # clear all
    obj_tree = win.components["object_tree"]
    obj_tree.toolbarActions()[0].triggered.emit()

    editor = win.components["editor"]
    editor.set_text(code)

    debugger = win.components["debugger"]
    actions = debugger._actions["Run"]
    run, debug, step, step_in, cont = actions

    variables = win.components["variables_viewer"]

    traceback_view = win.components["traceback_viewer"]

    def check_no_error_occured():
        """check that no error occured while stepping through the debugger"""
        assert "" == traceback_view.current_exception.text()

    viewer = win.components["viewer"]
    assert number_visible_items(viewer) == 3

    # check breakpoints
    assert debugger.set_breakpoints([])

    # check _frames
    assert debugger._frames == []

    # test step through
    ev = event_loop(
        [
            lambda: (
                assert_func(variables.model().rowCount() == 5),
                assert_func(number_visible_items(viewer) == 3),
                step.triggered.emit(),
            ),
            lambda: (
                assert_func(variables.model().rowCount() == 5),
                assert_func(number_visible_items(viewer) == 3),
                step.triggered.emit(),
            ),
            lambda: (
                assert_func(variables.model().rowCount() == 6),
                assert_func(number_visible_items(viewer) == 3),
                step.triggered.emit(),
            ),
            lambda: (
                assert_func(variables.model().rowCount() == 6),
                assert_func(number_visible_items(viewer) == 4),
                cont.triggered.emit(),
            ),
        ]
    )

    patch_debugger(debugger, ev)

    debug.triggered.emit(True)

    check_no_error_occured()

    assert variables.model().rowCount() == 2
    assert number_visible_items(viewer) == 4

    # test exit debug
    ev = event_loop(
        [
            lambda: (step.triggered.emit(),),
            lambda: (
                assert_func(variables.model().rowCount() == 5),
                assert_func(number_visible_items(viewer) == 3),
                debug.triggered.emit(False),
            ),
        ]
    )

    patch_debugger(debugger, ev)

    debug.triggered.emit(True)

    check_no_error_occured()

    assert variables.model().rowCount() == 2
    assert number_visible_items(viewer) == 4

    # test breakpoint
    ev = event_loop(
        [
            lambda: (cont.triggered.emit(),),
            lambda: (
                assert_func(variables.model().rowCount() == 6),
                assert_func(number_visible_items(viewer) == 4),
                cont.triggered.emit(),
            ),
        ]
    )

    patch_debugger(debugger, ev)

    editor.debugger.set_breakpoints([(4, None)])

    debug.triggered.emit(True)

    check_no_error_occured()

    assert variables.model().rowCount() == 2
    assert number_visible_items(viewer) == 4

    # test breakpoint without using signals
    ev = event_loop(
        [
            lambda: (cont.triggered.emit(),),
            lambda: (
                assert_func(variables.model().rowCount() == 6),
                assert_func(number_visible_items(viewer) == 4),
                cont.triggered.emit(),
            ),
        ]
    )

    patch_debugger(debugger, ev)

    editor.debugger.set_breakpoints([(4, None)])

    debugger.debug(True)

    check_no_error_occured()

    assert variables.model().rowCount() == 2
    assert number_visible_items(viewer) == 4

    # test debug() without using singals
    ev = event_loop(
        [
            lambda: (cont.triggered.emit(),),
            lambda: (
                assert_func(variables.model().rowCount() == 6),
                assert_func(number_visible_items(viewer) == 4),
                cont.triggered.emit(),
            ),
        ]
    )

    patch_debugger(debugger, ev)

    editor.set_text(code_debug_Workplane)
    editor.debugger.set_breakpoints([(4, None)])

    debugger.debug(True)

    check_no_error_occured()

    CQ = obj_tree.CQ

    # object 1 (defualt color)
    r, g, b, a = get_rgba(CQ.child(0).ais)
    # assert a == pytest.approx(0.2)
    assert r == 1.0

    assert variables.model().rowCount() == 2
    assert number_visible_items(viewer) == 4

    # restore the tracing function
    sys.settrace(trace_function)


code_err1 = """import cadquery as cq
(
result = cq.Workplane("XY" ).box(3, 3, 0.5).edges("|Z").fillet(0.125)
"""

code_err2 = """import cadquery as cq
result = cq.Workplane("XY" ).box(3, 3, 0.5).edges("|Z").fillet(0.125)
f()
"""
code_err3 = """import cadquery as cq
result = cq.Workplane("XY" ).box(3, 3, 0)
"""

base_editor_text = """import cadquery as cq
result = cq.Workplane().box(10, 10, 10)
"""


def test_traceback(main):

    # store the tracing function
    trace_function = sys.gettrace()

    qtbot, win = main

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    traceback_view = win.components["traceback_viewer"]

    actions = debugger._actions["Run"]
    run, debug, step, step_in, cont = actions

    editor.set_text(code_err1)
    run.triggered.emit()

    assert "SyntaxError" in traceback_view.current_exception.text()

    debug.triggered.emit()

    assert "SyntaxError" in traceback_view.current_exception.text()
    assert debug.isChecked() == False

    editor.set_text(code_err2)
    run.triggered.emit()

    assert "NameError" in traceback_view.current_exception.text()
    assert hasattr(sys, "last_traceback")

    del sys.last_traceback
    assert not hasattr(sys, "last_traceback")

    # test last_traceback with debug
    ev = event_loop([lambda: (cont.triggered.emit(),)])
    patch_debugger(debugger, ev)

    debugger.debug(True)

    assert "NameError" in traceback_view.current_exception.text()
    assert hasattr(sys, "last_traceback")
    assert traceback_view.tree.root.childCount() == 1

    # restore the tracing function
    sys.settrace(trace_function)

    # check if errors deeper in CQ are reported too
    editor.set_text(code_err3)
    run.triggered.emit()

    assert "Standard_DomainError" in traceback_view.current_exception.text()
    assert traceback_view.tree.root.childCount() == 3  # 1 in user code + 2 in CQ code


@pytest.fixture
def editor(qtbot):

    win = Editor()
    win.show()

    qtbot.addWidget(win)

    return qtbot, win


def conv_line_ends(text):

    return "\n".join(text.splitlines())


def test_editor(monkeypatch, editor):

    qtbot, editor = editor

    with open("test.py", "w") as f:
        f.write(code)

    # check that no text is present
    assert editor.get_text_with_eol() == ""

    # check that loading from file works properly
    editor.load_from_file("test.py")
    assert len(editor.get_text_with_eol()) > 0
    assert conv_line_ends(editor.get_text_with_eol()) == code

    # check that loading from file works properly
    editor.new()
    assert editor.get_text_with_eol() == ""

    # monkeypatch QFileDialog methods
    def filename(*args, **kwargs):
        return "test.py", None

    def filename2(*args, **kwargs):
        return "test2.py", None

    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(filename))

    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(filename2))

    # check that open file works properly
    editor.open()
    assert conv_line_ends(editor.get_text_with_eol()) == code

    # check that save file works properly
    editor.new()
    qtbot.mouseClick(editor, Qt.LeftButton)
    qtbot.keyClick(editor, Qt.Key_A)

    assert editor.document().isModified() == True

    editor.filename = "test2.py"
    editor.save()

    assert editor.document().isModified() == False

    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(filename2))

    editor.open()
    assert editor.get_text_with_eol() == "a"

    # check that save as works properly
    os.remove("test2.py")
    editor.save_as()
    assert os.path.exists(filename2()[0])

    # test persistance
    settings = QSettings("test")
    editor.saveComponentState(settings)

    editor.new()
    assert editor.get_text_with_eol() == ""

    editor.restoreComponentState(settings)
    assert editor.get_text_with_eol() == "a"

    # test error handling
    os.remove("test2.py")
    assert not os.path.exists("test2.py")
    editor.restoreComponentState(settings)


def test_size_hint(editor):
    """
    Tests the ability to get the size hit from the code editor widget.
    """
    qtbot, editor = editor

    size_hint = editor.sizeHint()

    assert size_hint == QSize(256, 192)


def test_clear_selection(editor):
    """
    Tests the ability to clear selected text.
    """
    qtbot, editor = editor

    # Set a block of text and make sure it is visible
    editor.set_text(base_editor_text)
    editor.document().setModified(False)
    assert editor.get_text_with_eol() == base_editor_text

    # Remove all the text and make sure it was removed
    editor.selectAll()
    cursor = editor.textCursor()
    cursor.removeSelectedText()
    editor.setTextCursor(cursor)
    editor.document().setModified(False)
    assert editor.get_text_with_eol() == ""

    # Test the ability to deselect a selected area
    editor.set_text(base_editor_text)
    editor.selectAll()
    assert editor.get_selection_range() == (0, 2)
    editor.clear_selection()
    assert editor.get_selection_range() == (0, 0)


def test_insert_remove_line_start(editor):
    """
    Tests the ability to remove and insert characters from/to the beginning of a line.
    """
    qtbot, editor = editor

    # Set a block of text and make sure it is visible
    editor.set_text(base_editor_text)
    editor.insert_line_start("# ", 0)
    editor.document().setModified(False)
    assert editor.get_text_with_eol() == "# " + base_editor_text

    # Remove the comment character from the line
    editor.remove_line_start("# ", 0)
    editor.document().setModified(False)
    assert editor.get_text_with_eol() == base_editor_text


def test_indent_unindent(editor):
    """
    Check to make sure that indent and un-indent work properly.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Indent the text and check
    editor.selectAll()
    qtbot.keyClick(editor, Qt.Key_Tab)
    editor.document().setModified(False)
    assert editor.get_text_with_eol() != base_editor_text

    # Unindent the code with a direct method call and check
    editor.selectAll()
    start_line, end_line = editor.get_selection_range()
    # +1 here to compesate for how black wants the multi-line string
    editor.undo_indent(list(range(start_line, end_line + 1)))
    editor.document().setModified(False)
    assert editor.get_text_with_eol() == base_editor_text

    # Indent the code again with a direct method call and check
    editor.selectAll()
    start_line, end_line = editor.get_selection_range()
    editor.do_indent(list(range(start_line, end_line)))
    editor.document().setModified(False)
    assert editor.get_text_with_eol() != base_editor_text

    # Unindent the code again with a keystroke
    editor.selectAll()
    qtbot.keyClick(editor, Qt.Key_Backtab)
    editor.document().setModified(False)
    assert editor.get_text_with_eol() == base_editor_text

    # Indent just the second line
    editor.clear_selection()
    editor.do_indent([1])
    assert editor.get_text_with_eol() != base_editor_text


def test_set_color_scheme(editor):
    """
    Make sure that the color theme can be switched without error.
    """
    qtbot, editor = editor

    editor.set_color_scheme("Light")
    editor.set_color_scheme("Dark")


def test_go_to_line(editor):
    """
    Tests to make sure the caller can set the current line of the code.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Make sure the line changes
    editor.go_to_line(1)
    cursor = editor.textCursor()
    block = cursor.block()
    assert (block.blockNumber() + 1) == 1
    editor.go_to_line(2)
    cursor = editor.textCursor()
    block = cursor.block()
    assert (block.blockNumber() + 1) == 2


def test_toggle_comment(editor):
    """
    Tests to make sure that lines can be commented/uncommented.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Try commenting and uncommenting a single line
    editor.go_to_line(1)
    editor.toggle_comment()
    assert editor.get_text_with_eol() != base_editor_text
    editor.toggle_comment()
    assert editor.get_text_with_eol() == base_editor_text

    # Try commenting and uncommenting multiple lines
    editor.selectAll()
    editor.toggle_comment()
    assert editor.get_text_with_eol() != base_editor_text
    editor.selectAll()
    editor.toggle_comment()
    assert editor.get_text_with_eol() == base_editor_text


def test_highlight_current_line(editor):
    """
    Make sure the current line can be highlighted without error.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Highlight the first line
    editor.go_to_line(1)
    editor.highlight_current_line()


def test_set_remove_breakpoints(editor):
    """
    Make sure the breakpoints can be added and removed without error.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Toggle breakpoints and check that they are there
    assert not editor.line_has_breakpoint(2)
    editor.toggle_breakpoint(2)
    assert editor.line_has_breakpoint(2)
    editor.toggle_breakpoint(2)
    assert not editor.line_has_breakpoint(2)


def test_search(editor):
    """
    Tests the search functionality.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Test with no search match
    editor.search_widget.on_search_text_changed("~")
    assert editor.search_widget.match_label.text() == "0 matches"

    # Check to see that various search texts change the search controls
    editor.search_widget.on_search_text_changed("cq")
    assert editor.search_widget.match_label.text() == "1 of 2"

    # Make sure advancing to the next and previous matches works properly
    editor.search_widget.find_next()
    assert editor.search_widget.match_label.text() == "2 of 2"
    editor.search_widget.find_previous()
    assert editor.search_widget.match_label.text() == "1 of 2"

    # Make sure the show and hide search works
    editor.search_widget.show_search()
    assert editor.search_widget.isVisible()
    editor.search_widget.hide_search()
    assert not editor.search_widget.isVisible()

    # Test hotkeys
    qtbot.keyClick(editor, Qt.Key_F, modifier=Qt.ControlModifier)
    assert editor.search_widget.isVisible()
    qtbot.keyClick(editor, Qt.Key_F3)
    qtbot.keyClick(editor, Qt.Key_F3, modifier=Qt.AltModifier)


def test_line_number_area(editor):
    """
    Tests to make sure the line number area on the left of the editor is working correctly.
    """
    qtbot, editor = editor

    # Set the base text
    editor.set_text(base_editor_text)

    # Make sure the size hint can be retrieved without error
    editor.line_number_area.sizeHint()

    # Try to simulate a mouse click in the line number area
    pos = QPoint(10, 10)
    qtbot.mouseClick(editor.line_number_area, Qt.LeftButton, pos=pos)


def test_console(main):
    qtbot, win = main

    console = win.components["console"]

    # test execute_command
    a = []
    console.push_vars({"a": a})
    console.execute_command("a.append(1)")
    assert len(a) == 1

    # test print_text
    pos_orig = console._prompt_pos
    console.print_text("a")
    assert console._prompt_pos == pos_orig + len("a")

    # test reset of the console contents
    console.reset_console()
    assert len(console._control.toPlainText()) <= 10


def test_viewer(main):

    qtbot, win = main

    viewer = win.components["viewer"]

    # not sure how to test this, so only smoke tests

    # trigger all 'View' actions
    actions = viewer._actions["View"]
    for a in actions:
        a.trigger()


code_module = """def dummy(): return True"""

code_import = """from module import dummy
assert(dummy())"""


def test_module_import(main, tmp_path, monkeypatch):

    qtbot, win = main

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    traceback_view = win.components["traceback_viewer"]

    # isolate test files in a temp directory
    monkeypatch.chdir(tmp_path)

    # save the dummy module
    module_file = tmp_path / "module.py"
    module_file.write_text(code_module)

    # run the code importing this module
    script_file = tmp_path / "main.py"
    script_file.write_text(code_import)
    editor.load_from_file(str(script_file))
    debugger._actions["Run"][0].triggered.emit()

    # verify that no exception was generated
    assert traceback_view.current_exception.text() == ""


def test_auto_fit_view(main_clean):

    def concat(eye, proj, scale):
        return eye + proj + (scale,)

    def approx_view_properties(eye, proj, scale):

        return pytest.approx(eye + proj + (scale,))

    qtbot, win = main_clean

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    viewer = win.components["viewer"]
    object_tree = win.components["object_tree"]

    view = viewer.canvas.view
    viewer.preferences["Fit automatically"] = False
    eye0, proj0, scale0 = view.Eye(), view.Proj(), view.Scale()
    # check if camera position is adjusted automatically when rendering for the
    # first time
    debugger.render()
    eye1, proj1, scale1 = view.Eye(), view.Proj(), view.Scale()
    assert concat(eye0, proj0, scale0) != approx_view_properties(eye1, proj1, scale1)

    # check if camera position is not changed fter code change
    editor.set_text(code_bigger_object)
    debugger.render()
    eye2, proj2, scale2 = view.Eye(), view.Proj(), view.Scale()
    assert concat(eye1, proj1, scale1) == approx_view_properties(eye2, proj2, scale2)

    # check if position is adjusted automatically after erasing all objects
    object_tree.removeObjects()
    debugger.render()
    eye3, proj3, scale3 = view.Eye(), view.Proj(), view.Scale()
    assert concat(eye2, proj2, scale2) != approx_view_properties(eye3, proj3, scale3)

    # check if position is adjusted automatically if settings are changed
    viewer.preferences["Fit automatically"] = True
    editor.set_text(code)
    debugger.render()
    eye4, proj4, scale4 = view.Eye(), view.Proj(), view.Scale()
    assert concat(eye3, proj3, scale3) != approx_view_properties(eye4, proj4, scale4)


def test_preserve_properties(main):
    qtbot, win = main

    debugger = win.components["debugger"]
    debugger._actions["Run"][0].triggered.emit()

    object_tree = win.components["object_tree"]
    object_tree.preferences["Preserve properties on reload"] = True

    assert object_tree.CQ.childCount() == 1
    props = object_tree.CQ.child(0).properties
    props["Display mode"] = "Wireframe"

    debugger._actions["Run"][0].triggered.emit()

    assert object_tree.CQ.childCount() == 1
    props = object_tree.CQ.child(0).properties
    assert props["Display mode"] == "Wireframe"
    assert object_tree.CQ.child(0).display_mode is DisplayMode.WIREFRAME


def test_display_mode_defaults_to_shaded(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]

    assert object_tree.CQ.child(0).display_mode is DisplayMode.SHADED
    assert object_tree.global_mode is GlobalMode.AS_SET


def test_base_transparency_captured_from_script_alpha(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]

    editor.set_text(
        "import cadquery as cq\n"
        'r = cq.Workplane("XY").box(1, 1, 1)\n'
        'show_object(r, options={"alpha": 0.3})\n'
    )
    debugger._actions["Run"][0].triggered.emit()

    # make_AIS inverts alpha: alpha=0.3 -> OCCT transparency 0.7
    assert object_tree.CQ.child(0).base_transparency == pytest.approx(0.7, abs=1e-6)


def test_display_modes_payload_resolves_global_override(main_multi):
    qtbot, win = main_multi

    object_tree = win.components["object_tree"]
    object_tree.CQ.child(0).display_mode = DisplayMode.HIDDEN
    object_tree.CQ.child(1).display_mode = DisplayMode.WIREFRAME

    with qtbot.waitSignal(object_tree.sigDisplayModesChanged) as blocker:
        object_tree.setGlobalMode(GlobalMode.SHADED)

    payload = blocker.args[0]
    modes = [mode for _, mode, _ in payload]

    # The override never unhides child 0, and it does replace child 1's wireframe.
    assert modes == [DisplayMode.HIDDEN, DisplayMode.SHADED]


def test_transparent_uses_the_preference_and_shaded_restores_base(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    object_tree.preferences["Transparency level"] = 0.42
    item = object_tree.CQ.child(0)

    with qtbot.waitSignal(object_tree.sigDisplayModesChanged) as blocker:
        item.display_mode = DisplayMode.TRANSPARENT
    assert blocker.args[0][0][2] == pytest.approx(0.42)

    with qtbot.waitSignal(object_tree.sigDisplayModesChanged) as blocker:
        item.display_mode = DisplayMode.SHADED
    assert blocker.args[0][0][2] == pytest.approx(item.base_transparency)


def test_selection(main_multi, mocker):

    qtbot, win = main_multi

    viewer = win.components["viewer"]
    object_tree = win.components["object_tree"]

    CQ = object_tree.CQ
    obj1 = CQ.child(0)
    obj2 = CQ.child(1)

    # export with two selected objects
    obj1.setSelected(True)
    obj2.setSelected(True)

    object_tree._export_STEP_action.triggered.emit()
    imported = cq.importers.importStep("out.step")
    assert len(imported.solids().vals()) == 2

    # export with one selected objects
    obj2.setSelected(False)

    object_tree._export_STEP_action.triggered.emit()
    imported = cq.importers.importStep("out.step")
    assert len(imported.solids().vals()) == 1

    # export with one selected objects
    obj1.setSelected(False)
    CQ.setSelected(True)

    object_tree._export_STEP_action.triggered.emit()
    imported = cq.importers.importStep("out.step")
    assert len(imported.solids().vals()) == 2

    # check if viewer and object tree are properly connected
    CQ.setSelected(False)
    obj1.setSelected(True)
    obj2.setSelected(True)
    ctx = viewer._get_context()
    ctx.InitSelected()
    shapes = []

    while ctx.MoreSelected():
        shapes.append(ctx.SelectedShape())
        ctx.NextSelected()
    assert len(shapes) == 2

    viewer.fit()
    qtbot.mouseClick(viewer.canvas, Qt.LeftButton)

    assert len(object_tree.tree.selectedItems()) == 0

    viewer.sigObjectSelected.emit([obj1.shape_display.wrapped])
    assert len(object_tree.tree.selectedItems()) == 1

    # go through different handleSelection paths
    # one extra Down vs. before: the global-mode row now precedes "CQ models"
    qtbot.mouseClick(object_tree.tree, Qt.LeftButton)
    qtbot.keyClick(object_tree.tree, Qt.Key_Down)
    qtbot.keyClick(object_tree.tree, Qt.Key_Down)
    qtbot.keyClick(object_tree.tree, Qt.Key_Down)
    qtbot.keyClick(object_tree.tree, Qt.Key_Down)
    qtbot.keyClick(object_tree.tree, Qt.Key_Down)

    # helpers have their own tree, so an empty CQ root is the one row left
    # with nothing to export
    object_tree.removeObjects()
    object_tree.tree.setCurrentItem(object_tree.CQ)

    assert object_tree._export_STL_action.isEnabled() == False
    assert object_tree._export_STEP_action.isEnabled() == False
    assert object_tree._clear_current_action.isEnabled() == False
    assert object_tree.properties_editor.isEnabled() == False


def test_closing(main_clean_do_not_close):

    qtbot, win = main_clean_do_not_close

    editor = win.components["editor"]

    # make sure that windows is visible
    assert win.isVisible()

    # should not quit
    win.close()
    assert win.isVisible()

    # should quit
    editor.reset_modified()
    win.close()
    assert not win.isVisible()


def test_check_for_updates(main, mocker):

    qtbot, win = main

    # patch requests
    import requests

    mocker.patch.object(
        requests.models.Response,
        "json",
        return_value=[{"tag_name": "0.0.2", "draft": False}],
    )

    # stub QMessageBox about
    about_stub = mocker.stub()
    mocker.patch.object(QMessageBox, "about", about_stub)

    import cadquery

    cadquery.__version__ = "0.0.1"
    win.check_for_cq_updates()
    assert about_stub.call_args[0][1] == "Updates available"

    cadquery.__version__ = "0.0.3"
    win.check_for_cq_updates()
    assert about_stub.call_args[0][1] == "No updates available"


@pytest.mark.skipif(
    sys.platform.startswith("linux"), reason="Segfault workaround for linux"
)
def test_screenshot(main, mocker):

    qtbot, win = main

    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=("out.png", ""))

    viewer = win.components["viewer"]
    viewer._actions["Tools"][0].triggered.emit()

    assert os.path.exists("out.png")


def test_resize(main):

    qtbot, win = main
    editor = win.components["editor"]

    editor.hide()
    qtbot.wait(50)
    editor.show()
    qtbot.wait(50)


code_simple_step = """import cadquery as cq
imported = cq.importers.importStep('shape.step')
"""


def test_relative_references(main):

    # create code with a relative reference in a subdirectory
    p = Path("test_relative_references")
    p.mkdir_p()
    p_code = p.joinpath("code.py")
    p_code.write_text(code_simple_step)
    # create the referenced step file
    shape = cq.Workplane("XY").box(1, 1, 1)
    p_step = p.joinpath("shape.step")
    export(shape, "step", p_step)
    # open code
    qtbot, win = main
    editor = win.components["editor"]
    editor.load_from_file(p_code)
    # render
    debugger = win.components["debugger"]
    debugger._actions["Run"][0].triggered.emit()
    # assert no errors
    traceback_view = win.components["traceback_viewer"]
    assert traceback_view.current_exception.text() == ""
    # assert one object has been rendered
    obj_tree_comp = win.components["object_tree"]
    assert obj_tree_comp.CQ.childCount() == 1
    # clean up
    p_code.remove_p()
    p_step.remove_p()
    p.rmdir_p()


code_color = """
import cadquery as cq
result = cq.Workplane("XY" ).box(1, 1, 1)

show_object(result, name ='1')
show_object(result, name ='2', options=dict(alpha=0.5,color='red',edgecolor="white"))
show_object(result, name ='3', options=dict(alpha=0.5,color='#ff0000',edgecolor="#ff0000"))
show_object(result, name ='4', options=dict(alpha=0.5,color=(255,0,0),edgecolor=(0,0,255)))
show_object(result, name ='5', options=dict(alpha=0.5,color=(1.0,0,0),edgecolor=(0.0,0.0,1.0)))
show_object(result, name ='6', options=dict(rgba=(1.0,0,0,0.5),edgecolor=(0.0,0.0,1.0)))
show_object(result, name ='7', options=dict(color=('ff','cc','dd')))
"""


def test_render_colors(main_clean):

    qtbot, win = main_clean

    obj_tree = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    log = win.components["log"]

    editor.set_text(code_color)
    debugger._actions["Run"][0].triggered.emit()

    CQ = obj_tree.CQ

    # object 1 (defualt color)
    assert not CQ.child(0).ais.HasColor()

    # object 2
    r, g, b, a = get_rgba(CQ.child(1).ais)
    assert a == 0.5
    assert r == 1.0
    assert g == 0.0

    # object 3
    r, g, b, a = get_rgba(CQ.child(2).ais)
    assert a == 0.5
    assert r == 1.0

    # object 4
    r, g, b, a = get_rgba(CQ.child(3).ais)
    assert a == 0.5
    assert r == 1.0

    # object 5
    r, g, b, a = get_rgba(CQ.child(4).ais)
    assert a == 0.5
    assert r == 1.0

    # object 6
    r, g, b, a = get_rgba(CQ.child(5).ais)
    assert a == 0.5
    assert r == 1.0

    # check if error occured
    qtbot.wait(100)
    assert "Unknown color format" in log.toPlainText().splitlines()[-1]


def test_render_colors_console(main_clean):

    qtbot, win = main_clean

    obj_tree = win.components["object_tree"]
    log = win.components["log"]
    console = win.components["console"]

    console.execute_command(code_color)

    CQ = obj_tree.CQ

    # object 1 (defualt color)
    assert not CQ.child(0).ais.HasColor()

    # object 2
    r, g, b, a = get_rgba(CQ.child(1).ais)
    assert a == 0.5
    assert r == 1.0

    # object 3
    r, g, b, a = get_rgba(CQ.child(2).ais)
    assert a == 0.5
    assert r == 1.0

    # object 4
    r, g, b, a = get_rgba(CQ.child(3).ais)
    assert a == 0.5
    assert r == 1.0

    # object 5
    r, g, b, a = get_rgba(CQ.child(4).ais)
    assert a == 0.5
    assert r == 1.0

    # object 6
    r, g, b, a = get_rgba(CQ.child(5).ais)
    assert a == 0.5
    assert r == 1.0

    # check if error occured
    qtbot.wait(100)
    assert "Unknown color format" in log.toPlainText().splitlines()[-1]


code_shading = """
import cadquery as cq

res1 = cq.Workplane('XY').box(5, 7, 5)
res2 = cq.Workplane('XY').box(8, 5, 4)
show_object(res1)
show_object(res2,options={"alpha":0})
"""


def test_shading_aspect(main_clean):

    qtbot, win = main_clean

    obj_tree = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]

    editor.set_text(code_shading)
    debugger._actions["Run"][0].triggered.emit()

    CQ = obj_tree.CQ

    # get material aspects
    ma1 = CQ.child(0).ais.Attributes().ShadingAspect().Material()
    ma2 = CQ.child(1).ais.Attributes().ShadingAspect().Material()

    # verify that they are the same
    assert ma1.Shininess() == ma2.Shininess()


def test_confirm_new(monkeypatch, editor):

    qtbot, editor = editor

    # check that initial state is as expected
    assert editor.modified == False

    editor.document().setPlainText(code)
    assert editor.modified == True

    # monkeypatch the confirmation dialog and run both scenarios
    def cancel(*args, **kwargs):
        return QMessageBox.No

    def ok(*args, **kwargs):
        return QMessageBox.Yes

    monkeypatch.setattr(QMessageBox, "question", staticmethod(cancel))

    editor.new()
    assert editor.modified == True
    assert conv_line_ends(editor.get_text_with_eol()) == code

    monkeypatch.setattr(QMessageBox, "question", staticmethod(ok))

    editor.new()
    assert editor.modified == False
    assert editor.get_text_with_eol() == ""


code_show_topods = """
import cadquery as cq
result = cq.Workplane("XY" ).box(1, 1, 1)

show_object(result.val().wrapped)
"""


def test_render_topods(main):

    qtbot, win = main

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]

    # check that object was rendered
    assert obj_tree_comp.CQ.childCount() == 1

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_show_topods)
    debugger._actions["Run"][0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 1

    # test rendering of topods object via console
    console.execute("show(result.val().wrapped)")
    assert obj_tree_comp.CQ.childCount() == 2

    # test rendering of list of topods object via console
    console.execute("show([result.val().wrapped,result.val().wrapped])")
    assert obj_tree_comp.CQ.childCount() == 3


code_show_shape_list = """
import cadquery as cq
result1 = cq.Workplane("XY" ).box(1, 1, 1).val()
result2 = cq.Workplane("XY",origin=(0,1,1)).box(1, 1, 1).val()

show_object(result1)
show_object([result1,result2])
"""


def test_render_shape_list(main):

    qtbot, win = main

    log = win.components["log"]

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_show_shape_list)
    debugger._actions["Run"][0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 2

    # test rendering of Shape via console
    console.execute("show(result1)")
    console.execute("show([result1,result2])")
    assert obj_tree_comp.CQ.childCount() == 4

    # smoke test exception in show
    console.execute('show("a")')


code_show_assy = """import cadquery as cq
result1 = cq.Workplane("XY" ).box(3, 3, 0.5)
assy = cq.Assembly()
assy.add(result1)

show_object(assy)
"""


def test_render_assy(main):

    qtbot, win = main

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_show_assy)
    debugger._actions["Run"][0].triggered.emit()
    qtbot.wait(500)
    assert obj_tree_comp.CQ.childCount() == 1

    # test rendering via console
    console.execute("show(assy)")
    qtbot.wait(500)
    assert obj_tree_comp.CQ.childCount() == 2


code_show_ais = """import cadquery as cq
from cadquery.occ_impl.assembly import toCAF

import OCP

result1 = cq.Workplane("XY" ).box(3, 3, 0.5)
assy = cq.Assembly()
assy.add(result1)

lab, doc = toCAF(assy)
ais = OCP.XCAFPrs.XCAFPrs_AISObject(lab)

show_object(ais)
"""


def test_render_ais(main):

    qtbot, win = main

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_show_ais)
    debugger._actions["Run"][0].triggered.emit()
    qtbot.wait(500)
    assert obj_tree_comp.CQ.childCount() == 1

    # test rendering via console
    console.execute("show(ais)")
    qtbot.wait(500)
    assert obj_tree_comp.CQ.childCount() == 2


code_show_sketch = """import cadquery as cq

s1 = cq.Sketch().rect(1,1)
s2 = cq.Sketch().segment((0,0), (0,3.),"s1")

show_object(s1)
show_object(s2)
"""


def test_render_sketch(main):

    qtbot, win = main

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_show_sketch)
    debugger._actions["Run"][0].triggered.emit()
    qtbot.wait(500)
    assert obj_tree_comp.CQ.childCount() == 2

    # test rendering via console
    console.execute("show(s1); show(s2)")
    qtbot.wait(500)
    assert obj_tree_comp.CQ.childCount() == 4


def test_window_title(monkeypatch, main):

    fname = "test_window_title.py"

    with open(fname, "w") as f:
        f.write(code)

    qtbot, win = main

    # monkeypatch QFileDialog methods
    def filename(*args, **kwargs):
        return fname, None

    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(filename))

    win.components["editor"].open()
    assert win.windowTitle().endswith(fname)

    # handle a new file
    win.components["editor"].new()
    # I don't really care what the title is, as long as it's not a filename
    assert not win.windowTitle().endswith(".py")


def test_module_discovery(tmp_path, editor):

    qtbot, editor = editor
    with open(tmp_path.joinpath("main.py"), "w") as f:
        f.write("import b")

    assert editor.get_imported_module_paths(str(tmp_path.joinpath("main.py"))) == []

    tmp_path.joinpath("b.py").touch()

    assert editor.get_imported_module_paths(str(tmp_path.joinpath("main.py"))) == [
        str(tmp_path.joinpath("b.py"))
    ]


def test_launch_syntax_error(tmp_path):

    # verify app launches when input file is bad
    win = MainWindow()

    inputfile = Path(tmp_path).joinpath("syntax_error.py")
    modify_file("print(", inputfile)
    editor = win.components["editor"]
    editor.autoreload(True)
    editor.preferences["Autoreload: watch imported modules"] = True
    editor.load_from_file(inputfile)

    win.show()
    assert win.isVisible()


def test_dock_separator_width(main_clean):

    qtbot, win = main_clean

    # separators are widened through a style proxy, not a stylesheet: a
    # stylesheet on the main window would break palette based theming (#595)
    assert win.styleSheet() == ""
    assert win.style().pixelMetric(QStyle.PM_DockWidgetSeparatorExtent, None, win) >= 6

    # child widgets keep the application style
    editor = win.components["editor"]
    assert editor.style().objectName() == QApplication.instance().style().objectName()


def test_dock_separator_style_widens_small_extents(qtbot):

    base = QStyleFactory.create("Windows")
    assert base.pixelMetric(QStyle.PM_DockWidgetSeparatorExtent) < 6

    style = DockSeparatorStyle(base)

    assert style.pixelMetric(QStyle.PM_DockWidgetSeparatorExtent) == 6


code_import_module_makebox = """
from module_makebox import *
z = 1
r = makebox(z)
"""

code_module_makebox = """
import cadquery as cq
def makebox(z):
    zval = z + 1
    return cq.Workplane().box(1, 1, zval)
"""


def test_reload_import_handle_error(tmp_path, main):

    TIMEOUT = 500
    qtbot, win = main
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    traceback_view = win.components["traceback_viewer"]

    editor.autoreload(True)
    editor.preferences["Autoreload: watch imported modules"] = True

    # save the module and top level script files
    module_file = Path(tmp_path).joinpath("module_makebox.py")
    script = Path(tmp_path).joinpath("main.py")
    modify_file(code_module_makebox, module_file)
    modify_file(code_import_module_makebox, script)

    # run, verify that no exception was generated
    editor.load_from_file(script)
    debugger._actions["Run"][0].triggered.emit()
    assert traceback_view.current_exception.text() == ""

    # save the module with an error
    with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
        lines = code_module_makebox.splitlines()
        lines.remove("    zval = z + 1")  # introduce NameError
        lines = "\n".join(lines)
        modify_file(lines, module_file)

    # verify NameError is generated
    debugger._actions["Run"][0].triggered.emit()
    assert "NameError" in traceback_view.current_exception.text()

    # revert the error, verify rerender is triggered
    with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
        modify_file(code_module_makebox, module_file)

    # verify that no exception was generated
    debugger._actions["Run"][0].triggered.emit()
    assert traceback_view.current_exception.text() == ""


def test_modulefinder(tmp_path, main):

    TIMEOUT = 500
    qtbot, win = main
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    traceback_view = win.components["traceback_viewer"]
    log = win.components["log"]

    editor.autoreload(True)
    editor.preferences["Autoreload: watch imported modules"] = True

    script = Path(tmp_path).joinpath("main.py")
    Path(tmp_path).joinpath("emptydir").mkdir()
    modify_file("#import emptydir", script)
    editor.load_from_file(script)
    with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
        modify_file("import emptydir", script)

    qtbot.wait(100)
    assert "Cannot determine imported modules" in log.toPlainText().splitlines()[-1]


def test_show_all(main):

    qtbot, win = main

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    object_tree = win.components["object_tree"]

    # remove all objects
    object_tree.removeObjects()
    assert object_tree.CQ.childCount() == 0

    # add code wtih Shape, Workplane, Assy, Sketch
    editor.set_text(code_show_all)

    # Run and check if all are shown
    debugger._actions["Run"][0].triggered.emit()

    assert object_tree.CQ.childCount() == 4


code_randcolor = """import cadquery as cq
b = cq.Workplane().box(8, 3, 4)
for i in range(10):
    show_object(b.translate((0,5*i,0)), options=rand_color(alpha=0))
    show_object(b.translate((0,5*i,0)), options=rand_color(0, True))
"""


def test_randcolor(main):

    qtbot, win = main

    obj_tree_comp = win.components["object_tree"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]
    console = win.components["console"]

    # check that object was removed
    obj_tree_comp._toolbar_actions[0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 0

    # check that object was rendered usin explicit show_object call
    editor.set_text(code_randcolor)
    debugger._actions["Run"][0].triggered.emit()
    assert obj_tree_comp.CQ.childCount() == 2 * 10


code_show_wo_name = """
import cadquery as cq

res = cq.Workplane().box(1,1,1)

show_object(res)
show_object(cq.Workplane().box(1,1,1))
"""


def test_show_without_name(main):

    qtbot, win = main

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    object_tree = win.components["object_tree"]

    # remove all objects
    object_tree.removeObjects()
    assert object_tree.CQ.childCount() == 0

    # add code wtih Shape, Workplane, Assy, Sketch
    editor.set_text(code_show_wo_name)

    # Run and check if all are shown
    debugger._actions["Run"][0].triggered.emit()

    assert object_tree.CQ.childCount() == 2

    # Check the name of the first object
    assert object_tree.CQ.child(0).text(NAME_COL) == "res"

    # Check that the name of the seconf object is an int
    int(object_tree.CQ.child(1).text(NAME_COL))


def test_print_redirect(main):
    qtbot, win = main

    editor = win.components["editor"]
    debugger = win.components["debugger"]
    log = win.components["log"]

    editor.set_text(r"""print("\x1b[1mfoo\x1b[0m\nbar")""")
    debugger._actions["Run"][0].triggered.emit()

    qtbot.wait(100)
    assert "foo\nbar" in log.toPlainText()


def test_log_clear(main):
    """
    Makes sure that the log can be cleared.
    """
    qtbot, win = main

    log = win.components["log"]
    log.clear_log()
    assert log.toPlainText() == ""


def test_light_dark_mode(main):
    """
    Tests that the app does switch between light and dark mode.
    """
    from PyQt5.QtGui import QPalette

    qtbot, win = main

    # Change to dark mode
    win.preferences["Light/Dark Theme"] = "Dark"
    win.preferencesChanged(None, None)

    # Retireve the toolbar so that we can check its style
    toolbar = win.toolbar

    # Get the dark mode stylesheet for the toolbar
    dark_pal = win.toolbar.palette()
    dark_bg = dark_pal.color(QPalette.Background).rgb()

    # Change to light mode
    win.preferences["Light/Dark Theme"] = "Light"
    win.preferencesChanged(None, None)

    # Get the light mode stylesheet for the toolbar
    light_pal = win.toolbar.palette()
    light_bg = light_pal.color(QPalette.Background).rgb()

    # Check that the dark mode stylesheet is different from the light mode stylesheet
    assert dark_bg != light_bg


def test_autocomplete(main):
    qtbot, win = main

    editor = win.components["editor"]

    # Set some text that should give a couple of auto-complete options
    editor.set_text(r"""import cadquery as cq\nres = cq.W""")

    # Set the cursor position to the end of the text
    editor.set_cursor_position(len(editor.get_text_with_eol()))

    # Trigger auto-complete
    editor._trigger_autocomplete()
    qtbot.wait(100)

    # Check that the completion list has two items
    assert len(editor.completion_list) == 2

    # Select the first item in the completion list
    editor.completion_list.setCurrentRow(1)

    # Wait for the completion to be applied
    qtbot.wait(100)

    # Simulate a click on the second item in the list
    editor.completion_list.itemClicked.emit(editor.completion_list.item(1))

    # Wait for the completion to be applied
    qtbot.wait(100)

    # Check that the text has been completed
    assert (
        editor.get_text_with_eol() == r"""import cadquery as cq\nres = cq.Workplane"""
    )

    # Set some text that should give a couple of auto-complete options
    editor.set_text(r"""import cadquery as cq\nres = cq.Workplane()""")

    # Set the cursor position to the end of the text
    editor.set_cursor_position(len(editor.get_text_with_eol()) - 1)

    # Trigger auto-complete
    editor._trigger_autocomplete()
    qtbot.wait(100)

    # Check to make sure that the auto-complete trigger removed the last ")"
    assert (
        editor.get_text_with_eol() == r"""import cadquery as cq\nres = cq.Workplane("""
    )


def _complete(qtbot, editor, text, completion):
    """
    Triggers auto-complete at the end of text and selects the given completion.
    """

    editor.set_text(text)
    editor.set_cursor_position(len(text))

    editor._trigger_autocomplete()
    qtbot.wait(100)

    items = editor.completion_list.findItems(completion, Qt.MatchExactly)
    assert items

    editor.completion_list.itemClicked.emit(items[0])
    qtbot.wait(100)

    return editor.toPlainText()


@pytest.mark.parametrize(
    "text,completion,expected",
    [
        # Bare identifier with no period anywhere in the document
        ("res = 1\nprin", "print", "res = 1\nprint"),
        # Bare identifier after an earlier line that contains a period
        (
            "import cadquery as cq\nres = cq.Workplane()\nprin",
            "print",
            "import cadquery as cq\nres = cq.Workplane()\nprint",
        ),
        # Bare function call signature with a period on an earlier line
        (
            "import cadquery as cq\nres = cq.Workplane()\nx = abs(",
            "abs(x)",
            "import cadquery as cq\nres = cq.Workplane()\nx = abs(x)",
        ),
        # Dotted completion
        (
            "import cadquery as cq\nres = cq.W",
            "Workplane",
            "import cadquery as cq\nres = cq.Workplane",
        ),
    ],
)
def test_autocomplete_replaces_current_token(editor, text, completion, expected):
    """
    Only the identifier being completed should be replaced (#599).
    """

    qtbot, editor = editor

    assert _complete(qtbot, editor, text, completion) == expected


# Skip this test on Linux due to a known issue with Qt and keystrokes
@pytest.mark.skipif(
    sys.platform.startswith("linux"), reason="Known issue with Qt keystrokes"
)
def test_autocomplete_keystrokes(main):
    """
    Tests that the user keystrokes will have the intended effect on the UI.
    """

    qtbot, win = main

    editor = win.components["editor"]

    # Make sure the editor is focused
    editor.setFocus()
    qtbot.waitExposed(editor)

    # Set some text that should give a couple of auto-complete options
    editor.set_text(r"""import cadquery as cq\nres = cq.""")

    # Set the cursor position to the end of the text
    editor.set_cursor_position(len(editor.get_text_with_eol()))

    # Inject the Alt+/ key combo
    qtbot.keyClick(editor, Qt.Key_Slash, modifier=Qt.AltModifier)
    qtbot.wait(250)

    # Check that the completion list is visible
    assert editor.completion_list.isVisible()

    # Select the first item in the completion list with the Return key
    qtbot.keyClick(editor.completion_list, Qt.Key_Return)
    qtbot.wait(250)
    # Check that the text has been completed
    assert editor.get_text_with_eol() == r"""import cadquery as cq\nres = cq.Assembly"""

    # Reset for the next test
    editor.set_text(r"""import cadquery as cq\nres = cq.Workplane().box(""")

    # Set the cursor position to the end of the text
    editor.set_cursor_position(len(editor.get_text_with_eol()))

    # Inject the Alt+/ key combo
    qtbot.keyClick(editor, Qt.Key_Slash, modifier=Qt.AltModifier)
    qtbot.wait(250)

    # Check that the completion list is visible
    assert editor.completion_list.isVisible()

    # Select the first item in the completion list with the Tab key
    qtbot.keyClick(editor.completion_list, Qt.Key_Tab)
    qtbot.wait(250)

    # Check that the text has been completed
    assert (
        editor.get_text_with_eol()
        == r"""import cadquery as cq\nres = cq.Workplane().box(length,width,height,centered=True,combine=True,clean=True)"""
    )

    # Reset for the next test
    editor.set_text(r"""import cadquery as cq\nres = cq.Workplane().box(""")

    # Trigger autocomplete again
    qtbot.keyClick(editor, Qt.Key_Slash, modifier=Qt.AltModifier)
    qtbot.wait(250)

    # Check that the completion list is visible
    assert editor.completion_list.isVisible()

    # Make sure the Escape key closes the completion list
    qtbot.keyClick(editor.completion_list, Qt.Key_Escape)
    qtbot.wait(250)
    assert not editor.completion_list.isVisible()

    # Trigger autocomplete again
    qtbot.keyClick(editor, Qt.Key_Slash, modifier=Qt.AltModifier)
    qtbot.wait(250)

    # Trigger a key press that is not handled by the completion list
    qtbot.keyClick(editor.completion_list, Qt.Key_A)
    qtbot.wait(250)
    # Check that the completion list is still visible
    assert editor.completion_list.isVisible()


def test_viewer_orbit_methods(main):
    """
    Tests that mouse movements in the viewer work as expected.
    """

    qtbot, win = main

    viewer = win.components["viewer"]

    # Make sure the editor is focused
    viewer.setFocus()
    qtbot.waitExposed(viewer)

    # Simulate a drag to rotate
    qtbot.mousePress(viewer, Qt.LeftButton)
    qtbot.mouseMove(viewer, QPoint(100, 100))
    qtbot.mouseMove(viewer, QPoint(300, 300))
    qtbot.mouseRelease(viewer, Qt.LeftButton)

    # Simulate a drag to pan
    qtbot.mousePress(viewer, Qt.MiddleButton)
    event = QMouseEvent(
        QEvent.MouseMove,
        QPoint(100, 100),
        Qt.RightButton,
        Qt.RightButton,
        Qt.NoModifier,
    )
    viewer.mouseMoveEvent(event)
    event = QMouseEvent(
        QEvent.MouseMove,
        QPoint(300, 300),
        Qt.RightButton,
        Qt.RightButton,
        Qt.NoModifier,
    )
    viewer.mouseMoveEvent(event)
    qtbot.mouseRelease(viewer, Qt.MiddleButton)

    # Simulate drag to zoom
    qtbot.mousePress(viewer, Qt.RightButton)
    event = QMouseEvent(
        QEvent.MouseMove,
        QPoint(100, 100),
        Qt.RightButton,
        Qt.RightButton,
        Qt.NoModifier,
    )
    viewer.mouseMoveEvent(event)
    event = QMouseEvent(
        QEvent.MouseMove,
        QPoint(300, 300),
        Qt.RightButton,
        Qt.RightButton,
        Qt.NoModifier,
    )
    viewer.mouseMoveEvent(event)
    qtbot.mouseRelease(viewer, Qt.RightButton)

    assert True


class _WheelEvent:
    """Minimal stand-in for QWheelEvent; wheelEvent only reads these two."""

    def __init__(self, pos, delta):
        self._pos = pos
        self._delta = delta

    def pos(self):
        return self._pos

    def angleDelta(self):
        return QPoint(0, self._delta)


def test_viewer_zoom_to_mouse(main):
    """
    The 'Zoom to mouse position' preference switches wheel zooming between the
    centered SetZoom behavior and zooming toward the cursor via ZoomAtPoint.
    """

    qtbot, win = main

    viewer = win.components["viewer"]
    debugger = win.components["debugger"]
    canvas = viewer.canvas
    view = canvas.view

    # Render a shape so the view has something to zoom on
    debugger._actions["Run"][0].triggered.emit()

    # Preference off -> centered zoom, flag not set
    viewer.preferences["Zoom to mouse position"] = False
    assert canvas._zoom_to_cursor is False

    scale0 = view.Scale()
    canvas.wheelEvent(_WheelEvent(QPoint(10, 10), 120))
    assert view.Scale() != pytest.approx(scale0)

    # Preference on -> zoom toward the cursor, flag set through updatePreferences
    viewer.preferences["Zoom to mouse position"] = True
    assert canvas._zoom_to_cursor is True

    scale1 = view.Scale()
    canvas.wheelEvent(_WheelEvent(QPoint(10, 10), 120))
    assert view.Scale() != pytest.approx(scale1)

    # Both wheel directions are handled without error
    canvas.wheelEvent(_WheelEvent(QPoint(30, 30), -120))


# @pytest.mark.repeat(1)
def test_editor_autoreload(editor):

    qtbot, editor = editor

    TIMEOUT = 500

    # start out with autoreload enabled
    editor.autoreload(True)

    with open("test.py", "w") as f:
        f.write(code)

    assert editor.get_text_with_eol() == ""

    editor.load_from_file("test.py")
    assert len(editor.get_text_with_eol()) > 0

    # wait for reload.
    with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
        # modify file - NB: separate process is needed to avoid Widows quirks
        modify_file(code_bigger_object)

    # check that editor has updated file contents
    assert code_bigger_object.splitlines()[2] in editor.get_text_with_eol()

    # disable autoreload
    editor.autoreload(False)

    # Wait for reload in case it incorrectly happens. A timeout should occur
    # instead because a re-render should not be triggered with autoreload
    # disabled.
    with pytest.raises(pytestqt.exceptions.TimeoutError):
        with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
            # re-write original file contents
            modify_file(code)

    # editor should continue showing old contents since autoreload is disabled.
    assert code_bigger_object.splitlines()[2] in editor.get_text_with_eol()

    # Saving a file with autoreload disabled should not trigger a rerender.
    with pytest.raises(pytestqt.exceptions.TimeoutError):
        with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
            editor.save()

    editor.autoreload(True)

    # Saving a file with autoreload enabled should trigger a rerender.
    with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
        editor.save()


# def test_autoreload_nested(editor):

#     qtbot, editor = editor

#     TIMEOUT = 500

#     editor.autoreload(True)
#     editor.preferences["Autoreload: watch imported modules"] = True

#     with open("test_nested_top.py", "w") as f:
#         f.write(code_nested_top)

#     with open("test_nested_bottom.py", "w") as f:
#         f.write("")

#     assert editor.get_text_with_eol() == ""

#     editor.load_from_file("test_nested_top.py")
#     assert len(editor.get_text_with_eol()) > 0

#     # wait for reload.
#     with qtbot.waitSignal(editor.triggerRerender, timeout=TIMEOUT):
#         # modify file - NB: separate process is needed to avoid Windows quirks
#         modify_file(code_nested_bottom, "test_nested_bottom.py")


def test_apply_display_modes_erases_hidden_and_sets_modes(main_multi):
    from OCP.AIS import AIS_Shaded, AIS_WireFrame

    qtbot, win = main_multi

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]
    ctx = viewer._get_context()

    ais0 = object_tree.CQ.child(0).ais
    ais1 = object_tree.CQ.child(1).ais

    object_tree.CQ.child(0).display_mode = DisplayMode.HIDDEN
    object_tree.CQ.child(1).display_mode = DisplayMode.WIREFRAME

    assert not ctx.IsDisplayed(ais0)
    assert ctx.IsDisplayed(ais1)
    assert ais1.DisplayMode() == AIS_WireFrame

    # A global override must not unhide child 0.
    object_tree.setGlobalMode(GlobalMode.SHADED)

    assert not ctx.IsDisplayed(ais0)
    assert ais1.DisplayMode() == AIS_Shaded


def test_shaded_restores_script_alpha(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]
    editor = win.components["editor"]
    debugger = win.components["debugger"]

    editor.set_text(
        "import cadquery as cq\n"
        'r = cq.Workplane("XY").box(1, 1, 1)\n'
        'show_object(r, options={"alpha": 0.3})\n'
    )
    debugger._actions["Run"][0].triggered.emit()

    object_tree.preferences["Transparency level"] = 0.9
    item = object_tree.CQ.child(0)

    item.display_mode = DisplayMode.TRANSPARENT
    assert item.ais.Transparency() == pytest.approx(0.9, abs=1e-6)

    # Back to shaded: the script asked for alpha=0.3, i.e. transparency 0.7.
    # It must come back, not be forced opaque.
    item.display_mode = DisplayMode.SHADED
    assert item.ais.Transparency() == pytest.approx(0.7, abs=1e-6)


def test_shaded_unsets_transparency_when_base_is_opaque(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    item = object_tree.CQ.child(0)

    item.display_mode = DisplayMode.TRANSPARENT
    assert item.ais.Transparency() > 0

    item.display_mode = DisplayMode.SHADED
    assert item.ais.Transparency() == pytest.approx(0.0)


def test_toolbar_actions_drive_and_track_the_global_mode(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]

    wireframe = viewer._global_mode_actions[GlobalMode.WIREFRAME]
    transparent = viewer._global_mode_actions[GlobalMode.TRANSPARENT]
    shaded = viewer._global_mode_actions[GlobalMode.SHADED]

    # Nothing is checked while the global mode is AS_SET.
    assert not any(a.isChecked() for a in viewer._global_mode_actions.values())

    wireframe.trigger()
    assert object_tree.global_mode is GlobalMode.WIREFRAME
    assert wireframe.isChecked()
    assert not transparent.isChecked()
    assert not shaded.isChecked()

    transparent.trigger()
    assert object_tree.global_mode is GlobalMode.TRANSPARENT
    assert not wireframe.isChecked()
    assert transparent.isChecked()

    # Clicking the already-checked action returns to AS_SET.
    transparent.trigger()
    assert object_tree.global_mode is GlobalMode.AS_SET
    assert not any(a.isChecked() for a in viewer._global_mode_actions.values())


def test_setting_global_mode_syncs_the_toolbar(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]

    object_tree.setGlobalMode(GlobalMode.SHADED)
    assert viewer._global_mode_actions[GlobalMode.SHADED].isChecked()

    object_tree.setGlobalMode(GlobalMode.AS_SET)
    assert not any(a.isChecked() for a in viewer._global_mode_actions.values())


def test_tree_has_five_columns_with_a_visible_header(main):
    qtbot, win = main

    tree = win.components["object_tree"].tree

    assert tree.columnCount() == 5
    assert not tree.isHeaderHidden()
    assert tree.headerItem().text(4) == "Name"


def test_clicking_a_radio_sets_the_object_mode(main):
    from cq_editor.widgets.object_tree import WIREFRAME_COL

    qtbot, win = main

    object_tree = win.components["object_tree"]
    item = object_tree.CQ.child(0)

    item.mode_group.button(WIREFRAME_COL).click()

    assert item.display_mode is DisplayMode.WIREFRAME


def test_clicking_a_radio_snaps_the_global_mode_back_to_as_set(main_multi):
    from cq_editor.widgets.object_tree import TRANSPARENT_COL

    qtbot, win = main_multi

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]

    object_tree.CQ.child(1).display_mode = DisplayMode.WIREFRAME
    object_tree.setGlobalMode(GlobalMode.SHADED)
    assert viewer._global_mode_actions[GlobalMode.SHADED].isChecked()

    object_tree.CQ.child(0).mode_group.button(TRANSPARENT_COL).click()

    assert object_tree.global_mode is GlobalMode.AS_SET
    assert object_tree.CQ.child(0).display_mode is DisplayMode.TRANSPARENT
    # child 1 is released from the override and returns to its own stored mode
    assert object_tree.CQ.child(1).ais.DisplayMode() == 0  # AIS_WireFrame
    assert not any(a.isChecked() for a in viewer._global_mode_actions.values())


def test_global_row_radios_drive_the_global_mode(main):
    from cq_editor.widgets.object_tree import HIDDEN_COL, SHADED_COL

    qtbot, win = main

    object_tree = win.components["object_tree"]

    object_tree.GlobalItem.mode_group.button(SHADED_COL).click()
    assert object_tree.global_mode is GlobalMode.SHADED

    object_tree.GlobalItem.mode_group.button(HIDDEN_COL).click()
    assert object_tree.global_mode is GlobalMode.AS_SET


def test_setting_the_mode_programmatically_updates_the_radios(main):
    from cq_editor.widgets.object_tree import WIREFRAME_COL, SHADED_COL

    qtbot, win = main

    item = win.components["object_tree"].CQ.child(0)

    assert item.mode_group.button(SHADED_COL).isChecked()

    item.display_mode = DisplayMode.WIREFRAME

    assert item.mode_group.button(WIREFRAME_COL).isChecked()
    assert not item.mode_group.button(SHADED_COL).isChecked()


def _helper_checkbox(object_tree, col):

    container = object_tree.helpers_tree.itemWidget(object_tree.Helpers, col)
    return container.layout().itemAt(0).widget()


def test_helper_checkboxes_sit_under_their_axis_header(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]
    ctx = viewer._get_context()

    header_item = object_tree.helpers_tree.headerItem()
    for col, name in enumerate("XYZ"):
        line, _ = object_tree._helper_dirs[col]
        checkbox = _helper_checkbox(object_tree, col)

        assert header_item.text(col) == name
        assert checkbox.isChecked()
        assert ctx.IsDisplayed(line)

        checkbox.click()
        assert not ctx.IsDisplayed(line)

        checkbox.click()
        assert ctx.IsDisplayed(line)


def test_global_override_does_not_touch_helpers(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]
    ctx = viewer._get_context()

    line, _ = object_tree._helper_dirs[0]
    object_tree.setGlobalMode(GlobalMode.WIREFRAME)

    assert _helper_checkbox(object_tree, 0).isChecked()
    assert ctx.IsDisplayed(line)


def test_rerunning_the_script_does_not_leak_mode_radios(main):
    from PyQt5.QtWidgets import QButtonGroup, QRadioButton

    qtbot, win = main

    object_tree = win.components["object_tree"]
    debugger = win.components["debugger"]

    # run once more so "before" already reflects steady-state churn
    debugger._actions["Run"][0].triggered.emit()
    groups_before = len(object_tree.tree.findChildren(QButtonGroup))
    radios_before = len(object_tree.tree.findChildren(QRadioButton))

    debugger._actions["Run"][0].triggered.emit()
    debugger._actions["Run"][0].triggered.emit()
    debugger._actions["Run"][0].triggered.emit()

    assert object_tree.CQ.childCount() == 1
    assert len(object_tree.tree.findChildren(QButtonGroup)) == groups_before
    assert len(object_tree.tree.findChildren(QRadioButton)) == radios_before


def test_stash_unstash_reinstalls_the_mode_radios(main):
    from PyQt5.QtWidgets import QRadioButton

    qtbot, win = main

    object_tree = win.components["object_tree"]
    item = object_tree.CQ.child(0)
    item.display_mode = DisplayMode.WIREFRAME

    object_tree.stashObjects(True)
    object_tree.stashObjects(False)

    child = object_tree.CQ.child(0)
    container = object_tree.tree.itemWidget(child, 0)
    radio = container.layout().itemAt(0).widget()

    assert isinstance(radio, QRadioButton)
    assert child.mode_group.button(child.modes.index(child.display_mode)).isChecked()


def test_radio_click_after_unstash_still_drives_display_mode(main):
    from cq_editor.widgets.object_tree import TRANSPARENT_COL

    qtbot, win = main

    object_tree = win.components["object_tree"]

    object_tree.stashObjects(True)
    object_tree.stashObjects(False)

    item = object_tree.CQ.child(0)
    # go through the tree's own item widget, not item.mode_group directly -
    # this is what proves the radios installed post-unstash are both visible
    # and wired up, not merely a dangling reference to the pre-stash group
    container = object_tree.tree.itemWidget(item, TRANSPARENT_COL)
    radio = container.layout().itemAt(0).widget()
    radio.click()

    assert item.display_mode is DisplayMode.TRANSPARENT


def test_global_row_label_names_the_current_mode(main):
    from cq_editor.widgets.object_tree import NAME_COL

    qtbot, win = main

    object_tree = win.components["object_tree"]
    label = lambda: object_tree.GlobalItem.text(NAME_COL)

    assert label() == "Global: As set below"

    object_tree.setGlobalMode(GlobalMode.WIREFRAME)
    assert label() == "Global: Wireframe"

    object_tree.setGlobalMode(GlobalMode.AS_SET)
    assert label() == "Global: As set below"


def test_toolbar_click_updates_the_all_row_radios(main):
    from cq_editor.widgets.object_tree import (
        HIDDEN_COL,
        WIREFRAME_COL,
        TRANSPARENT_COL,
        SHADED_COL,
    )

    qtbot, win = main

    object_tree = win.components["object_tree"]
    viewer = win.components["viewer"]
    group = object_tree.GlobalItem.mode_group

    # HIDDEN_COL is the "as set below" slot on the All row.
    assert group.checkedId() == HIDDEN_COL

    viewer._global_mode_actions[GlobalMode.WIREFRAME].trigger()
    assert group.checkedId() == WIREFRAME_COL

    viewer._global_mode_actions[GlobalMode.TRANSPARENT].trigger()
    assert group.checkedId() == TRANSPARENT_COL

    viewer._global_mode_actions[GlobalMode.SHADED].trigger()
    assert group.checkedId() == SHADED_COL

    # Clicking the checked action returns to AS_SET, and the row follows.
    viewer._global_mode_actions[GlobalMode.SHADED].trigger()
    assert group.checkedId() == HIDDEN_COL


def test_object_radio_click_resets_the_all_row_radios(main_multi):
    from cq_editor.widgets.object_tree import HIDDEN_COL, WIREFRAME_COL

    qtbot, win = main_multi

    object_tree = win.components["object_tree"]
    group = object_tree.GlobalItem.mode_group

    object_tree.setGlobalMode(GlobalMode.SHADED)
    assert group.checkedId() != HIDDEN_COL

    # Snapping back to "as set below" must move the All row, not just the state.
    object_tree.CQ.child(0).mode_group.button(WIREFRAME_COL).click()

    assert object_tree.global_mode is GlobalMode.AS_SET
    assert group.checkedId() == HIDDEN_COL


def test_mode_radios_are_centered_in_their_columns(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    tree = object_tree.tree
    header = tree.header()

    # The branch indent insets the tree-position column's cell only. Drawn in
    # column 0 it would shift that column's radio right and shrink it while
    # columns 1-3 keep the full section width, so it belongs on the name column.
    assert tree.treePosition() == NAME_COL

    for item in (object_tree.GlobalItem, object_tree.CQ.child(0)):
        for col in range(4):
            container = tree.itemWidget(item, col)
            assert container is not None

            # Every cell must span exactly its header section, or the radio is
            # centred inside the wrong rect.
            assert container.geometry().x() == header.sectionPosition(col)
            assert container.geometry().width() == header.sectionSize(col)

            radio = container.layout().itemAt(0).widget()
            assert container.layout().itemAt(0).alignment() & Qt.AlignHCenter


code_show_assy_parts = """import cadquery as cq
box = cq.Workplane("XY").box(1, 1, 1)
cyl = cq.Workplane("XY").circle(0.3).extrude(1)

assy = cq.Assembly(name="assy")
assy.add(box, name="box")
assy.add(cyl, name="cyl", loc=cq.Location(cq.Vector(2, 0, 0)))

show_object(assy)
"""


def _show_assembly(qtbot, win):
    """Run code_show_assy_parts and hand back the (root, box, cyl) items."""

    win.components["editor"].set_text(code_show_assy_parts)
    win.components["debugger"]._actions["Run"][0].triggered.emit()
    qtbot.wait(500)

    object_tree = win.components["object_tree"]

    assert object_tree.CQ.childCount() == 1
    root = object_tree.CQ.child(0)
    assert root.childCount() == 2

    return root, root.child(0), root.child(1)


def test_assembly_parts_get_their_own_mode_radios(main):
    from PyQt5.QtWidgets import QRadioButton

    qtbot, win = main

    object_tree = win.components["object_tree"]
    header = object_tree.tree.header()
    root, box, cyl = _show_assembly(qtbot, win)

    # The root of an assembly carries no shape of its own, but it still gets a
    # row of radios so the whole subtree can be driven from it.
    for item in (root, box, cyl):
        assert item.mode_group is not None
        container = object_tree.tree.itemWidget(item, 0)
        assert isinstance(container.layout().itemAt(0).widget(), QRadioButton)

    # The parts are indented, but the indent is drawn in the name column, so
    # their radio cells still line up with the header sections.
    for col in range(4):
        container = object_tree.tree.itemWidget(box, col)
        assert container.geometry().x() == header.sectionPosition(col)
        assert container.geometry().width() == header.sectionSize(col)


def test_assembly_parts_hold_independent_modes(main):
    from OCP.AIS import AIS_WireFrame

    qtbot, win = main

    ctx = win.components["viewer"]._get_context()
    root, box, cyl = _show_assembly(qtbot, win)

    box.display_mode = DisplayMode.HIDDEN
    cyl.display_mode = DisplayMode.WIREFRAME

    assert not ctx.IsDisplayed(box.ais)
    assert ctx.IsDisplayed(cyl.ais)
    assert cyl.ais.DisplayMode() == AIS_WireFrame


def test_assembly_mode_from_the_properties_editor_cascades(main):
    from cq_editor.widgets.object_tree import HIDDEN_COL

    qtbot, win = main

    ctx = win.components["viewer"]._get_context()
    root, box, cyl = _show_assembly(qtbot, win)

    # The properties editor writes the Parameter itself - it never goes
    # through the display_mode setter, so it has to cascade all the same.
    root.properties["Display mode"] = DisplayMode.HIDDEN.value

    assert box.display_mode is DisplayMode.HIDDEN
    assert cyl.display_mode is DisplayMode.HIDDEN
    assert box.mode_group.checkedId() == HIDDEN_COL
    assert not ctx.IsDisplayed(box.ais)
    assert not ctx.IsDisplayed(cyl.ais)


def test_clicking_an_assembly_root_radio_cascades_to_its_parts(main):
    from cq_editor.widgets.object_tree import HIDDEN_COL

    qtbot, win = main

    ctx = win.components["viewer"]._get_context()
    root, box, cyl = _show_assembly(qtbot, win)

    root.mode_group.button(HIDDEN_COL).click()

    assert root.display_mode is DisplayMode.HIDDEN
    assert box.display_mode is DisplayMode.HIDDEN
    assert cyl.display_mode is DisplayMode.HIDDEN
    assert not ctx.IsDisplayed(box.ais)
    assert not ctx.IsDisplayed(cyl.ais)


def test_a_hidden_assembly_part_stays_hidden_across_a_rerun(main):
    qtbot, win = main

    object_tree = win.components["object_tree"]
    ctx = win.components["viewer"]._get_context()

    object_tree.preferences["Preserve properties on reload"] = True
    try:
        root, box, cyl = _show_assembly(qtbot, win)
        box.display_mode = DisplayMode.HIDDEN

        win.components["debugger"]._actions["Run"][0].triggered.emit()
        qtbot.wait(500)

        root = object_tree.CQ.child(0)
        box, cyl = root.child(0), root.child(1)

        assert box.display_mode is DisplayMode.HIDDEN
        assert not ctx.IsDisplayed(box.ais)
        assert ctx.IsDisplayed(cyl.ais)
    finally:
        object_tree.preferences["Preserve properties on reload"] = False


def test_rerunning_an_assembly_script_does_not_leak_mode_radios(main):
    from PyQt5.QtWidgets import QButtonGroup, QRadioButton

    qtbot, win = main

    object_tree = win.components["object_tree"]
    debugger = win.components["debugger"]

    _show_assembly(qtbot, win)
    groups_before = len(object_tree.tree.findChildren(QButtonGroup))
    radios_before = len(object_tree.tree.findChildren(QRadioButton))

    for _ in range(3):
        debugger._actions["Run"][0].triggered.emit()
        qtbot.wait(500)

    assert object_tree.CQ.childCount() == 1
    assert len(object_tree.tree.findChildren(QButtonGroup)) == groups_before
    assert len(object_tree.tree.findChildren(QRadioButton)) == radios_before


code_show_colored_assy = """import cadquery as cq
box = cq.Workplane("XY").box(1, 1, 1)

assy = cq.Assembly(name="assy")
assy.add(box, name="opaque", color=cq.Color(1, 0, 0, 1))
assy.add(box, name="translucent", color=cq.Color(0, 0, 1, 0.5), loc=cq.Location((2, 0, 0)))

show_object(assy)
"""


def test_assembly_part_colors_survive_display_modes(main):
    qtbot, win = main

    win.components["editor"].set_text(code_show_colored_assy)
    win.components["debugger"]._actions["Run"][0].triggered.emit()
    qtbot.wait(500)

    root = win.components["object_tree"].CQ.child(0)
    opaque, translucent = root.child(0), root.child(1)

    def check_colors():
        assert get_rgba(opaque.ais) == pytest.approx((1, 0, 0, 0), abs=1e-3)
        assert get_rgba(translucent.ais) == pytest.approx((0, 0, 1, 0.5), abs=1e-3)

    # A fully opaque part must keep its color too: clearing its transparency
    # must not drop the shading aspect that carries the color
    check_colors()

    for item in (opaque, translucent):
        item.display_mode = DisplayMode.TRANSPARENT
        item.display_mode = DisplayMode.SHADED

    check_colors()


def test_mode_and_axis_columns_keep_their_compact_width(main):
    from cq_editor.widgets.object_tree import MODE_COLUMN_WIDTH

    qtbot, win = main

    object_tree = win.components["object_tree"]

    # the style's minimum section size must not widen them
    assert [object_tree.tree.columnWidth(c) for c in range(4)] == [
        MODE_COLUMN_WIDTH
    ] * 4
    assert [object_tree.helpers_tree.columnWidth(c) for c in range(3)] == [
        MODE_COLUMN_WIDTH
    ] * 3


def test_header_icons_are_centered_in_their_columns(main):
    qtbot, win = main

    header = win.components["object_tree"].tree.header()

    # The icons live on the header, not the header item: QHeaderView paints a
    # section icon with AlignVCenter only, so it would otherwise sit hard left.
    assert win.components["object_tree"].tree.headerItem().icon(0).isNull()
    for col in range(4):
        assert header._icon_names[col]


def test_mode_controls_follow_dark_theme(main):
    qtbot, win = main

    tree = win.components["object_tree"].tree
    header = tree.header()

    def brightest_in_icon_column():
        image = header.grab().toImage()
        rect = QRect(
            header.sectionViewportPosition(0), 0, header.sectionSize(0), header.height()
        )
        return max(
            image.pixelColor(x, y).lightness()
            for x in range(rect.left(), rect.right())
            for y in range(rect.top(), rect.bottom())
        )

    win.preferences["Light/Dark Theme"] = "Dark"
    win.preferencesChanged(None, None)

    # Header icons are drawn in the header's text color, not qtawesome's
    # default near-black, which is invisible on the dark header
    assert brightest_in_icon_column() > 200

    # Fusion outlines the radios in a darkened Window color, so it has to
    # stand clear of the dark Base the radios are drawn on
    palette = tree.palette()
    outline = palette.color(QPalette.Window).darker(140).lightness()
    assert outline - palette.color(QPalette.Base).lightness() > 50

    win.preferences["Light/Dark Theme"] = "Light"
    win.preferencesChanged(None, None)

    assert tree.palette().color(QPalette.Window) == QApplication.palette().color(
        QPalette.Window
    )
