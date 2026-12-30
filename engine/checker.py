from . import ast_nodes as A
from .errors import CheckError
from .builtins import BUILTINS


class Checker:
    """
    Статическая проверка:
      - служебные переменные не создаются (только присваивание существующих)
      - ссылки на главы валидны (если статический литерал)
      - нет присваивания в шаблон и т.п.
    """
    def __init__(self, chapters):
        self.chapters = chapters  # dict name -> Chapter

    def check_program(self, block):
        self._check_block(block)

    def _check_block(self, block):
        for s in block.stmts:
            self._check_stmt(s)

    def _check_stmt(self, s):
        
        if isinstance(s, A.Assign):
            if s.target.kind == "service" and not s.target.dynamic:
                # можно менять только _from/_next/_current
                if s.target.name not in ("_from", "_next", "_current","_is_final","_content"):
                    raise CheckError(f"Нельзя создавать служебную переменную ${s.target.name}")
            self._check_expr(s.value)
              
        elif isinstance(s, A.IfStmt):
            for cond, st in s.branches:
                self._check_expr(cond)
                self._check_stmt(st)
            if s.else_stmt:
                self._check_stmt(s.else_stmt)

        elif isinstance(s, A.Block):
            self._check_block(s)

        elif isinstance(s, A.WhileStmt):
            self._check_expr(s.condition)
            self._check_block(s.body)

        elif isinstance(s, A.BreakStmt):
            # break только внутри while — статически сложно проверить (вложенные if/turn)
            # разрешаем; при выполнении вне while — _break установится, но ни на что не повлияет
            pass

        elif isinstance(s, A.TurnGroup):
            self._check_expr(s.description)
            self._check_block(s.body)

        elif isinstance(s, A.TurnStmt):
            self._check_chapter_expr(s.chapter)
            self._check_expr(s.description)
            for k, v in s.params.items():
                self._check_expr(v)

        elif isinstance(s, A.SwitchStmt):
            self._check_chapter_expr(s.chapter)
            for k, v in s.params.items():
                self._check_expr(v)



        elif isinstance(s, A.ExprStmt):
            self._check_expr(s.expr)

        elif isinstance(s, A.SkipStmt):
            pass

        elif isinstance(s, A.ReturnStmt):
            if s.value is not None:
                self._check_expr(s.value)

        else:
            raise CheckError(f"Неизвестный оператор: {type(s).__name__}")

        

    def _check_expr(self, e):
        if isinstance(e, (A.Literal, A.VarRef)):
            return
        if isinstance(e, A.DynVarName):
            self._check_expr(e.name_expr); return
        if isinstance(e, A.ChapterRef):
            self._check_expr(e.name_expr); return
        if isinstance(e, A.ChapterLiteral):
            self._check_chapter_name(e.name); return
        if isinstance(e, A.Binary):
            self._check_expr(e.left); self._check_expr(e.right); return
        if isinstance(e, A.Unary):
            self._check_expr(e.operand); return
        if isinstance(e, A.CallExpr):
            self._check_call_or_insert(e, is_insert=False); return
        if isinstance(e, A.InsertExpr):
            self._check_call_or_insert(e, is_insert=True); return
        raise CheckError(f"Неизвестное выражение: {type(e).__name__}")

    def _check_chapter_expr(self, e):
        self._check_expr(e)

    def _check_chapter_name(self, name):
        if name not in self.chapters:
            raise CheckError(f"Ссылка на несуществующую главу #{name}")

    def check_template(self, tmpl):
        for node in tmpl.nodes:
            self._check_tmpl_node(node)

    def _check_tmpl_node(self, node):
        if isinstance(node, A.TemplateText):
            return
        if isinstance(node, A.TemplateVar):
            self._check_expr(node.expr); return
        if isinstance(node, A.TemplateInterp):
            self._check_expr(node.expr); return
        if isinstance(node, A.TemplateIf):
            for cond, ns in node.branches:
                self._check_expr(cond)
                for n in ns:
                    self._check_tmpl_node(n)
            for n in (node.else_nodes or []):
                self._check_tmpl_node(n)
            return
        raise CheckError(f"Неизвестный узел шаблона: {type(node).__name__}")

    def _check_call_or_insert(self, e, is_insert):
        """Проверка CallExpr / InsertExpr."""
        # имя главы/функции
        if isinstance(e.name, A.ChapterLiteral):
            name = e.name.name
            if name not in self.chapters and not BUILTINS.exists(name):
                kind = "insert" if is_insert else "call"
                raise CheckError(f"{kind}: глава/функция #{name} не найдена")
            # для insert встроенные функции не поддерживаются (только главы)
            if is_insert and name not in self.chapters:
                raise CheckError(f"insert: #{name} — не глава (встроенные функции не поддерживаются)")
        else:
            self._check_expr(e.name)

        # параметры — только именованные, имена валидны
        for k, v in e.params.items():
            if "." in k or k.startswith("_"):
                raise CheckError(
                    f"Имя параметра не должно содержать '.' или начинаться с '_': {k!r}"
                )
            self._check_expr(v)
    