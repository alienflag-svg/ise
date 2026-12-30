import re
from .errors import LexerError

# Типы токенов скрипта
TT_IDENT = "IDENT"
TT_NUMBER = "NUMBER"
TT_STRING = "STRING"
TT_OP = "OP"
TT_LPAREN = "LPAREN"
TT_RPAREN = "RPAREN"
TT_LBRACE = "LBRACE"
TT_RBRACE = "RBRACE"
TT_SEMI = "SEMI"
TT_COMMA = "COMMA"
TT_VAR = "VAR"          # $name, $_name, $.name
TT_CHAPTER = "CHAPTER"  # #name
TT_TURN = "TURN"
TT_SWITCH = "SWITCH"
TT_TO = "TO"
TT_SKIP = "SKIP"
TT_IF = "IF"
TT_ELSEIF = "ELSEIF"
TT_ELSE = "ELSE"
TT_EOF = "EOF"
TT_CALL = "CALL"
TT_RETURN = "RETURN"
TT_INSERT = "INSERT"
TT_WHILE = "WHILE"
TT_BREAK = "BREAK"

KEYWORDS = {
    "if": TT_IF,
    "elseif": TT_ELSEIF,
    "else": TT_ELSE,
    "turn": TT_TURN,
    "switch": TT_SWITCH,
    "to": TT_TO,
    "skip": TT_SKIP,
    "call": TT_CALL,
    "insert": TT_INSERT,
    "return": TT_RETURN,
    "while": TT_WHILE,
    "break": TT_BREAK,
}

PARAM_NAME_TOKENS = {
    TT_IDENT, TT_TURN, TT_IF, TT_ELSEIF, TT_ELSE,
    TT_SWITCH, TT_TO, TT_SKIP,
}

# Операторы (длинные раньше коротких)
OPERATORS = ["==", ">=", "<=", "+", "-", "*", "/", ">", "<", "="]


# Идентификатор (ключевые слова, true/false/null, AND/OR/NOT) — ASCII
# IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")
IDENT_RE = re.compile(r"[\w.]+", re.UNICODE)

# Имя переменной после '$' — Unicode-буквы, цифры, '_', '.'
VAR_NAME_RE = re.compile(r"[\w.]+", re.UNICODE)

# Имя главы после '#' — Unicode-буквы, цифры, '_', '.'
CHAPTER_NAME_RE = re.compile(r"[\w.]+", re.UNICODE)

# Имя параметра в вызове turn/switch — Unicode-буквы, цифры, '_'
PARAM_NAME_RE = re.compile(r"[\w]+", re.UNICODE)

NUM_RE = re.compile(r"\d+(\.\d+)?")




def tokenize_script(src: str, start_line: int = 1):
    """
    Токенизирует текст скрипта (без шаблонных вставок).
    Возвращает список (type, value, line, col).
    """
    tokens = []
    i = 0
    line = start_line
    col = 1
    n = len(src)

    while i < n:
        ch = src[i]

        # пробелы
        if ch in " \t\r":
            i += 1
            col += 1
            continue

        # перевод строки
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue

        # комментарий
        if src.startswith("//", i):
            while i < n and src[i] != "\n":
                i += 1
            continue

        # строка в двойных кавычках
        if ch == '"':
            j = i + 1
            buf = []
            while j < n and src[j] != '"':
                if src[j] == "\\" and j + 1 < n:
                    nxt = src[j + 1]
                    if nxt == '"':
                        buf.append('"'); j += 2; continue
                    if nxt == "\\":
                        buf.append('\\'); j += 2; continue
                    if nxt == "n":
                        buf.append('\n'); j += 2; continue
                    if nxt == "t":
                        buf.append('\t'); j += 2; continue
                    buf.append("\\")
                    buf.append(nxt)
                    j += 2
                buf.append(src[j])
                j += 1

            if j >= n:
                raise LexerError("Незакрытая строка", line, col)
            tokens.append((TT_STRING, "".join(buf), line, col))
            col += (j - i + 1)
            i = j + 1
            continue

        # переменная
        if ch == "$":
            j = i + 1
            prefix = ""
            if j < n and src[j] in "_.":
                prefix = src[j]
                j += 1
            m = VAR_NAME_RE.match(src, j)
            if m:
                name = prefix + m.group(0)
                end = m.end()
            elif prefix:
                # $. или $_ — валидное имя из одного префикса
                name = prefix
                end = j
            else:
                raise LexerError("Ожидалось имя переменной после $", line, col)
            tokens.append((TT_VAR, "$" + name, line, col))
            col += (end - i)
            i = end
            continue

        # глава
        if ch == "#":
            if i + 1 < n and src[i + 1] == "(":
                tokens.append((TT_CHAPTER, "#(", line, col))
                i += 2
                col += 2
                continue
            j = i + 1
            m = CHAPTER_NAME_RE.match(src, j)
            if not m:
                raise LexerError("Ожидалось имя главы после #", line, col)
            tokens.append((TT_CHAPTER, "#" + m.group(0), line, col))
            col += (m.end() - i)
            i = m.end()
            continue

        # число
        if ch.isdigit():
            m = NUM_RE.match(src, i)
            val = m.group(0)
            num = float(val) if "." in val else int(val)
            tokens.append((TT_NUMBER, num, line, col))
            col += (m.end() - i)
            i = m.end()
            continue

        # идентификатор / ключевое слово
        if ch.isalpha() or ch == "_":
            m = IDENT_RE.match(src, i)
            word = m.group(0)
            if word in KEYWORDS and "." not in word:
                tokens.append((KEYWORDS[word], word, line, col))
            else:
                tokens.append((TT_IDENT, word, line, col))
            col += (m.end() - i)
            i = m.end()
            continue

        # операторы
        matched = False
        for op in OPERATORS:
            if src.startswith(op, i):
                tokens.append((TT_OP, op, line, col))
                i += len(op)
                col += len(op)
                matched = True
                break
        if matched:
            continue

        # скобки и разделители
        if ch == "(":
            tokens.append((TT_LPAREN, ch, line, col)); i += 1; col += 1; continue
        if ch == ")":
            tokens.append((TT_RPAREN, ch, line, col)); i += 1; col += 1; continue
        if ch == "{":
            tokens.append((TT_LBRACE, ch, line, col)); i += 1; col += 1; continue
        if ch == "}":
            tokens.append((TT_RBRACE, ch, line, col)); i += 1; col += 1; continue
        if ch == ";":
            tokens.append((TT_SEMI, ch, line, col)); i += 1; col += 1; continue
        if ch == ",":
            tokens.append((TT_COMMA, ch, line, col)); i += 1; col += 1; continue

        raise LexerError(f"Неожиданный символ {ch!r}", line, col)

    tokens.append((TT_EOF, None, line, col))
    return tokens