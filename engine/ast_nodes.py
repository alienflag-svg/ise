from dataclasses import dataclass, field
from typing import Any, List, Optional


# ---------- Выражения ----------
class Expr:
    pass


@dataclass
class Literal(Expr):
    value: Any


@dataclass
class VarRef(Expr):
    kind: str      # 'global' | 'service' | 'local'
    name: str
    dynamic: bool = False  # $(выражение)


@dataclass
class DynVarName(Expr):
    """$(выражение) — выражение даёт имя переменной (глобальной)."""
    name_expr: Expr


@dataclass
class Binary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class Unary(Expr):
    op: str
    operand: Expr


@dataclass
class ChapterRef(Expr):
    """#(выражение) — ссылка на главу."""
    name_expr: Expr


@dataclass
class ChapterLiteral(Expr):
    name: str


# ---------- Операторы ----------
class Stmt:
    pass


@dataclass
class Assign(Stmt):
    target: VarRef
    value: Expr


@dataclass
class ExprStmt(Stmt):
    expr: Expr


@dataclass
class IfStmt(Stmt):
    branches: List[tuple]  # [(cond_expr, stmt), ...]
    else_stmt: Any = None


@dataclass
class Block(Stmt):
    stmts: List[Stmt] = field(default_factory=list)


@dataclass
class TurnStmt(Stmt):
    chapter: Expr
    description: Expr
    params: dict = field(default_factory=dict)   # {name: Expr}
    on_select: Optional[Block] = None   # ← мини-блок after

@dataclass
class TurnGroup(Stmt):
    description: Expr
    body: Block


@dataclass
class SwitchStmt(Stmt):
    chapter: Expr
    params: dict = field(default_factory=dict)


@dataclass
class SkipStmt(Stmt):
    pass


# ---------- Шаблон ----------
@dataclass
class TemplateText:
    text: str


@dataclass
class TemplateVar:
    expr: Expr  # VarRef или DynVarName


@dataclass
class TemplateInterp:
    expr: Expr  # ${выражение}


@dataclass
class TemplateIf:
    branches: List[tuple]  # [(cond_expr, [template_nodes]), ...]
    else_nodes: List[Any] = None


@dataclass
class Template:
    nodes: List[Any] = field(default_factory=list)

#---------------------------Вызов процедур--------------------------------
@dataclass
class CallExpr(Expr):
    name: Expr
    params: dict = field(default_factory=dict)

@dataclass
class InsertExpr(Expr):
    name: Expr
    params: dict = field(default_factory=dict)

@dataclass
class ReturnStmt(Stmt):
    value: Optional[Expr] = None


#------------------------Циклы--------------------------------------------
@dataclass
class WhileStmt(Stmt):
    condition: Expr
    body: Block

@dataclass
class BreakStmt(Stmt):
    pass