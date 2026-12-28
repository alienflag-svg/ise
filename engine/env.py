from collections import ChainMap


class Env:
    """
    Пространство имён.
    Слои (от внутреннего к внешнему):
      - locals   : $.name  (только в пределах главы)
      - service  : $_name  (_from, _next, _current)
      - globals  : $name
    """

    def __init__(self):
        self.globals = {}
        self.service = {
            "_from": None,
            "_prev": None,
            "_next": None,
            "_current": None,
            "_is_final": False,
            "_content": "",
            "_use_common_template": True,
            "_turns": [],
        }
        self.locals = {}

    # --- lifecycle ---
    def enter_chapter(self, params=None):
        """
        Сброс locals и установка параметров главы.
        Параметры хранятся как локальные переменные с точкой: ".turn".
        """
        self.locals = {}
        if params:
            for k, v in params.items():
                # имя параметра без точки → ключ без точки
                
                self.locals[k] = v
                

    def leave_chapter(self):
        self.locals = {}

    # --- access ---
    def get(self, kind, name):
        """kind: 'global' | 'service' | 'local'"""
        if kind == "global":
            return self.globals.get(name)
        if kind == "service":
            return self.service.get(name)
        if kind == "local":
            return self.locals.get(name)
        raise ValueError(kind)

    def set(self, kind, name, value):
        
        if kind == "global":
            self.globals[name] = value
        elif kind == "service":
            if name not in self.service:
                raise RuntimeError(f"Нельзя создавать служебную переменную $_{name}")
            self.service[name] = value
        elif kind == "local":
            self.locals[name] = value
        else:
            raise ValueError(kind)

    def exists(self, kind, name):
        if kind == "global":
            return name in self.globals
        if kind == "service":
            return name in self.service
        return name in self.locals

    def chain(self):
        """ChainMap для удобного поиска (local -> service -> global)."""
        return ChainMap(self.locals, self.service, self.globals)