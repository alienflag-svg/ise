class ScriptError(Exception):
    """Базовая ошибка сценария."""
    def __init__(self, msg, line=None, col=None):
        self.line = line
        self.col = col
        loc = f" (строка {line}, колонка {col})" if line is not None else ""
        super().__init__(f"{msg}{loc}")


class LexerError(ScriptError):
    pass


class ParseError(ScriptError):
    pass


class CheckError(ScriptError):
    def __init__(self, msg, line=None, col=None):
        self.line = line
        self.col = col
        loc = f"[Checker] (строка {line}, колонка {col})" if line is not None else "[Checker]"
        super().__init__(f"{msg}{loc}")


class RuntimeError_(ScriptError):
    pass