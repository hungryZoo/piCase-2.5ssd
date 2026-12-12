"""치수에 매개변수 수식을 함께 싣는 숫자형 (Fusion 스크립트 생성용)

P 는 float 의 하위 형. 값은 보통 float 와 똑같이 계산되고, 그 값을 만든
"이름 붙은 길이 매개변수의 1차식 + 상수"를 함께 보관.
  P ± P, P ± 숫자, P × 숫자, P ÷ 숫자  → P (1차식 유지)
  P × P, 숫자 ÷ P, 거듭제곱, math 함수 → 보통 float (수식 없음. P 끼리의 곱과 나눗셈은 DROPPED 에 위치 기록)
형상 계산(build123d) 결과는 P 를 쓰기 전과 같음.

환경 변수 PICASE_PARAMS 에 {"이름": 값} JSON 을 주면 param 의 기본값을 바꿔서 빌드 (Fusion 매개변수 변경 결과와 비교하는 용도).
"""
import json
import os
import sys

REGISTRY = {}  # 이름 → dict(value, expr, comment). 정의 순서 유지 (뒤의 수식은 앞의 이름만 참조)
DROPPED = []  # 수식이 사라진 연산 (연산, 파일, 줄)
OVERRIDE = json.loads(os.environ.get("PICASE_PARAMS") or "{}")
EPS = 1e-12


def _lin(x):
    if isinstance(x, P):
        return x.terms, x.const
    return {}, float(x)


def _mk(value, terms, const):
    terms = {n: c for n, c in terms.items() if abs(c) > EPS}
    if not terms:
        return value
    return P(value, terms, const)


def _drop(op):
    f = sys._getframe(2)
    DROPPED.append((op, os.path.basename(f.f_code.co_filename), f.f_lineno))


class P(float):
    __slots__ = ("terms", "const")

    def __new__(cls, value, terms=None, const=0.0):
        self = super().__new__(cls, value)
        self.terms = dict(terms or {})
        self.const = const
        return self

    def __reduce__(self):
        return (P, (float(self), self.terms, self.const))

    def _add(self, o, sign, value):
        t, c = _lin(o)
        terms = dict(self.terms)
        for n, k in t.items():
            terms[n] = terms.get(n, 0.0) + sign * k
        return _mk(value, terms, self.const + sign * c)

    def _scale(self, k, value):
        return _mk(value, {n: c * k for n, c in self.terms.items()}, self.const * k)

    def __add__(self, o):
        v = float.__add__(self, o)
        return v if v is NotImplemented else self._add(o, 1.0, v)

    __radd__ = __add__

    def __sub__(self, o):
        v = float.__sub__(self, o)
        return v if v is NotImplemented else self._add(o, -1.0, v)

    def __rsub__(self, o):
        v = float.__rsub__(self, o)
        return v if v is NotImplemented else (-self)._add(o, 1.0, v)

    def __neg__(self):
        return self._scale(-1.0, float.__neg__(self))

    def __pos__(self):
        return self

    def __abs__(self):
        return self if float(self) >= 0 else -self

    def __mul__(self, o):
        v = float.__mul__(self, o)
        if v is NotImplemented:
            return v
        if isinstance(o, P):
            _drop("P * P")
            return v
        return self._scale(float(o), v)

    __rmul__ = __mul__

    def __truediv__(self, o):
        v = float.__truediv__(self, o)
        if v is NotImplemented:
            return v
        if isinstance(o, P):
            _drop("P / P")
            return v
        return self._scale(1.0 / float(o), v)

    def __rtruediv__(self, o):
        v = float.__rtruediv__(self, o)
        if v is not NotImplemented:
            _drop("x / P")
        return v


def param(name, value, comment=""):
    """값을 직접 정하는 매개변수"""
    assert name not in REGISTRY, name
    value = float(OVERRIDE.get(name, value))
    REGISTRY[name] = dict(value=value, expr=None, comment=comment)
    return P(value, {name: 1.0})


def derived(name, x, comment=""):
    """다른 매개변수의 수식으로 정해지는 매개변수 (기준 높이, 기준 면 위치처럼 여러 곳에서 쓰는 값에 이름을 붙임)"""
    assert name not in REGISTRY, name
    REGISTRY[name] = dict(value=float(x), expr=expr(x), comment=comment)
    return P(float(x), {name: 1.0})


def _num(v):
    return f"{v:.10g}"


def expr(x):
    """Fusion 수식 문자열. 매개변수와 무관한 값이면 None"""
    if not isinstance(x, P):
        return None
    out = ""
    for n, c in sorted(x.terms.items(), key=lambda t: t[1] < 0):  # 양수 항을 앞에
        s = n if abs(abs(c) - 1.0) < 1e-12 else f"{_num(abs(c))} * {n}"
        if not out:
            out = ("-" if c < 0 else "") + s
        else:
            out += (" - " if c < 0 else " + ") + s
    if abs(x.const) > 5e-10:
        out += (" - " if x.const < 0 else " + ") + _num(abs(x.const)) + " mm"
    return out
