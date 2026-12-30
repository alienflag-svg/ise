import sys
from engine import Interpreter, ScriptLoader
from engine.tk_display import TkDisplay


def main():
    if len(sys.argv) < 2:
        print("Использование: python main.py <script.txt>")
        return

    path = sys.argv[1]
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    display = TkDisplay(title=f"История — {path}")

    def run_engine():
        interp = Interpreter(ScriptLoader(text))
        interp.load()
        interp.run(display)

    display.run(run_engine)


if __name__ == "__main__":
    main()