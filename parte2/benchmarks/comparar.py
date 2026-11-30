"""Comparação de resultados tabulares (listas de linhas) entre engines, tolerante a ordem e a erro numérico."""
from decimal import Decimal


def _num(v):
    return isinstance(v, (int, float, Decimal)) and not isinstance(v, bool)


def _norm(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return str(v)


def iguais(a, b, tol=1e-3):
    """True se as duas listas de linhas têm as mesmas linhas (qualquer ordem); números com tolerância relativa."""
    a = [tuple(_norm(v) for v in l) for l in a]
    b = [tuple(_norm(v) for v in l) for l in b]
    if len(a) != len(b):
        return False
    # chave de alinhamento: colunas textuais + colunas numéricas inteiras (identificadores como `ano`)
    def chave(l):
        return tuple(("" if v is None else v) if not isinstance(v, float) else (round(v) if float(v).is_integer() else None)
                     for v in l)
    a.sort(key=lambda l: tuple(str(x) for x in chave(l)))
    b.sort(key=lambda l: tuple(str(x) for x in chave(l)))
    for ra, rb in zip(a, b):
        for x, y in zip(ra, rb):
            if isinstance(x, float) and isinstance(y, float):
                if abs(x - y) > tol * max(1.0, abs(y)):
                    return False
            elif x != y:
                return False
    return True
