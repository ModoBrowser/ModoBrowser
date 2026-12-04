"""Calculadora e conversões da barra de comandos (sem rede, sem eval).

Exemplos: "15% de 230" -> 34,5 · "(3+4)*2" -> 14 · "10 km em mi" -> 6,21 mi
· "100 f em c" -> 37,78 °C. Retorna None quando o texto não é uma conta.
"""

import ast
import math
import operator
import re

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_FUNCS = {"raiz": math.sqrt, "sqrt": math.sqrt}

# fator para a unidade-base de cada grandeza
_UNITS = {
    "km": ("comp", 1000), "m": ("comp", 1), "cm": ("comp", 0.01), "mm": ("comp", 0.001),
    "mi": ("comp", 1609.344), "milha": ("comp", 1609.344), "milhas": ("comp", 1609.344),
    "ft": ("comp", 0.3048), "pe": ("comp", 0.3048), "pes": ("comp", 0.3048),
    "in": ("comp", 0.0254), "pol": ("comp", 0.0254), "polegada": ("comp", 0.0254), "polegadas": ("comp", 0.0254),
    "kg": ("massa", 1), "g": ("massa", 0.001), "lb": ("massa", 0.45359237), "libra": ("massa", 0.45359237),
    "libras": ("massa", 0.45359237), "oz": ("massa", 0.028349523125),
    "l": ("vol", 1), "ml": ("vol", 0.001), "gal": ("vol", 3.785411784),
    "kmh": ("vel", 1 / 3.6), "km/h": ("vel", 1 / 3.6), "mph": ("vel", 0.44704), "m/s": ("vel", 1),
}
_TEMP = {"c": "°C", "°c": "°C", "f": "°F", "°f": "°F", "k": "K"}


def _fmt(x: float) -> str:
    if abs(x - round(x)) < 1e-9 and abs(x) < 1e15:
        return f"{int(round(x)):,}".replace(",", ".")
    text = f"{x:,.4f}".rstrip("0").rstrip(".")
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("potência grande demais")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and len(node.args) == 1:
        return _FUNCS[node.func.id](_eval(node.args[0]))
    raise ValueError("expressão não suportada")


def _number(text: str) -> str:
    """'1.234,5' -> '1234.5' ; '2,5' -> '2.5' ; '10' -> '10'."""
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    return text


def _convert(text: str) -> str | None:
    m = re.fullmatch(r"\s*(-?[\d.,]+)\s*([a-z°/]+)\s+(?:em|para|to|in)\s+([a-z°/]+)\s*", text)
    if not m:
        return None
    value = float(_number(m.group(1)))
    a, b = m.group(2), m.group(3)
    if a in _TEMP and b in _TEMP:
        ta, tb = _TEMP[a], _TEMP[b]
        c = value if ta == "°C" else (value - 32) * 5 / 9 if ta == "°F" else value - 273.15
        out = c if tb == "°C" else c * 9 / 5 + 32 if tb == "°F" else c + 273.15
        return f"{_fmt(out)} {tb}"
    if a in _UNITS and b in _UNITS and _UNITS[a][0] == _UNITS[b][0]:
        out = value * _UNITS[a][1] / _UNITS[b][1]
        return f"{_fmt(out)} {b}"
    return None


def evaluate(text: str) -> str | None:
    t = text.strip().lower().lstrip("=").strip()
    if not t or len(t) > 120:
        return None
    try:
        converted = _convert(t)
        if converted:
            return converted
        t = re.sub(r"(\d)\s*[x×]\s*(?=\d)", r"\1*", t)  # 5x3 -> 5*3
        m = re.fullmatch(r"(-?[\d.,]+)\s*%\s*(?:de|of)\s*(-?[\d.,]+)", t)
        if m:
            return _fmt(float(_number(m.group(1))) * float(_number(m.group(2))) / 100)
        if not re.search(r"\d", t) or not re.fullmatch(r"[\d\s.,+\-*/^()%a-z]*", t):
            return None
        if not re.search(r"[+\-*/^%(]", t) and "raiz" not in t and "sqrt" not in t:
            return None  # só um número não é conta
        expr = re.sub(r"(\d)[.](\d{3})(?!\d)", r"\1\2", t) if "," in t else t
        expr = expr.replace(",", ".").replace("^", "**")
        expr = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", expr)
        result = _eval(ast.parse(expr, mode="eval"))
        if math.isnan(result) or math.isinf(result):
            return None
        return _fmt(result)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError):
        return None
