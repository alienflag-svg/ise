import tkinter as tk
from tkinter import scrolledtext
from .display import Display, ChoiceOption, Command, ChoiceResult


class TkDisplay(Display):
    """
    Простой GUI-дисплей на Tkinter.
    - вывод — в Text (с прокруткой)
    - варианты — кнопки
    - команды — кнопки внизу
    - choose() блокирует до выбора
    """

    def __init__(self, title="Интерактивная история", width=80, height=24):
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry(f"{width*9}x{height*22}")

        # текстовое поле
        self.text = scrolledtext.ScrolledText(
            self.root, wrap=tk.WORD, state=tk.DISABLED,
            font=("Consolas", 11), padx=8, pady=8,
        )
        self.text.pack(fill=tk.BOTH, expand=True, padx=6, pady=(6, 3))

        # панель кнопок
        self.buttons_frame = tk.Frame(self.root)
        self.buttons_frame.pack(fill=tk.X, padx=6, pady=(0, 6))

        # поле для команд (опционально)
        self.cmd_frame = tk.Frame(self.root)
        self.cmd_frame.pack(fill=tk.X, padx=6, pady=(0, 6))
        self.cmd_entry = tk.Entry(self.cmd_frame, font=("Consolas", 11))
        self.cmd_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.cmd_entry.bind("<Return>", self._on_command_enter)
        self.cmd_send = tk.Button(self.cmd_frame, text="Отправить", command=self._on_command_enter)
        self.cmd_send.pack(side=tk.RIGHT, padx=(4, 0))

        # переменная для результата
        self._result_var = tk.StringVar(value="")
        self._result = None
        self._commands = []
        self._buttons = []

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._closed = False

    # ---------- Display API ----------
    def print(self, text: str) -> None:
        self.text.configure(state=tk.NORMAL)
        self.text.insert(tk.END, text + "\n")
        self.text.see(tk.END)
        self.text.configure(state=tk.DISABLED)
        self.root.update_idletasks()

    def input(self, prompt: str = "> ") -> str:
        # не используется в GUI — choose() обрабатывает ввод
        return ""

    def clear(self) -> None:
        self.text.configure(state=tk.NORMAL)
        self.text.delete("1.0", tk.END)
        self.text.configure(state=tk.DISABLED)

    def choose(self, options, commands, prompt="> "):
        self._result = None
        self._commands = list(commands)
        self._clear_buttons()

        # кнопки вариантов
        for idx, opt in enumerate(options, 1):
            text = f"{idx}) {opt.text}"
            if opt.hint:
                text += f" {opt.hint}"
            btn = tk.Button(
                self.buttons_frame, text=text,
                state=tk.NORMAL if opt.enabled else tk.DISABLED,
                anchor="w", justify="left",
                command=lambda i=idx-1: self._on_option(i),
            )
            btn.pack(fill=tk.X, pady=2)
            self._buttons.append(btn)

        # кнопки команд
        if commands:
            cmd_frame = tk.Frame(self.buttons_frame)
            cmd_frame.pack(fill=tk.X, pady=(6, 0))
            for c in commands:
                btn = tk.Button(
                    cmd_frame, text=f":{c.name}",
                    command=lambda n=c.name: self._on_command(n),
                )
                btn.pack(side=tk.LEFT, padx=2)

        self.root.update_idletasks()
        self.root.deiconify()
        self.root.lift()

        # ждём результата
        while self._result is None and not self._closed:
            self.root.update()
            self.root.after(20)
        return self._result

    # ---------- обработчики ----------
    def _on_option(self, index):
        if self._closed:
            return
        self._result = ChoiceResult(kind="option", index=index)
        self._clear_buttons()

    def _on_command(self, name):
        if self._closed:
            return
        self._result = ChoiceResult(kind="command", command=name)
        self._clear_buttons()

    def _on_command_enter(self, event=None):
        if self._closed:
            return
        ans = self.cmd_entry.get().strip()
        self.cmd_entry.delete(0, tk.END)
        if not ans:
            return
        if ans.startswith(":"):
            cmd = ans[1:].strip().lower()
            if any(c.name == cmd for c in self._commands):
                self._result = ChoiceResult(kind="command", command=cmd)
                self._clear_buttons()
                return
        self.print(f"Неизвестная команда: {ans}")

    def _on_close(self):
        self._closed = True
        self._result = ChoiceResult(kind="cancel")
        self.root.destroy()

    def _clear_buttons(self):
        for b in self._buttons:
            b.destroy()
        self._buttons.clear()
        for w in self.buttons_frame.winfo_children():
            w.destroy()

    # ---------- запуск ----------
    def run(self, callback):
        """
        Запустить GUI-цикл, вызвав callback (интерпретатор) в фоне.
        callback — функция без аргументов, которая вызывает interp.run(self).
        """
        import threading
        def worker():
            try:
                callback()
            except Exception as e:
                self.print(f"[Ошибка] {e}")
                self._on_close()
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        self.root.mainloop()