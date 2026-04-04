#!/usr/bin/env python3
"""
LISPRA — A LISP code editor with integrated SBCL REPL.

Copyright (C) 2024-2026 Rafik Hadfi <rafik.hadfi@gmail.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

__version__ = "1.0.0"
__author__ = "Rafik Hadfi"
__email__ = "rafik.hadfi@gmail.com"
__license__ = "GPL-3.0"

import shutil
import sys
from PyQt6.QtCore import (
    Qt, QProcess, QRegularExpression, QRect, QSize,
)
from PyQt6.QtGui import (
    QAction, QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap,
    QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat,
    QLinearGradient, QPen,
)
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QStatusBar,
    QVBoxLayout, QWidget,
)


# ---------------------------------------------------------------------------
# Syntax Highlighter
# ---------------------------------------------------------------------------
class LispHighlighter(QSyntaxHighlighter):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rules = []
        self._build_rules()

    # helpers
    @staticmethod
    def _fmt(color: str, bold=False, italic=False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setForeground(QColor(color))
        if bold:
            f.setFontWeight(QFont.Weight.Bold)
        if italic:
            f.setFontItalic(True)
        return f

    def _build_rules(self):
        # Keywords
        keywords = (
            "defun", "defmacro", "defvar", "defparameter", "defclass",
            "defmethod", "defgeneric", "defpackage", "in-package",
            "let", "let\\*", "flet", "labels", "lambda",
            "if", "cond", "when", "unless", "case", "typecase",
            "progn", "prog1", "block", "return-from", "return",
            "loop", "do", "do\\*", "dotimes", "dolist",
            "setq", "setf", "multiple-value-bind", "values",
            "funcall", "apply", "the", "declare", "declaim",
            "handler-case", "handler-bind", "restart-case",
            "unwind-protect", "catch", "throw",
            "and", "or", "not",
        )
        kw_pat = r"\b(?:" + "|".join(keywords) + r")\b"
        self._rules.append((QRegularExpression(f"(?i){kw_pat}"), self._fmt("#c792ea", bold=True)))

        # Built-in functions
        builtins = (
            "car", "cdr", "cons", "list", "list\\*", "append", "nconc",
            "mapcar", "mapcan", "mapc", "map", "reduce",
            "format", "print", "princ", "prin1", "write", "terpri",
            "read", "read-line", "parse-integer",
            "length", "nth", "elt", "aref", "svref",
            "first", "second", "third", "rest", "last", "reverse", "nreverse",
            "sort", "stable-sort", "remove", "remove-if", "remove-if-not",
            "find", "find-if", "position", "count",
            "eq", "eql", "equal", "equalp",
            "null", "atom", "listp", "numberp", "stringp", "symbolp",
            "string", "concatenate", "subseq",
            "make-instance", "slot-value",
            "error", "warn", "assert", "check-type",
            "gethash", "make-hash-table", "remhash",
            "push", "pop", "incf", "decf",
            "with-open-file", "open", "close",
            "load", "compile-file", "require", "provide",
        )
        bi_pat = r"\b(?:" + "|".join(builtins) + r")\b"
        self._rules.append((QRegularExpression(f"(?i){bi_pat}"), self._fmt("#89ddff")))

        # Reader macros: #' ' ` ,@ ,
        self._rules.append((QRegularExpression(r"#'|,@|[`',]"), self._fmt("#f78c6c")))

        # Booleans / constants
        self._rules.append((QRegularExpression(r"\b(?:t|nil)\b"), self._fmt("#ff5370")))

        # Numbers (integers, floats, ratios)
        self._rules.append((QRegularExpression(r"\b[+-]?\d+(?:\.\d*)?(?:[eEdD][+-]?\d+)?\b"), self._fmt("#f78c6c")))
        self._rules.append((QRegularExpression(r"\b\d+/\d+\b"), self._fmt("#f78c6c")))

        # :keywords
        self._rules.append((QRegularExpression(r":[a-zA-Z_\-+*/!?<>=&][a-zA-Z0-9_\-+*/!?<>=&]*"), self._fmt("#ffcb6b")))

        # Parentheses — slightly dimmed
        self._rules.append((QRegularExpression(r"[()]"), self._fmt("#676e95")))

        # Strings — handled specially in highlightBlock for multi-line
        self._string_fmt = self._fmt("#c3e88d")

        # Comments
        self._comment_fmt = self._fmt("#676e95", italic=True)

    def highlightBlock(self, text: str):
        # Apply regex rules
        for pattern, fmt in self._rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)

        # Strings (handle escaped quotes)
        self._highlight_strings(text)

        # Comments — ; to end of line (but not inside strings)
        self._highlight_comments(text)

    def _highlight_strings(self, text: str):
        # State: 0 = normal, 1 = inside string
        state = self.previousBlockState()
        if state == -1:
            state = 0

        i = 0
        start = 0
        while i < len(text):
            if state == 0:
                if text[i] == '"':
                    state = 1
                    start = i
                elif text[i] == ';':
                    # Rest is comment, stop string scanning
                    break
            else:  # inside string
                if text[i] == '\\' and i + 1 < len(text):
                    i += 1  # skip escaped char
                elif text[i] == '"':
                    self.setFormat(start, i - start + 1, self._string_fmt)
                    state = 0
            i += 1

        if state == 1:
            self.setFormat(start, len(text) - start, self._string_fmt)

        self.setCurrentBlockState(state)

    def _highlight_comments(self, text: str):
        in_string = False
        for i, ch in enumerate(text):
            if ch == '"' and (i == 0 or text[i - 1] != '\\'):
                in_string = not in_string
            elif ch == ';' and not in_string:
                self.setFormat(i, len(text) - i, self._comment_fmt)
                break


# ---------------------------------------------------------------------------
# Line-number sidebar
# ---------------------------------------------------------------------------
class LineNumberArea(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self._editor.line_number_area_paint(event)


# ---------------------------------------------------------------------------
# Code Editor
# ---------------------------------------------------------------------------
class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Font
        font = QFont()
        for family in ("Menlo", "SF Mono", "Courier New", "Courier"):
            font.setFamily(family)
            if font.exactMatch():
                break
        font.setPointSize(13)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 2)

        # Colors
        self.setStyleSheet(
            "QPlainTextEdit { background-color: #212121; color: #eeffff; "
            "selection-background-color: #3b3f51; }"
        )

        # Line numbers
        self._line_area = LineNumberArea(self)
        self.blockCountChanged.connect(self._update_line_area_width)
        self.updateRequest.connect(self._update_line_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.cursorPositionChanged.connect(self._match_parens)
        self._update_line_area_width(0)
        self._highlight_current_line()

        # Highlighter
        self._highlighter = LispHighlighter(self.document())

        # Paren match format
        self._paren_fmt = QTextCharFormat()
        self._paren_fmt.setBackground(QColor("#464b5d"))
        self._paren_fmt.setForeground(QColor("#ffffff"))
        self._paren_fmt.setFontWeight(QFont.Weight.Bold)

        self._paren_mismatch_fmt = QTextCharFormat()
        self._paren_mismatch_fmt.setBackground(QColor("#ff5370"))
        self._paren_mismatch_fmt.setForeground(QColor("#ffffff"))

    # -- tab inserts spaces --------------------------------------------------
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Tab:
            self.insertPlainText("  ")
            return
        if event.key() == Qt.Key.Key_Backtab:
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.StartOfLine, QTextCursor.MoveMode.MoveAnchor)
            cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, 2)
            if cursor.selectedText() == "  ":
                cursor.removeSelectedText()
            return
        super().keyPressEvent(event)

    # -- line numbers --------------------------------------------------------
    def line_number_area_width(self) -> int:
        digits = max(1, len(str(self.blockCount())))
        return 10 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_area_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_area(self, rect, dy):
        if dy:
            self._line_area.scroll(0, dy)
        else:
            self._line_area.update(0, rect.y(), self._line_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def line_number_area_paint(self, event):
        painter = QPainter(self._line_area)
        painter.fillRect(event.rect(), QColor("#1a1a1a"))
        block = self.firstVisibleBlock()
        block_num = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.setPen(QColor("#545454"))
                painter.setFont(self.font())
                painter.drawText(
                    0, top,
                    self._line_area.width() - 4, self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight, str(block_num + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_num += 1
        painter.end()

    # -- current-line highlight ----------------------------------------------
    def _highlight_current_line(self):
        extra = []
        sel = QTextEdit_ExtraSelection()
        sel.format.setBackground(QColor("#2c2c2c"))
        sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.clearSelection()
        extra.append(sel)
        self.setExtraSelections(extra)

    # -- paren matching ------------------------------------------------------
    def _match_parens(self):
        extra = []
        # Keep current line highlight
        cl = QTextEdit_ExtraSelection()
        cl.format.setBackground(QColor("#2c2c2c"))
        cl.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        cl.cursor = self.textCursor()
        cl.cursor.clearSelection()
        extra.append(cl)

        cursor = self.textCursor()
        doc = self.document()
        pos = cursor.position()

        # Check char at pos and pos-1
        for check_pos in (pos, pos - 1):
            if check_pos < 0 or check_pos >= doc.characterCount():
                continue
            c = doc.characterAt(check_pos)
            if c == '(':
                match = self._find_matching_close(check_pos)
                if match >= 0:
                    extra.append(self._make_paren_sel(check_pos, self._paren_fmt))
                    extra.append(self._make_paren_sel(match, self._paren_fmt))
                else:
                    extra.append(self._make_paren_sel(check_pos, self._paren_mismatch_fmt))
                break
            elif c == ')':
                match = self._find_matching_open(check_pos)
                if match >= 0:
                    extra.append(self._make_paren_sel(check_pos, self._paren_fmt))
                    extra.append(self._make_paren_sel(match, self._paren_fmt))
                else:
                    extra.append(self._make_paren_sel(check_pos, self._paren_mismatch_fmt))
                break

        self.setExtraSelections(extra)

    def _make_paren_sel(self, pos: int, fmt: QTextCharFormat):
        sel = QTextEdit_ExtraSelection()
        sel.format = QTextCharFormat(fmt)
        cursor = self.textCursor()
        cursor.setPosition(pos)
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor)
        sel.cursor = cursor
        return sel

    def _find_matching_close(self, pos: int) -> int:
        doc = self.document()
        depth = 0
        i = pos
        length = doc.characterCount()
        in_string = False
        in_comment = False
        while i < length:
            ch = doc.characterAt(i)
            if ch == '\n':
                in_comment = False
            elif ch == ';' and not in_string:
                in_comment = True
            elif ch == '"' and not in_comment:
                if i == 0 or doc.characterAt(i - 1) != '\\':
                    in_string = not in_string
            elif not in_string and not in_comment:
                if ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                    if depth == 0:
                        return i
            i += 1
        return -1

    def _find_matching_open(self, pos: int) -> int:
        doc = self.document()
        depth = 0
        i = pos
        while i >= 0:
            ch = doc.characterAt(i)
            # Simplified: doesn't perfectly handle strings/comments backwards,
            # but works well enough for typical code
            if ch == ')':
                depth += 1
            elif ch == '(':
                depth -= 1
                if depth == 0:
                    return i
            i -= 1
        return -1


# Helper class to create ExtraSelection instances
class QTextEdit_ExtraSelection:
    """Mimics QTextEdit.ExtraSelection."""
    __slots__ = ("format", "cursor")

    def __init__(self):
        self.format = QTextCharFormat()
        self.cursor = QTextCursor()


# Patch: PyQt6 uses QTextEdit.ExtraSelection but QPlainTextEdit expects it too
# We need the real type.  Let's grab it properly.
def _get_extra_selection_class():
    """Return the ExtraSelection class from QPlainTextEdit or QTextEdit."""
    from PyQt6.QtWidgets import QTextEdit
    return QTextEdit.ExtraSelection

ExtraSelection = _get_extra_selection_class()


class QTextEdit_ExtraSelection(ExtraSelection):  # noqa: F811 — intentional redefine
    pass


# ---------------------------------------------------------------------------
# REPL Widget
# ---------------------------------------------------------------------------
class ReplWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Output area
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        font = QFont()
        for family in ("Menlo", "SF Mono", "Courier New", "Courier"):
            font.setFamily(family)
            if font.exactMatch():
                break
        font.setPointSize(13)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.output.setFont(font)
        self.output.setStyleSheet(
            "QPlainTextEdit { background-color: #1a1a1a; color: #eeffff; }"
        )
        self.output.setMaximumBlockCount(10000)
        layout.addWidget(self.output)

        # Input row
        input_row = QHBoxLayout()
        input_row.setSpacing(4)

        self.prompt_label = QPushButton("CL>")
        self.prompt_label.setFixedWidth(40)
        self.prompt_label.setFlat(True)
        self.prompt_label.setStyleSheet("color: #82aaff; font-weight: bold; font-size: 13px;")
        input_row.addWidget(self.prompt_label)

        self.input = QLineEdit()
        self.input.setFont(font)
        self.input.setStyleSheet(
            "QLineEdit { background-color: #1a1a1a; color: #82aaff; "
            "border: 1px solid #3b3f51; padding: 4px; }"
        )
        self.input.setPlaceholderText("Type LISP expression…")
        self.input.returnPressed.connect(self._on_input_return)
        input_row.addWidget(self.input)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setFixedWidth(60)
        self.clear_btn.clicked.connect(self.output.clear)
        input_row.addWidget(self.clear_btn)

        layout.addLayout(input_row)

        # SBCL process
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._on_stdout)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

        self._start_sbcl()

    @staticmethod
    def _find_sbcl() -> str:
        return (shutil.which("sbcl")
                or "/opt/homebrew/bin/sbcl")

    def _start_sbcl(self):
        self._append_html('<span style="color:#c3e88d;">Starting SBCL…</span>')
        self._process.start(self._find_sbcl(), ["--noinform"])

    def _on_stdout(self):
        data = self._process.readAllStandardOutput().data().decode("utf-8", errors="replace")
        # Color errors in red
        for line in data.splitlines(keepends=True):
            stripped = line.strip()
            if (stripped.startswith("debugger invoked")
                    or stripped.startswith("error")
                    or ("ERROR" in stripped.upper()
                        and "error" in stripped.lower())):
                self._append_html(f'<span style="color:#ff5370;">{self._esc(line)}</span>')
            else:
                self._append_html(f'<span style="color:#eeffff;">{self._esc(line)}</span>')

    def _on_finished(self, exit_code, exit_status):
        self._append_html(f'<span style="color:#ffcb6b;">SBCL exited (code {exit_code}).</span>')

    def _on_error(self, error):
        self._append_html(f'<span style="color:#ff5370;">Process error: {error}</span>')

    def _on_input_return(self):
        text = self.input.text().strip()
        if not text:
            return
        self._append_html(f'<span style="color:#82aaff;">&gt; {self._esc(text)}</span>')
        self.send_to_repl(text)
        self.input.clear()

    def send_to_repl(self, text: str):
        if self._process.state() != QProcess.ProcessState.Running:
            self._append_html('<span style="color:#ff5370;">SBCL is not running. Restarting…</span>')
            self._start_sbcl()
            return
        self._process.write((text + "\n").encode("utf-8"))

    def send_buffer(self, text: str):
        """Send an entire buffer's content to the REPL."""
        self._append_html('<span style="color:#c3e88d;">--- Sending buffer to REPL ---</span>')
        self.send_to_repl(text)

    def send_selection(self, text: str):
        """Send selected text to the REPL."""
        self._append_html('<span style="color:#c3e88d;">--- Sending selection to REPL ---</span>')
        self.send_to_repl(text)

    def _append_html(self, html: str):
        self.output.appendHtml(html)
        sb = self.output.verticalScrollBar()
        sb.setValue(sb.maximum())

    @staticmethod
    def _esc(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")

    def shutdown(self):
        if self._process.state() == QProcess.ProcessState.Running:
            self._process.write(b"(quit)\n")
            self._process.waitForFinished(2000)
            if self._process.state() == QProcess.ProcessState.Running:
                self._process.kill()


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------
class LispEditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LISPRA")
        self.resize(1000, 750)
        self._current_file = None

        self._setup_ui()
        self._setup_menus()
        self._setup_toolbar()
        self._setup_shortcuts()
        self._update_title()

        # Apply dark palette to entire window
        self.setStyleSheet("""
            QMainWindow { background-color: #212121; }
            QMenuBar { background-color: #1a1a1a; color: #eeffff; }
            QMenuBar::item:selected { background-color: #3b3f51; }
            QMenu { background-color: #1a1a1a; color: #eeffff; border: 1px solid #3b3f51; }
            QMenu::item:selected { background-color: #3b3f51; }
            QToolBar { background-color: #1a1a1a; border: none; spacing: 4px; }
            QToolButton { color: #eeffff; padding: 4px 8px; }
            QToolButton:hover { background-color: #3b3f51; }
            QStatusBar { background-color: #1a1a1a; color: #676e95; }
            QSplitter::handle { background-color: #3b3f51; height: 2px; }
            QPushButton { background-color: #2c2c2c; color: #eeffff; border: 1px solid #3b3f51;
                          padding: 4px 8px; border-radius: 3px; }
            QPushButton:hover { background-color: #3b3f51; }
        """)

    def _setup_ui(self):
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.editor = CodeEditor()
        splitter.addWidget(self.editor)

        self.repl = ReplWidget()
        splitter.addWidget(self.repl)

        splitter.setSizes([450, 300])
        self.setCentralWidget(splitter)

        # Status bar
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self.editor.cursorPositionChanged.connect(self._update_status)
        self._update_status()

    def _setup_menus(self):
        mb = self.menuBar()

        # File
        file_menu = mb.addMenu("&File")
        self._add_action(file_menu, "&New", self._new_file, QKeySequence.StandardKey.New)
        self._add_action(file_menu, "&Open…", self._open_file, QKeySequence.StandardKey.Open)
        file_menu.addSeparator()
        self._add_action(file_menu, "&Save", self._save_file, QKeySequence.StandardKey.Save)
        self._add_action(file_menu, "Save &As…", self._save_file_as, QKeySequence("Ctrl+Shift+S"))
        file_menu.addSeparator()
        self._add_action(file_menu, "&Quit", self.close, QKeySequence.StandardKey.Quit)

        # Edit
        edit_menu = mb.addMenu("&Edit")
        self._add_action(edit_menu, "&Undo", self.editor.undo, QKeySequence.StandardKey.Undo)
        self._add_action(edit_menu, "&Redo", self.editor.redo, QKeySequence.StandardKey.Redo)
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Cu&t", self.editor.cut, QKeySequence.StandardKey.Cut)
        self._add_action(edit_menu, "&Copy", self.editor.copy, QKeySequence.StandardKey.Copy)
        self._add_action(edit_menu, "&Paste", self.editor.paste, QKeySequence.StandardKey.Paste)

        # Run
        run_menu = mb.addMenu("&Run")
        self._add_action(run_menu, "Send &Buffer to REPL", self._send_buffer, QKeySequence("Ctrl+Return"))
        self._add_action(run_menu, "Send &Selection to REPL", self._send_selection, QKeySequence("Ctrl+Shift+Return"))

        # Help
        help_menu = mb.addMenu("&Help")
        self._add_action(help_menu, "&About LISPRA", self._show_about)

    def _setup_toolbar(self):
        tb = self.addToolBar("Main")
        tb.setMovable(False)
        tb.addAction("New", self._new_file)
        tb.addAction("Open", self._open_file)
        tb.addAction("Save", self._save_file)
        tb.addSeparator()
        tb.addAction("Run Buffer", self._send_buffer)
        tb.addAction("Run Selection", self._send_selection)

    def _setup_shortcuts(self):
        # Shortcuts are already bound via menu actions, but add explicit ones
        # for reliability (some platforms swallow menu shortcuts).
        pass

    @staticmethod
    def _add_action(menu, text, slot, shortcut=None):
        action = QAction(text, menu)
        if shortcut:
            action.setShortcut(shortcut)
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    # -- File operations -----------------------------------------------------
    def _new_file(self):
        if not self._maybe_save():
            return
        self.editor.clear()
        self._current_file = None
        self._update_title()

    def _open_file(self):
        if not self._maybe_save():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open LISP File", "",
            "LISP Files (*.lisp *.lsp *.cl *.el *.scm);;All Files (*)"
        )
        if path:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self.editor.setPlainText(f.read())
                self._current_file = path
                self._update_title()
            except OSError as e:
                QMessageBox.critical(self, "Error", f"Cannot open file:\n{e}")

    def _save_file(self):
        if self._current_file:
            self._write_file(self._current_file)
        else:
            self._save_file_as()

    def _save_file_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save LISP File", "",
            "LISP Files (*.lisp *.lsp *.cl);;All Files (*)"
        )
        if path:
            self._write_file(path)

    def _write_file(self, path: str):
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.editor.toPlainText())
            self._current_file = path
            self.editor.document().setModified(False)
            self._update_title()
            self._status.showMessage(f"Saved: {path}", 3000)
        except OSError as e:
            QMessageBox.critical(self, "Error", f"Cannot save file:\n{e}")

    def _maybe_save(self) -> bool:
        if not self.editor.document().isModified():
            return True
        ret = QMessageBox.question(
            self, "Unsaved Changes",
            "The document has been modified.\nSave changes?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )
        if ret == QMessageBox.StandardButton.Save:
            self._save_file()
            return not self.editor.document().isModified()
        if ret == QMessageBox.StandardButton.Cancel:
            return False
        return True  # Discard

    # -- Run -----------------------------------------------------------------
    def _send_buffer(self):
        text = self.editor.toPlainText().strip()
        if text:
            self.repl.send_buffer(text)

    def _send_selection(self):
        cursor = self.editor.textCursor()
        text = cursor.selectedText().replace("\u2029", "\n").strip()
        if text:
            self.repl.send_selection(text)
        else:
            self._status.showMessage("No selection to send.", 3000)

    # -- About ---------------------------------------------------------------
    def _show_about(self):
        QMessageBox.about(
            self,
            "About LISPRA",
            f"<h2>LISPRA</h2>"
            f"<p>Version {__version__}</p>"
            f"<p>A lightweight LISP editor with an integrated SBCL REPL.</p>"
            f"<hr>"
            f"<p><b>Author:</b> {__author__}</p>"
            f"<p><b>Email:</b> <a href='mailto:{__email__}'>{__email__}</a></p>"
            f"<p><b>License:</b> GNU General Public License v3.0</p>"
            f"<hr>"
            f"<p style='font-size:small; color:gray;'>"
            f"Copyright &copy; 2024-2026 {__author__}. All rights reserved.</p>"
        )

    # -- Status bar ----------------------------------------------------------
    def _update_status(self):
        cursor = self.editor.textCursor()
        line = cursor.blockNumber() + 1
        col = cursor.columnNumber() + 1
        name = self._current_file or "Untitled"
        self._status.showMessage(f"  Ln {line}, Col {col}  |  {name}")

    def _update_title(self):
        name = self._current_file.split("/")[-1] if self._current_file else "Untitled"
        self.setWindowTitle(f"{name} — LISPRA")

    # -- Close ---------------------------------------------------------------
    def closeEvent(self, event):
        if not self._maybe_save():
            event.ignore()
            return
        self.repl.shutdown()
        event.accept()


# ---------------------------------------------------------------------------
# App icon (painted at runtime — no external file needed)
# ---------------------------------------------------------------------------
def _make_app_icon() -> QIcon:
    """Draw a λ icon with a gradient background."""
    icon = QIcon()
    for size in (16, 32, 64, 128, 256, 512):
        pm = QPixmap(size, size)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Rounded-rect background with gradient
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0.0, QColor("#7c4dff"))
        grad.setColorAt(1.0, QColor("#448aff"))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        radius = size * 0.22
        p.drawRoundedRect(0, 0, size, size, radius, radius)

        # Lambda symbol
        font = QFont("Menlo", 1)
        font.setPixelSize(int(size * 0.72))
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        p.setPen(QPen(QColor("#ffffff")))
        p.drawText(QRect(0, int(-size * 0.02), size, size),
                   Qt.AlignmentFlag.AlignCenter, "\u03bb")
        p.end()
        icon.addPixmap(pm)
    return icon


# ---------------------------------------------------------------------------
# macOS: set the application name shown in the menu bar & Dock
# ---------------------------------------------------------------------------
def _setup_macos_name_and_icon():
    """Use ctypes to talk to the ObjC runtime and rename the app menu.
    Must be called *after* QApplication + window.show()."""
    import platform
    if platform.system() != "Darwin":
        return

    import ctypes, ctypes.util

    # Load framework
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))

    # Configure objc_msgSend — default: returns id (pointer)
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    objc.objc_msgSend.restype = ctypes.c_void_p
    objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

    def msg(obj, sel_name, *args):
        sel = objc.sel_registerName(sel_name.encode())
        return objc.objc_msgSend(obj, sel, *args)

    def nsstring(s):
        NSString = objc.objc_getClass(b"NSString")
        sel = objc.sel_registerName(b"stringWithUTF8String:")
        objc.objc_msgSend.restype = ctypes.c_void_p
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p]
        result = objc.objc_msgSend(NSString, sel, s.encode("utf-8"))
        # Reset argtypes
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        return result

    def get_nsstring_value(nsstr):
        sel = objc.sel_registerName(b"UTF8String")
        objc.objc_msgSend.restype = ctypes.c_char_p
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        result = objc.objc_msgSend(nsstr, sel)
        objc.objc_msgSend.restype = ctypes.c_void_p
        return result.decode("utf-8") if result else ""

    def msg_int(obj, sel_name):
        """Send a message that returns an integer."""
        objc.objc_msgSend.restype = ctypes.c_long
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        sel = objc.sel_registerName(sel_name.encode())
        result = objc.objc_msgSend(obj, sel)
        objc.objc_msgSend.restype = ctypes.c_void_p
        return result

    def msg_with_index(obj, sel_name, idx):
        sel = objc.sel_registerName(sel_name.encode())
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long]
        objc.objc_msgSend.restype = ctypes.c_void_p
        result = objc.objc_msgSend(obj, sel, idx)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        return result

    def set_title(obj, title_str):
        sel = objc.sel_registerName(b"setTitle:")
        ns = nsstring(title_str)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        objc.objc_msgSend(obj, sel, ns)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

    name = "LISPRA"

    try:
        # 1. Set process name
        libc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("c"))
        libc.setprogname(name.encode("utf-8"))

        # 2. Set NSProcessInfo processName
        NSProcessInfo = objc.objc_getClass(b"NSProcessInfo")
        pi = msg(NSProcessInfo, "processInfo")
        sel = objc.sel_registerName(b"setProcessName:")
        ns_name = nsstring(name)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        objc.objc_msgSend(pi, sel, ns_name)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        # 3. Patch NSBundle info dict
        NSBundle = objc.objc_getClass(b"NSBundle")
        bundle = msg(NSBundle, "mainBundle")
        info = msg(bundle, "infoDictionary")
        if info:
            ns_key1 = nsstring("CFBundleName")
            ns_key2 = nsstring("CFBundleDisplayName")
            ns_val = nsstring(name)
            sel_set = objc.sel_registerName(b"setObject:forKey:")
            objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.c_void_p]
            objc.objc_msgSend(info, sel_set, ns_val, ns_key1)
            objc.objc_msgSend(info, sel_set, ns_val, ns_key2)
            objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        # 4. Rename the application menu (the bold item in the menu bar)
        NSApp_cls = objc.objc_getClass(b"NSApplication")
        ns_app = msg(NSApp_cls, "sharedApplication")
        main_menu = msg(ns_app, "mainMenu")
        if main_menu:
            count = msg_int(main_menu, "numberOfItems")
            if count > 0:
                app_item = msg_with_index(main_menu, "itemAtIndex:", 0)
                if app_item:
                    set_title(app_item, name)
                    sub = msg(app_item, "submenu")
                    if sub:
                        set_title(sub, name)
                        sub_count = msg_int(sub, "numberOfItems")
                        for i in range(sub_count):
                            si = msg_with_index(sub, "itemAtIndex:", i)
                            if si:
                                title_ns = msg(si, "title")
                                if title_ns:
                                    title = get_nsstring_value(title_ns)
                                    if "Python" in title or "python" in title:
                                        new_title = title.replace("Python", name).replace("python", name)
                                        set_title(si, new_title)
    except Exception:
        pass


def _set_macos_dock_icon(icon: QIcon):
    """Set the Dock icon to our custom QIcon via the ObjC runtime."""
    import platform, tempfile, os
    if platform.system() != "Darwin":
        return
    # Save the largest pixmap to a temp PNG
    pm = icon.pixmap(512, 512)
    tmp = os.path.join(tempfile.gettempdir(), "_lispra_icon.png")
    pm.save(tmp, "PNG")
    try:
        import ctypes, ctypes.util
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        objc.objc_msgSend.restype = ctypes.c_void_p
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        # NSString *path
        NSString = objc.objc_getClass(b"NSString")
        sel_str = objc.sel_registerName(b"stringWithUTF8String:")
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p]
        ns_path = objc.objc_msgSend(NSString, sel_str, tmp.encode("utf-8"))
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        # NSImage *img = [[NSImage alloc] initWithContentsOfFile:path]
        NSImage = objc.objc_getClass(b"NSImage")
        sel_alloc = objc.sel_registerName(b"alloc")
        img = objc.objc_msgSend(NSImage, sel_alloc)
        sel_init = objc.sel_registerName(b"initWithContentsOfFile:")
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        img = objc.objc_msgSend(img, sel_init, ns_path)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        # [NSApp setApplicationIconImage:img]
        NSApp_cls = objc.objc_getClass(b"NSApplication")
        ns_app = objc.objc_msgSend(NSApp_cls, objc.sel_registerName(b"sharedApplication"))
        sel_set_icon = objc.sel_registerName(b"setApplicationIconImage:")
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        objc.objc_msgSend(ns_app, sel_set_icon, img)
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    except Exception:
        pass
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LISPRA")
    app.setApplicationDisplayName("LISPRA")
    icon = _make_app_icon()
    app.setWindowIcon(icon)
    window = LispEditorWindow()
    window.setWindowIcon(icon)
    window.show()
    window.raise_()
    window.activateWindow()
    _setup_macos_name_and_icon()
    _set_macos_dock_icon(icon)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
