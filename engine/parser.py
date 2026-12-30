from . import ast_nodes as A
from .lexer import (
    tokenize_script, TT_IDENT, TT_NUMBER, TT_STRING, TT_OP,
    TT_LPAREN, TT_RPAREN, TT_LBRACE, TT_RBRACE, TT_SEMI, TT_COMMA,
    TT_VAR, TT_CHAPTER, TT_TURN, TT_SWITCH, TT_TO, TT_SKIP,
    TT_IF, TT_ELSEIF, TT_ELSE, TT_EOF, TT_CALL, TT_INSERT, TT_RETURN, PARAM_NAME_TOKENS, 
    TT_WHILE, TT_BREAK,
)
from .errors import ParseError


#тип переменной
def var_kind(name: str) -> str:
    if name.startswith("$_"):
        return "service"
    if name.startswith("$."):
        return "global"
    return "local"


def var_base(name: str) -> str:
    """Убирает только ведущий '$'. '.' и '_' сохраняются как часть имени."""
    if name.startswith("$"):
        name = name[1:]
    return name


class ScriptParser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0

    def peek(self, k=0):
        return self.toks[min(self.pos + k, len(self.toks) - 1)]

    def next(self):
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def expect(self, tt):
        t = self.next()
        if t[0] != tt:
            raise ParseError(f"Ожидалось {tt}, получено {t[0]} ({t[1]!r})", t[2], t[3])
        return t

    # ---------- Программа ----------
    def parse_program(self):
        stmts = []
        while self.peek()[0] != TT_EOF:
            stmts.append(self.parse_stmt())
        return A.Block(stmts)

    # ---------- Операторы ----------
    def parse_stmt(self):
        t = self.peek()
        tt = t[0]

        if tt == TT_VAR:
            # присваивание
            return self.parse_assign()

        if tt == TT_IF:
            return self.parse_if()

        if tt == TT_LBRACE:
            return self.parse_block()

        if tt == TT_TURN:
            return self.parse_turn()

        if tt == TT_SWITCH:
            return self.parse_switch()

        if tt == TT_SKIP:
            self.next()
            self.expect(TT_SEMI)
            return A.SkipStmt()

        if tt == TT_WHILE:
            return self.parse_while()
        
        if tt == TT_BREAK:
            self.next(); self.expect(TT_SEMI); return A.BreakStmt()
        
        if tt == TT_RETURN:
            return self.parse_return()

        # выражение-оператор (например, вызов #(...) или голое выражение)
        expr = self.parse_expr()
        if self.peek()[0] == TT_SEMI:
            self.next()
        return A.ExprStmt(expr)

    def parse_assign(self):
        t = self.expect(TT_VAR)
        kind = var_kind(t[1])
        name = var_base(t[1])
        target = A.VarRef(kind, name, dynamic=False)
        self.expect(TT_OP)  # '='
        value = self.parse_expr()
        self.expect(TT_SEMI)
        return A.Assign(target, value)

    def parse_block(self):
        self.expect(TT_LBRACE)
        stmts = []
        while self.peek()[0] != TT_RBRACE:
            stmts.append(self.parse_stmt())
        self.expect(TT_RBRACE)
        return A.Block(stmts)

    def parse_if(self):
        self.expect(TT_IF)
        cond = self.parse_expr()
        then_stmt = self.parse_stmt()
        branches = [(cond, then_stmt)]
        else_stmt = None

        while self.peek()[0] == TT_ELSEIF:
            self.next()
            c = self.parse_expr()
            s = self.parse_stmt()
            branches.append((c, s))

        if self.peek()[0] == TT_ELSE:
            self.next()
            else_stmt = self.parse_stmt()

        # завершающая ;
        if self.peek()[0] == TT_SEMI:
            self.next()

        return A.IfStmt(branches, else_stmt)

    # def parse_turn(self):
    #     self.expect(TT_TURN)
    #     chap, params = self.parse_chapter_with_params()
    #     self.expect(TT_COMMA)
    #     desc = self.parse_expr()
    #     self.expect(TT_SEMI)
    #     return A.TurnStmt(chap, desc, params)

    def parse_turn(self):
        self.expect(TT_TURN)
        if self.peek()[0] == TT_LBRACE:
            # группа — блок операторов
            self.next()  # '{'
            body = []
            while self.peek()[0] != TT_RBRACE:
                body.append(self.parse_stmt())
            self.expect(TT_RBRACE)
            self.expect(TT_COMMA)
            desc = self.parse_expr()
            self.expect(TT_SEMI)
            return A.TurnGroup(desc, A.Block(body))
        # обычный вариант
        chap, params = self.parse_chapter_with_params()
        self.expect(TT_COMMA)
        desc = self.parse_expr()
        # блок on_select_after
        on_select = None
        if self.peek()[0] == TT_COMMA:
            self.next()  # вторая запятая
            on_select = self.parse_block()

        self.expect(TT_SEMI)
        return A.TurnStmt(chapter=chap, description=desc, params=params, on_select=on_select)




    def parse_switch(self):
        self.expect(TT_SWITCH)
        self.expect(TT_TO)
        chap, params = self.parse_chapter_with_params()
        self.expect(TT_SEMI)
        return A.SwitchStmt(chap, params)

    def parse_chapter_expr(self):
        t = self.peek()
        if t[0] == TT_CHAPTER:
            self.next()
            # #name  или  #(выражение)
            if t[1] == "#":
                # это #( — но лексер выдаёт TT_CHAPTER только для #ident
                raise ParseError("Некорректная ссылка на главу", t[2], t[3])
            return A.ChapterLiteral(t[1][1:])
        if t[0] == TT_OP and t[1] == "#":
            # не используется, т.к. #( обрабатывается лексером отдельно
            raise ParseError("Некорректная ссылка на главу", t[2], t[3])
        # #(выражение)
        if t[0] == TT_CHAPTER and t[1] == "#":
            pass
        # Обработка #( — лексер не выдаёт такой токен; см. ниже
        raise ParseError(f"Ожидалась ссылка на главу, получено {t[1]!r}", t[2], t[3])

    def parse_chapter_with_params(self):
        """#name, #name(p1=e1, ...), #(expr), #(expr)(p1=e1, ...)"""
        t = self.peek()
        if t[0] != TT_CHAPTER:
            raise ParseError(f"Ожидалась ссылка на главу, получено {t[1]!r}", t[2], t[3])
        self.next()
        if t[1] == "#(":
            e = self.parse_expr()
            self.expect(TT_RPAREN)
            chap = A.ChapterRef(e)
        else:
            chap = A.ChapterLiteral(t[1][1:])

        params = {}
        if self.peek()[0] == TT_LPAREN:
            self.next()
            if self.peek()[0] != TT_RPAREN:
                while True:
                    name_tok = self.peek()
                    if name_tok[0] not in PARAM_NAME_TOKENS:
                        raise ParseError(
                            f"Ожидалось имя параметра, получено {name_tok[1]!r}",
                            name_tok[2], name_tok[3],
                        )
                    self.next()
                    pname = name_tok[1]
                    if "." in pname or pname.startswith("_"):
                        raise ParseError(
                            f"Имя параметра не должно содержать '.' или начинаться с '_': {pname!r}",
                            name_tok[2], name_tok[3],
                        )
                    op_tok = self.expect(TT_OP)  # '='
                    if op_tok[1] != "=":
                        raise ParseError(f"Ожидалось '=', получено {op_tok[1]!r}", op_tok[2], op_tok[3])
                    pval = self.parse_expr()
                    params[pname] = pval
                    if self.peek()[0] == TT_COMMA:
                        self.next()
                        continue
                    break
            self.expect(TT_RPAREN)
        return chap, params


    # Цикл WHILE
    def parse_while(self):
        self.expect(TT_WHILE)
        cond = self.parse_expr()
        body = self.parse_block()
        return A.WhileStmt(cond, body)

    # ---------- Выражения ----------
    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek()[0] == TT_IDENT and self.peek()[1].upper() == "OR":
            self.next()
            right = self.parse_and()
            left = A.Binary("OR", left, right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek()[0] == TT_IDENT and self.peek()[1].upper() == "AND":
            self.next()
            right = self.parse_not()
            left = A.Binary("AND", left, right)
        return left

    def parse_not(self):
        if self.peek()[0] == TT_IDENT and self.peek()[1].upper() == "NOT":
            self.next()
            return A.Unary("NOT", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        while self.peek()[0] == TT_OP and self.peek()[1] in ("==", ">=", "<=", ">", "<"):
            op = self.next()[1]
            right = self.parse_add()
            left = A.Binary(op, left, right)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek()[0] == TT_OP and self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            right = self.parse_mul()
            left = A.Binary(op, left, right)
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while self.peek()[0] == TT_OP and self.peek()[1] in ("*", "/"):
            op = self.next()[1]
            right = self.parse_unary()
            left = A.Binary(op, left, right)
        return left

    def parse_unary(self):
        if self.peek()[0] == TT_OP and self.peek()[1] == "-":
            self.next()
            return A.Unary("-", self.parse_unary())
        return self.parse_primary()

    def parse_primary(self):
        t = self.peek()
        tt = t[0]

        if tt == TT_NUMBER:
            self.next()
            return A.Literal(t[1])

        if tt == TT_STRING:
            self.next()
            return A.Literal(t[1])

        if tt == TT_VAR:
            self.next()
            kind = var_kind(t[1])
            name = var_base(t[1])
            return A.VarRef(kind, name)

        if tt == TT_CHAPTER:
            self.next()
            return A.ChapterLiteral(t[1][1:])

        if tt == TT_CALL:
            self.next()
            chap, params = self.parse_chapter_with_params()
            return A.CallExpr(chap, params)

        if tt == TT_INSERT:
            self.next()
            chap, params = self.parse_chapter_with_params()
            return A.InsertExpr(chap, params)

        if tt == TT_LPAREN:
            self.next()
            e = self.parse_expr()
            self.expect(TT_RPAREN)
            return e

        if tt == TT_IDENT:
            # булевы литералы
            if t[1].lower() == "true":
                self.next(); return A.Literal(True)
            if t[1].lower() == "false":
                self.next(); return A.Literal(False)
            if t[1].lower() == "null":
                self.next(); return A.Literal(None)

        raise ParseError(f"Неожиданный токен в выражении: {t[1]!r}", t[2], t[3])


# ---------- Разбор шаблона ----------
class TemplateParser:
    """
    Шаблон — это сырой текст. Разбираем его вручную, распознавая:
      $var, $(expr), ${expr}, $if(expr) ... $elseif ... $else ... $;
      // комментарии до конца строки
    """

    def __init__(self, text: str, start_line: int = 1):
        self.text = text
        self.i = 0
        self.n = len(text)
        self.line = start_line or 1


    def _skip_line_if_empty(self):
        """
        Если от текущей позиции до конца строки только пробелы/табы,
        пропускает их и перевод строки. Иначе — ничего не делает.
        Возвращает True, если перевод строки был пропущен.
        """
        j = self.i
        while j < self.n and self.text[j] in " \t\r":
            j += 1
        if j < self.n and self.text[j] == "\n":
            # до конца строки только пробелы → пропускаем всё до \n включительно
            self.i = j + 1
            self.line += 1
            return True
        if j >= self.n:
            # конец текста — пропускаем пробелы
            self.i = j
            return True
        return False

    def parse(self):
        nodes, _ = self._parse_until(None)
        return A.Template(nodes)

    def _parse_until(self, stop_tokens):
        """
        stop_tokens: None или set{'elseif','else','end'}
        Возвращает (nodes, stop_kind).
        """
        nodes = []
        buf = []

        def flush():
            if buf:
                nodes.append(A.TemplateText("".join(buf)))
                buf.clear()

        while self.i < self.n:
            ch = self.text[self.i]

            # комментарий
            if self.text.startswith("//", self.i):
                # определить, есть ли текст до комментария в текущей строке
                buf_str = "".join(buf)
                last_nl = buf_str.rfind("\n")
                current_line_part = buf_str[last_nl + 1:] if last_nl >= 0 else buf_str
                has_text_before = any(c not in " \t\r" for c in current_line_part)

                # пропустить комментарий до \n
                while self.i < self.n and self.text[self.i] != "\n":
                    self.i += 1

                if not has_text_before:
                    # комментарий — единственное содержимое строки
                    # удалить пробелы/табы из буфера (отступ перед комментарием)
                    while buf:
                        s = buf[-1]
                        stripped = s.rstrip(" \t\r")
                        if stripped:
                            if stripped != s:
                                buf[-1] = stripped
                            break
                        buf.pop()
                    # съесть \n
                    if self.i < self.n and self.text[self.i] == "\n":
                        self.i += 1
                        self.line += 1
                # иначе: \n остаётся, будет обработан в следующей итерации
                continue

            # перевод строки
            if ch == "\n":
                buf.append("\n")
                self.i += 1
                self.line += 1
                continue

            # $...
            if ch == "$":
                if self.text.startswith("$if(", self.i):
                    flush()
                    self.i += 4
                    cond = self._read_paren_expr()
                    self._skip_line_if_empty()
                    then_nodes, stop = self._parse_until({"elseif", "else", "end"})
                    branches = [(cond, then_nodes)]
                    else_nodes = None

                    while stop == "elseif":
                        self.i += len("$elseif(")
                        c = self._read_paren_expr()
                        self._skip_line_if_empty()
                        ns, stop = self._parse_until({"elseif", "else", "end"})
                        branches.append((c, ns))

                    if stop == "else":
                        self.i += len("$else")
                        self._skip_line_if_empty()
                        else_nodes, stop = self._parse_until({"end"})

                    if stop != "end":
                        raise ParseError("Не закрыт блок $if (ожидалось $;)", self.line)
                    self.i += len("$;")
                    self._skip_line_if_empty()
                    nodes.append(A.TemplateIf(branches, else_nodes or []))
                    continue

                if self.text.startswith("$elseif(", self.i):
                    if stop_tokens and "elseif" in stop_tokens:
                        flush()
                        return nodes, "elseif"
                    raise ParseError("$elseif без $if", self.line)

                if self.text.startswith("$else", self.i) and (
                    self.i + 5 >= self.n or not (self.text[self.i+5].isalnum() or self.text[self.i+5] in "_.")
                ):
                    if stop_tokens and "else" in stop_tokens:
                        flush()
                        return nodes, "else"
                    raise ParseError("$else без $if", self.line)

                if self.text.startswith("$;", self.i):
                    if stop_tokens and "end" in stop_tokens:
                        flush()
                        return nodes, "end"
                    raise ParseError("$; без $if", self.line)

                # ${выражение}
                if self.text.startswith("${", self.i):
                    flush()
                    self.i += 2
                    expr_src, start_line = self._read_until_brace()
                    expr = parse_expr_string(expr_src, start_line)
                    nodes.append(A.TemplateInterp(expr))
                    continue

                # $(выражение)
                if self.text.startswith("$(", self.i):
                    flush()
                    self.i += 2
                    expr_src, start_line = self._read_until_paren()
                    expr = parse_expr_string(expr_src, start_line)
                    nodes.append(A.TemplateVar(A.DynVarName(expr)))
                    continue

                # $name
                j = self.i + 1
                prefix = ""
                if j < self.n and self.text[j] in "_.":
                    prefix = self.text[j]
                    j += 1
                k = j
                while k < self.n and (self.text[k].isalnum() or self.text[k] in "_."):
                    k += 1
                if k == j and not prefix:
                    buf.append("$")
                    self.i += 1
                    continue
                name = "$" + prefix + self.text[j:k]
                flush()
                nodes.append(A.TemplateVar(A.VarRef(var_kind(name), var_base(name))))
                self.i = k
                continue

            buf.append(ch)
            self.i += 1

        flush()
        if stop_tokens:
            return nodes, None
        return nodes, None

    def _read_paren_expr(self):
        """Читает выражение до соответствующей ')'. self.i стоит после '('."""
        start_line = self.line
        depth = 1
        start = self.i
        while self.i < self.n and depth > 0:
            c = self.text[self.i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            elif c == "\n":
                self.line += 1
            self.i += 1
        if depth != 0:
            raise ParseError("Не закрыта скобка в шаблоне", start_line)
        src = self.text[start:self.i]
        self.i += 1
        return parse_expr_string(src, start_line)

    def _read_until_brace(self):
        start_line = self.line
        depth = 1
        start = self.i
        lines = 0
        while self.i < self.n and depth > 0:
            c = self.text[self.i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            elif c == "\n":
                lines += 1
            self.i += 1
        if depth != 0:
            raise ParseError("Не закрыта скобка ${", start_line)
        src = self.text[start:self.i]
        self.i += 1
        return src, lines

    def _read_until_paren(self):
        start_line = self.line
        depth = 1
        start = self.i
        lines = 0
        while self.i < self.n and depth > 0:
            c = self.text[self.i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            elif c == "\n":
                lines += 1
            self.i += 1
        if depth != 0:
            raise ParseError("Не закрыта скобка $(", start_line)
        src = self.text[start:self.i]
        self.i += 1
        return src, lines


def parse_expr_string(src: str, line: int = 1):
    tokens = tokenize_script(src, start_line=line)
    p = ScriptParser(tokens)
    e = p.parse_expr()
    if p.peek()[0] != TT_EOF:
        raise ParseError("Лишние токены в выражении", p.peek()[2], p.peek()[3])
    return e