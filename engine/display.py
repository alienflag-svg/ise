class ConsoleDisplay:
    """Модуль ввода-вывода. Легко заменить (например, на GUI/веб)."""

    def print(self, text: str) -> None:
        print('***')
        print(text)

    def input(self, prompt: str = "> ") -> str:
        return input(prompt)

    def clear(self) -> None:
        # опционально: очистка экрана
        pass


class ScriptedDisplay:
    """Тестовый дисплей: заранее заданные ответы, вывод в список."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.output = []

    def print(self, text: str) -> None:
        self.output.append(text)

    def input(self, prompt: str = "> ") -> str:
        if not self.answers:
            raise RuntimeError("ScriptedDisplay: нет ответов")
        return self.answers.pop(0)

    def clear(self) -> None:
        pass