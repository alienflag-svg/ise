class Player:
    """Общий цикл: загрузка файла + запуск интерпретатора."""

    def __init__(self, path, display):
        self.path = path
        self.display = display

    def run(self):
        with open(self.path, "r", encoding="utf-8") as f:
            text = f.read()

        from .interpreter import Interpreter, ScriptLoader
        interp = Interpreter(ScriptLoader(text))
        interp.load()
        interp.run(self.display)