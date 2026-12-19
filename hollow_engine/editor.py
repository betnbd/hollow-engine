"""One-line terminal editing with incremental UTF-8 and split escape sequences."""

import codecs
import unicodedata
from collections import deque


def width(text):
    if text.isascii():
        return len(text)
    return sum(
        0
        if unicodedata.combining(c)
        else 2
        if unicodedata.east_asian_width(c) in "WF"
        else 1
        for c in text
    )


def fit(text, limit):
    if text.isascii():
        return text[:limit]
    n = 0
    for i, c in enumerate(text):
        n += width(c)
        if n > limit:
            return text[:i]
    return text


def viewport(text, caret, limit):
    left = fit(text[:caret][::-1], limit)[::-1]
    column = width(left)
    return left + fit(text[caret:], limit - column), column


class Editor:
    def __init__(self):
        self.decoder = codecs.getincrementaldecoder("utf-8")("ignore")
        self.history = deque(maxlen=100)
        self.index = 0
        self.line = self.draft = self.escape = ""
        self.caret = 0
        self.page = 0

    def keys(self, data):
        for key in self.decoder.decode(data):
            if key == "\x1b":
                self.escape = key
            elif self.escape == "\x1b" and key in "[O":
                self.escape += key
            elif self.escape and len(self.escape) > 1:
                self.escape += key
                if "@" <= key <= "~" or len(self.escape) > 20:
                    sequence, self.escape = self.escape, ""
                    yield sequence
            else:
                self.escape = ""
                yield key

    def edit(self, key):
        line, i = self.line, self.caret
        if key in ("\x1b[A", "\x1b[B", "\x1bOA", "\x1bOB"):
            if self.index == len(self.history):
                self.draft = self.line
            self.index = min(
                len(self.history), max(0, self.index + (-1 if key.endswith("A") else 1))
            )
            self.line = (
                self.history[self.index]
                if self.index < len(self.history)
                else self.draft
            )
            self.caret = len(self.line)
        elif key in ("\x1b[D", "\x1bOD", "\x02"):
            self.caret = max(0, i - 1)
        elif key in ("\x1b[C", "\x1bOC", "\x06"):
            self.caret = min(len(line), i + 1)
        elif key in ("\x01", "\x1b[H", "\x1bOH", "\x1b[1~"):
            self.caret = 0
        elif key in ("\x05", "\x1b[F", "\x1bOF", "\x1b[4~"):
            self.caret = len(line)
        elif key == "\x1b[3~":
            self.line = line[:i] + line[i + 1 :]
        elif key in ("\x7f", "\b") and i:
            self.line = line[: i - 1] + line[i:]
            self.caret -= 1
        elif key == "\x15":
            self.line = ""
            self.caret = 0
        elif key == "\x17":
            head = line[:i].rstrip()
            head = head[: head.rfind(" ") + 1]
            self.line = head + line[i:]
            self.caret = len(head)
        elif key in "\r\n":
            self.line = ""
            self.caret = 0
            self.page = 0
            if line.strip():
                if not self.history or self.history[-1] != line:
                    self.history.append(line)
                self.index = len(self.history)
                return line
        elif key.isprintable() and len(line) < 256:
            self.line = line[:i] + key + line[i:]
            self.caret += 1
        return None
