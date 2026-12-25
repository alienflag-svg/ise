# engine/builtins.py
from .errors import RuntimeError_


class BuiltinRegistry:
    def __init__(self):
        self.funcs = {}   # name -> callable(interp, params_dict) -> value

    def register(self, name):
        def deco(fn):
            self.funcs[name] = fn
            return fn
        return deco

    def get(self, name):
        return self.funcs.get(name)

    def exists(self, name):
        return name in self.funcs


BUILTINS = BuiltinRegistry()


@BUILTINS.register("_DICE")
def _dice(interp, params):
    import random
    sides = params.get("sides", params.get("0", 6))  # позиционный или именованный
    if not isinstance(sides, (int, float)):
        raise RuntimeError_("_DICE: sides должен быть числом")
    return random.randint(1, int(sides))


@BUILTINS.register("_RANDOM")
def _random(interp, params):
    import random
    lo = params.get("from", 0)
    hi = params.get("to", 100)
    return random.randint(int(lo), int(hi))


@BUILTINS.register("_LEN")
def _len(interp, params):
    v = params.get("value")
    if isinstance(v, str):
        return len(v)
    return 0


@BUILTINS.register("_PRINT")
def _print(interp, params):
    text = params.get("text", "")
    interp.display.print(str(text))
    return None