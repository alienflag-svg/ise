from dataclasses import dataclass, field
from typing import Any, List, Optional
import os

@dataclass
class ChoiceOption:
    text: str
    enabled: bool = True
    hint: str = ""

@dataclass
class Command:
    name: str
    description: str = ""

@dataclass
class ChoiceResult:
    kind: str               # "option" | "command" | "cancel"
    index: Optional[int] = None
    command: Optional[str] = None


from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass
class ChoiceOption:
    """Вариант перехода."""
    text: str
    enabled: bool = True
    hint: str = ""          # подсказка (например, «(недоступно)»)


@dataclass
class ChoiceResult:
    """Результат выбора."""
    kind: str               # "option" | "command" | "cancel"
    index: Optional[int] = None      # для kind="option"
    command: Optional[str] = None    # для kind="command"


class Display:
    """Базовый интерфейс дисплея."""

    def print(self, text: str) -> None:
        raise NotImplementedError

    def input(self, prompt: str = "> ") -> str:
        raise NotImplementedError

    def clear(self) -> None:
        os.system("cls" if os.name == "nt" else "clear")

    def choose(self, options: List[ChoiceOption], commands: List[str],
               prompt: str = "> ") -> ChoiceResult:
        """
        Показать варианты и команды, получить выбор.
        По умолчанию — простая реализация через print/input.
        """
        raise NotImplementedError

class ConsoleDisplay(Display):
    """Модуль ввода-вывода. Легко заменить (например, на GUI/веб)."""

    def print(self, text: str) -> None:
        print(text)

    def input(self, prompt: str = "> ") -> str:
        return input(prompt)

    def clear(self) -> None:
        os.system("cls" if os.name == "nt" else "clear")

    def choose(self, options, commands, prompt="> "):
        for idx, opt in enumerate(options, 1):
            suffix = f" {opt.hint}" if opt.hint else ""
            disabled = "" if opt.enabled else " (unable)"
            self.print(f"  {idx}) {opt.text}{suffix}{disabled}")

        if commands:
            self.print(f"  Available commands: {', '.join(':' + c.name for c in commands)}")

        while True:
            ans = self.input(prompt).strip()

            if ans.startswith(":"):
                cmd_name = ans[1:].strip().lower()
                cmd = next((c for c in commands if c.name == cmd_name), None)
                if cmd is None:
                    self.print(f"Unknown command: :{cmd_name}")
                    continue
                return ChoiceResult(kind="command", command=cmd_name)

            # Если нажат Enter, вариант по умолчанию - 1
            if not ans:
                ans = 1

            try:
                n = int(ans)
            except ValueError:
                self.print("Incorrect choise. Enter a variant number.")
                continue

            if not (1 <= n <= len(options)):
                self.print(f"No such variant {n}. Enabled: 1..{len(options)}.")
                continue

            opt = options[n - 1]
            if not opt.enabled:
                self.print("This variant is disabled.")
                continue

            return ChoiceResult(kind="option", index=n - 1)


class ScriptedDisplay(Display):
    def __init__(self, answers):
        self.answers = list(answers)
        self.output = []

    def print(self, text):
        self.output.append(text)

    def input(self, prompt="> "):
        if not self.answers:
            raise RuntimeError("ScriptedDisplay: нет ответов")
        return self.answers.pop(0)

    def choose(self, options, commands, prompt="> "):
        if not self.answers:
            raise RuntimeError("ScriptedDisplay: нет ответов")
        ans = self.answers.pop(0)
        if isinstance(ans, ChoiceResult):
            return ans
        if ans.startswith(":"):
            cmd = ans[1:].strip().lower()
            if any(c.name == cmd for c in commands):
                return ChoiceResult(kind="command", command=cmd)
            raise RuntimeError(f"ScriptedDisplay: неизвестная команда :{cmd}")
        try:
            n = int(ans)
            if 1 <= n <= len(options):
                return ChoiceResult(kind="option", index=n - 1)
        except ValueError:
            pass
        raise RuntimeError(f"ScriptedDisplay: некорректный ответ {ans!r}")