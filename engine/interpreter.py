import re
from . import ast_nodes as A
from .chapter import Chapter
from .env import Env
from .errors import ScriptError, ParseError, RuntimeError_
from .lexer import tokenize_script
from .parser import ScriptParser, TemplateParser
from .checker import Checker
from .builtins import BUILTINS
from .display import ChoiceOption, Command, Display



CHAPTER_HEADER_RE = re.compile(r"^#([\w.]+)\s*:\s*(\{)?\s*$", re.UNICODE)
CHAPTER_END_RE    = re.compile(r"^#;\s*$")
MODULE_HEADER_RE  = re.compile(r"^(_init|_before|_after)\s*:\s*(\{)?\s*$")






def _brace_delta(line: str) -> int:
    """
    Считает разницу { и } в строке, игнорируя:
      - содержимое строк в двойных кавычках
      - комментарии // до конца строки
    """
    depth = 0
    i = 0
    n = len(line)
    in_str = False
    while i < n:
        ch = line[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            i += 1
            continue
        if ch == "/" and i + 1 < n and line[i + 1] == "/":
            break  # комментарий до конца строки
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        i += 1
    return depth

class ScriptLoader:
    """Разбивает файл сценария на главы и модули."""

    def __init__(self, text, debug=False, out=print):
        self.lines = text.splitlines()
        self.debug = debug
        self.out = out 

    def load(self):
        modules = {"_init": None, "_before": None, "_after": None}
        chapters = {}
        order = []
 
        i = 0
        n = len(self.lines)

        while i < n:
            line = self.lines[i]
            stripped = line.strip()

            if not stripped or stripped.startswith("//"):
                i += 1
                continue

            # --- модули ---
            m = MODULE_HEADER_RE.match(stripped)
            if m:
                name = m.group(1)
                header_line = i + 1
                has_brace = m.group(2) is not None
                i += 1
                if not has_brace:
                    # ищем '{' на следующих строках, пропуская пустые
                    while i < n and self.lines[i].strip() == "":
                        i += 1
                    if i >= n or self.lines[i].strip() != "{":
                        raise ParseError(f"Ожидалась '{{' после {name}:", header_line)
                    i += 1
                body_lines = []
                body_line = i + 1 
                while i < n and self.lines[i].strip() != "}":
                    body_lines.append(self.lines[i])
                    i += 1
                if i >= n:
                    raise ParseError(f"Не закрыт модуль {name}", header_line)
                i += 1  # '}'
                modules[name] = (body_line, "\n".join(body_lines))
                continue

            # модуль без ':'
            m2 = re.match(r"^(_init|_before|_after)\s*(\{)?\s*$", stripped)
            if m2:
                raise ParseError(f"Пропущено ':' в объявлении модуля {m2.group(1)}", i + 1)

            # --- глава ---
            m = CHAPTER_HEADER_RE.match(stripped)
            if m:
                name = m.group(1)
                start_line = i + 1
                has_brace = m.group(2) is not None
                i += 1

                before_lines = []
                template_lines = []
                after_lines = []
                before_line = 0
                template_line = 0
                after_line = 0

                state = "start"
                depth = 0
                if has_brace:
                    state = "before"
                    depth = 1
                    before_line = start_line + 1   # строка после заголовка

                while i < n and not CHAPTER_END_RE.match(self.lines[i].strip()):
                    cur = self.lines[i]
                    s = cur.strip()

                    if state == "start":
                        if s == "":
                            i += 1
                            continue
                        if s == "{":
                            state = "before"
                            depth = 1
                            i += 1
                            before_line = i + 1   # строка после '{'
                            continue
                        state = "template"
                        template_line = i + 1
                        continue

                    if state == "before":
                        if s == "}" and depth == 1 and _brace_delta(cur) == -1:
                            state = "template"
                            depth = 0
                            i += 1
                            continue
                        if before_line == 0:
                            before_line = i + 1
                        depth += _brace_delta(cur)
                        before_lines.append(cur)
                        i += 1
                        continue

                    if state == "template":
                        if s == "{":
                            state = "after"
                            depth = 1
                            i += 1
                            after_line = i + 1
                            continue
                        if template_line == 0:
                            template_line = i + 1
                        template_lines.append(cur)
                        i += 1
                        continue

                    if state == "after":
                        if s == "}" and depth == 1 and _brace_delta(cur) == -1:
                            state = "done"
                            depth = 0
                            i += 1
                            continue
                        if after_line == 0:
                            after_line = i + 1
                        depth += _brace_delta(cur)
                        after_lines.append(cur)
                        i += 1
                        continue

                    if state == "done":
                        if s == "":
                            i += 1
                            continue
                        raise ParseError(
                            f"Лишний текст после after-блока главы #{name}: {cur!r}",
                            i + 1,
                        )

                if i >= n:
                    raise ParseError(f"Не закрыта глава #{name} (ожидалось #;)", start_line)
                if state == "before":
                    raise ParseError(f"Не закрыт before-блок главы #{name}", start_line)
                if state == "after":
                    raise ParseError(f"Не закрыт after-блок главы #{name}", start_line)
                i += 1  # '#;'

                ch = Chapter(name)
                ch.line = start_line
                ch.before_src = "\n".join(before_lines)
                ch.template_src = "\n".join(template_lines)
                ch.after_src = "\n".join(after_lines)
                ch.before_line = before_line or start_line
                ch.template_line = template_line or start_line
                ch.after_line = after_line or start_line
                chapters[name] = ch
                order.append(name)
                continue



            # глава без ':'
            if stripped.startswith("#") and not CHAPTER_END_RE.match(stripped):
                m2 = re.match(r"^#([\w.]+)\s*(\{)?\s*$", stripped, re.UNICODE)
                if m2:
                    raise ParseError(f"Пропущено ':' в объявлении главы #{m2.group(1)}", i + 1)

            # '#;' вне главы
            if CHAPTER_END_RE.match(stripped):
                raise ParseError("'#;' вне главы", i + 1)
            
            # неизвестная строка вне структуры
            i += 1

            if self.debug:
                self._dump(modules, chapters, order)

        return modules, chapters, order


    

    # ---------- Отладочный вывод ----------
    def _dump(self, modules, chapters, order):
        out = self.out
        out("=" * 70)
        out("РАЗОБРАННЫЕ МОДУЛИ И ГЛАВЫ")
        out("=" * 70)

        # Модули
        out("\n--- МОДУЛИ (_init, _before, _after) ---")
        any_mod = False
        for name in ("_init", "_before", "_after"):
            data = modules.get(name)
            if data is None:
                out(f"  {name}: <нет>")
                continue
            any_mod = True
            start_line, src = data
            out(f"  {name}: (строка {start_line})")
            for ln in (src.splitlines() or [""]):
                out(f"      {ln}")
        if not any_mod:
            out("  (модули отсутствуют)")

        # Главы
        out("\n--- ГЛАВЫ ---")
        if not order:
            out("  (глав нет)")
        for idx, name in enumerate(order, 1):
            ch = chapters[name]
            out(f"\n  [{idx}] #{name}  (строка {ch.line})")

            out("      before:")
            for ln in (ch.before_src.splitlines() or [""]):
                out(f"          {ln}")

            out("      template:")
            tmpl_lines = ch.template_src.splitlines()
            if not tmpl_lines:
                out("          <пусто>")
            for ln in tmpl_lines:
                out(f"          {ln}")

            out("      after:")
            for ln in (ch.after_src.splitlines() or [""]):
                out(f"          {ln}")

        out("\n" + "=" * 70)
        out(f"Итого: модулей {sum(1 for m in modules.values() if m is not None)}, "
            f"глав {len(order)}: {order}")
        out("=" * 70 + "\n")

class Interpreter:
    def __init__(self, loader: ScriptLoader):
        self.loader = loader
        self.env = Env()
        self.chapters = {Chapter}
        self.order = []
        self.modules = {}
        self.display =  None
        self._turns = []          # [(chapter_name, description)]
        self._pending_params = {}   # параметры для следующей главы
        self._switched = False
        self._switched_to = None
        self._skipped = False
        self._in_template_render = 0
        self._in_call = False
        self._return_value = None

    def _save(self):
        self.display.print("Сохранение не реализовано.")

    def _load(self):
        self.display.print("Загрузка не реализована.")

    def _choose_turn(self):
        """
        Цикл выбора варианта перехода.
        Обрабатывает команды (:exit, :help, :save, ...) внутри.
        Возвращает:
            - ("chapter", chapter_name, params) — выбран вариант
            - ("exit", None, None) — выход из игры
        """
        options = [ChoiceOption(text=desc) for (_, desc, _) in self._turns]
        commands = [
            Command("exit", "Выход из игры"),
            Command("help", "Справка"),

        ]

        while True:
            result = self.display.choose(options, commands, "Select (ENTER for default) >")

            if result.kind == "cancel":
                # :exit / :quit / Esc / Ctrl+C
                # self.display.print("Выход.")
                return ("exit", None, None)

            if result.kind == "option":
                chosen, desc, params = self._turns[result.index]
                return ("chapter", chosen, params)

            if result.kind == "command":
                cmd = result.command
                if cmd == "help":
                    self.display.print("Доступные команды:")
                    for c in commands:
                        self.display.print(f"  :{c.name} — {c.description}")
                    continue
                if cmd == "save":
                    self._save()
                    continue
                if cmd == "load":
                    self._load()
                    continue
                if cmd == "exit":
                    # :exit / :quit / Esc / Ctrl+C
                    # self.display.print("Выход.")
                    return ("exit", None, None)                         
                self.display.print(f"Неизвестная команда: :{cmd}")
                continue

            # неизвестный kind — ошибка
            raise RuntimeError_(f"Неизвестный результат выбора: {result.kind!r}")

    def _handle_switch(self, from_chapter):
        target = self._switched_to
        self._switched = False
        self._switched_to = None
        self.env.set("service", "_from", from_chapter)
       
        self.env.set("service", "_next", target)
        return target

    def play(self, chapter_name, use_common=True):
        ch = self.chapters.get(chapter_name)
        if ch is None:
            raise RuntimeError_(f"Глава #{chapter_name} не найдена")

        # контекст главы
        self.env.set("service", "_current", chapter_name)
        self.env.set("service", "_is_final", False)
        self.env.set("service", "_content", "")
        self.env.set("service", "_use_common_template", True)
        self.env.enter_chapter(self._pending_params)
        self._pending_params = {}
        self._turns = []
        self._switched = False
        self._switched_to = None
        self._skipped = False
        self._return_value = None
        self._in_call = False

        # 1. chapter.action
        if ch.before:
            self._exec_block(ch.before)

        # switch to в action
        if self._switched:
            return self._handle_switch(chapter_name)

        # 2. _common.action (если use_common)
        if use_common and "_common" in self.chapters:
            common = self.chapters["_common"]
            if common.before:
                self._exec_block(common.before)
            if self._switched:
                return self._handle_switch(chapter_name)

        # 3. рендер шаблона главы → $_content
        content = self._render_template(ch.template)
        self.env.set("service", "_content", content)

        # 4. _common шаблон
        use_common_template = self.env.get("service", "_use_common_template")
        if use_common and use_common_template and "_common" in self.chapters:
            common = self.chapters["_common"]
            if common.template and common.template.nodes:
                rendered = self._render_template(common.template)
            else:
                rendered = content
        else:
            rendered = content

        # 5. вывод
        if rendered:
            self.display.clear()
            self.display.print(rendered)

        # 6. turns
        if self._turns:
            kind, chosen, params = self._choose_turn()
            
            if kind == "exit":
               
                self.env.set("service", "_next", None)
                self.env.set("service", "_is_final", True)
            elif kind == "chapter":
                self.env.set("service", "_next", chosen)
                self._pending_params = params


        

        # 7. chapter.after
        if ch.after:
            self._exec_block(ch.after)

        # 8. _common.after
        if use_common and "_common" in self.chapters:
            common = self.chapters["_common"]
            if common.after:
                self._exec_block(common.after)

        # финальность
        if self.env.get("service", "_is_final"):
            self.env.set("service", "_next", None)

        



    # def _handle_command(self, ans):
    #     """
    #     Обрабатывает управляющую команду.
    #     Возвращает:
    #     - ("continue", None)  — команда обработана, продолжаем ввод
    #     - ("exit", None)      — выход из игры
    #     - ("unknown", None)   — не команда
    #     """
    #     if not ans.startswith(":"):
    #         return ("unknown", None)
    #     cmd = ans[1:].strip().lower()
    #     if cmd in ("exit", "quit"):
    #         return ("exit", None)
    #     if cmd == "help":
    #         self.display.print("Команды: :exit, :quit, :help, :save, :load")
    #         return ("continue", None)
    #     if cmd == "save":
    #         self.display.print("Сохранение не реализовано.")
    #         return ("continue", None)
    #     if cmd == "load":
    #         self.display.print("Загрузка не реализована.")
    #         return ("continue", None)
    #     self.display.print(f"Неизвестная команда: :{cmd}")
    #     return ("continue", None)

    # ---------- Загрузка ----------
    def load(self):
        modules, chapters, order = self.loader.load()
        self.chapters = chapters
        self.order = order
        self.modules = modules



        # Парсинг модулей
        for name, data in modules.items():
            if data is None:
                modules[name] = None
                continue
            start_line, src = data
            tokens = tokenize_script(src, start_line=start_line)
            modules[name] = ScriptParser(tokens).parse_program()




        # Парсинг глав
        for name, ch in chapters.items():
            # print(f"[DEBUG] #{name}: line={ch.line}, "
            #     f"before_line={ch.before_line}, "
            #     f"template_line={ch.template_line}, "
            #     f"after_line={ch.after_line}")
            ch.before = self._parse_script(ch.before_src, ch.before_line)
            ch.after = self._parse_script(ch.after_src, ch.after_line)
            ch.template = TemplateParser(ch.template_src, ch.template_line or ch.line).parse()

        # Проверка
        checker = Checker(self.chapters)
        for name, blk in self.modules.items():
            if blk is not None:
                checker.check_program(blk)
        for name, ch in self.chapters.items():
            if ch.before: checker.check_program(ch.before)
            if ch.after:  checker.check_program(ch.after)
            checker.check_template(ch.template)

    def _parse_script(self, src, start_line):
        if not src.strip():
            return A.Block([])
        tokens = tokenize_script(src, start_line=start_line)
        return ScriptParser(tokens).parse_program()

    # ---------- Выполнение ----------
    def run(self, display):
        self.display = display

        # _init
        # if self.modules.get("_init") is not None:
        #     self._exec_block(self.modules["_init"])


        # _initial
        self.env.set("service", "_current", None)
        self.env.set("service", "_next", None)
        self.env.set("service", "_prev", None)

        if "_initial" in self.chapters:
            self.play("_initial", use_common=False)
            if self.env.get("service", "_next") is None:
                if self.order:
                    # первая глава, исключая системные
                    first = self._find_first_chapter()
                    self.env.set("service", "_next", first)
        else:
            if self.order:
                first = self._find_first_chapter()
                self.env.set("service", "_next", first)

        # # первая глава
        # first = self.env.get("service", "_next")
        # if first is None:
        #     if not self.order:
        #         raise RuntimeError_("Нет глав для запуска: сценарий не содержит ни одной главы")
        #     first = self.order[0]

        # if first not in self.chapters:
        #     raise RuntimeError_(f"Глава #{first} не найдена (первая глава для запуска)")
        
        # цикл
        while True:
            nxt = self.env.get("service", "_next")
            
            if nxt is None:
                break

            # _between
            if "_between" in self.chapters:
                self.play("_between", use_common=False)
                nxt = self.env.get("service", "_next")
                if nxt is None:
                    break

            # chosen
            chosen = nxt
            self.env.set("service", "_prev", self.env.get("service", "_current"))
            self.env.set("service", "_current", chosen)
            self.env.set("service", "_next", None)

            # play
            self.play(chosen, use_common=True)

            # после play: $_next установлен (или None)
            if self.env.get("service", "_is_final"):
                break

        # _final
        if "_final" in self.chapters:
            self.play("_final", use_common=False)

        # self.env.set("service", "_current", current)

        # while current is not None:
        #     ch = self.chapters.get(current)
        #     if ch is None:
        #         raise RuntimeError_(f"Глава #{current} не найдена")

        #     # сброс _is_final и locals для новой главы
        #     self.env.set("service", "_is_final", False)
        #     self.env.leave_chapter()   # locals = {}

        #     # _before
        #     self.env.enter_chapter(self._pending_params)   # установка параметров
        #     self._pending_params = {}
        #     self._turns = []
        #     self._switched = False
        #     self._switched_to = None

        #     # _before
        #     if self.modules.get("_before") is not None:
        #         self._exec_block(self.modules["_before"])

        #     # если был switch to — не выводим шаблон, не запускаем after, переходим сразу
        #     if self._switched:
        #         target = self._switched_to
        #         self.env.set("service", "_from", current)
        #         self.env.set("service", "_next", target)
        #         current = target
        #         self.env.set("service", "_current", current)
        #         continue
            
        #     # before главы — с параметрами
        #     # self.env.enter_chapter(self._pending_params)           
        #     if ch.before:
        #         self._exec_block(ch.before)

        #     # если был switch to — не выводим шаблон, не запускаем after, переходим сразу
        #     if self._switched:
        #         target = self._switched_to
        #         self.env.set("service", "_from", current)
        #         self.env.set("service", "_next", target)
        #         current = target
        #         self.env.set("service", "_current", current)
        #         continue

        #     # _is_final: по отсутствию turn-вариантов: поправка, финальность устанавливается только принудительно
        #     # отсутствие вариантов - само по себе не признак конца игры
        #     # этот признак - пустой _next
        #     # то есть конец игры если: _is_final  OR _next is None
        #     # перед новой главой обнуляем _next
        #     # self.env.set("service", "_is_final", len(self._turns) == 0) 

        #     # шаблон
        #     rendered = self._render_template(ch.template)
        #     self.display.print(rendered)

           
        #     # варианты перехода
        #     if self._turns:
        #         for idx, (chap_name, desc, _params) in enumerate(self._turns, 1):
        #             self.display.print(f"  {idx}) {desc}")

        #         chosen = None
        #         chosen_params = {}
        #         while True:
        #             ans = self.display.input("> ").strip()

        #             kind, _ = self._handle_command(ans)
        #             if kind == "exit":
        #                 self.display.print("Выход.")
        #                 self.env.set("service", "_next", None)
        #                 self.env.set("service", "_is_final", True)
        #                 chosen = None
        #                 break
        #             if kind == "continue":
        #                 continue

        #             try:
        #                 choice = int(ans)
        #                 if not (1 <= choice <= len(self._turns)):
        #                     raise ValueError
        #             except ValueError:
        #                 self.display.print("Некорректный выбор. Введите номер варианта.")
        #                 continue

        #             chosen, chosen_desc, chosen_params = self._turns[choice - 1]
        #             break

        #         if chosen is None:
        #             # выход по команде :exit
        #             break

        #         self.env.set("service", "_next", chosen)
        #         self._pending_params = chosen_params
        #     else:
        #         self.env.set("service", "_next", None)
        #         self._pending_params = {}



        #     # after главы
        #     if ch.after:
        #         self._exec_block(ch.after)

        #     # _after глобальный
        #     if self.modules.get("_after") is not None:
        #         self._exec_block(self.modules["_after"])

        #     # финальность — окончательная, после _after
        #     if self.env.get("service", "_is_final"):
        #         break

        #     nxt = self.env.get("service", "_next")
        #     if nxt is None:
        #         break

        #     # текущая глава становится старой (фром), а новая - текущей. Новая - обнуляется.
        #     self.env.set("service", "_from", current)
        #     current = nxt
        #     self.env.set("service", "_current", current)
            

    # ---------- Выполнение блоков ----------
    def _exec_block(self, block):
        last = None
        self._skipped = False
        for st in block.stmts:
            if self._skipped:
                break
            last = self._exec_stmt(st)
            if self._switched or self._skipped:
                break
        return last

    def _exec_stmt(self, s):
        if isinstance(s, A.Assign):
            if self._in_template_render > 0 and s.target.kind in ("global", "service"):
                raise RuntimeError_(
                    f"Нельзя изменять {s.target.kind} переменную {s.target.name} "
                    f"при вызове из шаблона"
                )
            val = self._eval(s.value)
            # print(f"[DEBUG] Assign {s.target.kind}.{s.target.name!r} = {val!r}")
            self.env.set(s.target.kind, s.target.name, val)
            return val

        if isinstance(s, A.IfStmt):
            for cond, st in s.branches:
                if self._truthy(self._eval(cond)):
                    return self._exec_stmt(st)
            if s.else_stmt:
                return self._exec_stmt(s.else_stmt)
            return None

        if isinstance(s, A.Block):
            return self._exec_block(s)

        if isinstance(s, A.TurnStmt):
            if self._in_call:
                raise RuntimeError_("turn запрещён внутри call")
            chap = self._eval_chapter(s.chapter)
            desc = self._eval(s.description)
            params = {k: self._eval(v) for k, v in s.params.items()}
            if chap is not None:
                self._turns.append((chap, self._render_value(desc), params))
            return chap

        if isinstance(s, A.SwitchStmt):
            if self._in_call:
                raise RuntimeError_("switch to запрещён внутри call")
            chap = self._eval_chapter(s.chapter)
            params = {k: self._eval(v) for k, v in s.params.items()}
            self._switched = True
            self._switched_to = chap
            self._pending_params = params
            return chap

        if isinstance(s, A.SkipStmt):
            self._skipped = True
            return None

        if isinstance(s, A.ExprStmt):
            return self._eval(s.expr)

        raise RuntimeError_(f"Неизвестный оператор: {type(s).__name__}")

    # ---------- Вычисление выражений ----------
    def _eval(self, e):
        if isinstance(e, A.Literal):
            return e.value
        
        if isinstance(e, A.VarRef):
            if e.dynamic:
                name = e.name
                kind = "global"
            else:
                kind = e.kind
                name = e.name
            if not self.env.exists(kind, name):
                return None
            return self.env.get(kind, name)

        if isinstance(e, A.DynVarName):
            name = self._eval(e.name_expr)
            if not isinstance(name, str):
                raise RuntimeError_(f"$(...): ожидалось имя, получено {name!r}")
            key = name if name.startswith(".") else "." + name
            return self.env.get("global", key)

        if isinstance(e, A.ChapterLiteral):
            return e.name

        if isinstance(e, A.ChapterRef):
            name = self._eval(e.name_expr)
            return name
            

        # Вызов процедуры и шаблона
        if isinstance(e, A.CallExpr):
            return self._call_chapter(e.name, e.params)
        
        if isinstance(e, A.InsertExpr):
            return self._insert_chapter(e.name, e.params)

        if isinstance(e, A.Unary):
            v = self._eval(e.operand)
            if e.op == "NOT":
                return not self._truthy(v)
            if e.op == "-":
                return -self._num(v)
            raise RuntimeError_(f"Неизвестный унарный оператор {e.op}")

        if isinstance(e, A.Binary):
            if e.op == "AND":
                return self._truthy(self._eval(e.left)) and self._truthy(self._eval(e.right))
            if e.op == "OR":
                return self._truthy(self._eval(e.left)) or self._truthy(self._eval(e.right))

            l = self._eval(e.left)
            r = self._eval(e.right)

            if e.op == "==":
                return l == r
            if e.op == ">":
                return self._num(l) > self._num(r)
            if e.op == "<":
                return self._num(l) < self._num(r)
            if e.op == ">=":
                return self._num(l) >= self._num(r)
            if e.op == "<=":
                return self._num(l) <= self._num(r)
            if e.op == "+":
                if isinstance(l, str) or isinstance(r, str):
                    return self._render_value(l) + self._render_value(r)
                return self._num(l) + self._num(r)
            if e.op == "-":
                return self._num(l) - self._num(r)
            if e.op == "*":
                return self._num(l) * self._num(r)
            if e.op == "/":
                return self._num(l) / self._num(r)

        raise RuntimeError_(f"Неизвестное выражение: {type(e).__name__}")

    def _eval_chapter(self, e):
        v = self._eval(e)
        if not isinstance(v, str):
            raise RuntimeError_(f"Ожидалась ссылка на главу, получено {v!r}")
        if v not in self.chapters:
            raise RuntimeError_(f"Глава #{v} не найдена")
        return v

    @staticmethod
    def _truthy(v):
        if v is None:
            return False
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return v != 0
        if isinstance(v, str):
            return v != ""
        return bool(v)

    @staticmethod
    def _num(v):
        if isinstance(v, bool):
            return 1 if v else 0
        if isinstance(v, (int, float)):
            return v
        if isinstance(v, str):
            try:
                return float(v)
            except ValueError:
                return 0
        return 0

    @staticmethod
    def _render_value(v):
        if v is None:
            return ""
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    # ---------- Рендер шаблона ----------
    def _render_template(self, tmpl):
        self._in_template_render += 1
        try:
            return self._render_nodes(tmpl.nodes)
        finally:
            self._in_template_render -= 1

    def _render_nodes(self, nodes):
        out = []
        for node in nodes:
            if isinstance(node, A.TemplateText):
                out.append(node.text)
            elif isinstance(node, A.TemplateVar):
                if isinstance(node.expr, A.DynVarName):
                    name = self._eval(node.expr.name_expr)
                    val = self.env.get("global", name) if self.env.exists("global", name) else None
                else:
                    val = self._eval(node.expr)
                out.append(self._render_value(val))
            elif isinstance(node, A.TemplateInterp):
                val = self._eval(node.expr)
                out.append(self._render_value(val))
            elif isinstance(node, A.TemplateIf):
                done = False
                for cond, ns in node.branches:
                    if self._truthy(self._eval(cond)):
                        out.append(self._render_nodes(ns))
                        done = True
                        break
                if not done and node.else_nodes:
                    out.append(self._render_nodes(node.else_nodes))

        return "".join(out)

    # вызов главы как функции или шаблона
    def _call_chapter(self, name_expr, params_exprs):
        name = self._eval(name_expr)

        # 1. Пользовательская глава (proc или обычная) — before-секция
        chap = self.chapters.get(name)
        if chap is not None:
            return self._call_chapter_before(chap, params_exprs)

        # 2. Встроенная функция
        builtin = BUILTINS.get(name)
        if builtin is not None:
            params = {k: self._eval(v) for k, v in params_exprs.items()}
            return builtin(self, params)

        raise RuntimeError_(f"Глава #{name} не найдена")


    # вызов главы как функции (исполняется скрипт before)
    def _call_chapter_before(self, chap, params_exprs):
        params = {k: self._eval(v) for k, v in params_exprs.items()}

        # сохранить контекст
        saved_locals = self.env.locals
        saved_skipped = self._skipped
        saved_switched = self._switched
        saved_switched_to = self._switched_to
        saved_return = self._return_value
        saved_in_call = self._in_call

        self.env.enter_chapter(params)
        self._skipped = False
        self._switched = False
        self._switched_to = None
        self._return_value = None
        self._in_call = True

        try:
            if chap.before:
                self._exec_block(chap.before)
            return self._return_value
        finally:
            self.env.locals = saved_locals
            self._skipped = saved_skipped
            self._switched = saved_switched
            self._switched_to = saved_switched_to
            self._return_value = saved_return
            self._in_call = saved_in_call


    # вызов главы для вставки шаблона
    def _insert_chapter(self, name_expr, params_exprs):
        name = self._eval_chapter(name_expr)
        if name is None:
            return None
        chap = self.chapters.get(name)
        if chap is None:
            return None

        params = {k: self._eval(v) for k, v in params_exprs.items()}

        saved_locals = self.env.locals
        self.env.enter_chapter(params)
        try:
            rendered = self._render_template(chap.template)
        finally:
            self.env.locals = saved_locals

        return rendered if rendered else None