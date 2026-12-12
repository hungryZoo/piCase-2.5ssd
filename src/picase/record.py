"""형상 구성 기록 (Fusion 스크립트 생성용)

기본 도형 도우미(common.box 등)와 fuse, cut 이 반환하는 build123d 형상에
"어떤 도형을 어떤 순서로 합치고 깎았는지"를 _rec 속성으로 함께 붙여 둠. build123d 형상 자체는 바꾸지 않음.

기록 단위 (Node)
  box : 축에 나란한 상자. x, y, z 범위
  ext : 단면을 한 축 방향으로 돌출한 도형. axis (돌출 축), a (축 방향 범위), prof (단면), d1 (원뿔의 끝 지름)
        단면 좌표 (u, v) 는 axis 가 z 이면 (x, y), y 이면 (x, z), x 이면 (y, z)
        prof: ("circle", cu, cv, d) | ("poly", ((u, v), ...)) | ("hex", cu, cv, 맞변 거리, 첫 꼭짓점 각도)
  fuse: kids 의 합집합
  cut : kids[0] 에서 kids[1:] 를 뺀 것
label 은 도형을 만들 때 feat() 로 지정한 피처 이름 (Fusion 타임라인의 묶음 이름).
"""
from contextlib import contextmanager

_LABELS = ["형상"]


@contextmanager
def feat(name):
    """이 블록 안에서 만드는 기본 도형의 피처 이름"""
    _LABELS.append(name)
    try:
        yield
    finally:
        _LABELS.pop()


class Node:
    __slots__ = ("kind", "label", "data", "kids")

    def __init__(self, kind, label=None, data=None, kids=()):
        self.kind = kind
        self.label = label
        self.data = data or {}
        self.kids = tuple(kids)


def node_of(obj):
    return getattr(obj, "_rec", None)


def prim(obj, kind, **data):
    """기본 도형 기록"""
    obj._rec = Node(kind, _LABELS[-1], data)
    return obj


def op(result, kind, parts):
    """합집합, 차집합 기록. parts 가 하나뿐이면 result 는 그 형상 그대로라 기록을 덮어쓰지 않음"""
    if len(parts) < 2 or result is parts[0]:
        return result
    nodes = [node_of(p) for p in parts]
    if all(n is not None for n in nodes):
        result._rec = Node(kind, None, None, nodes)
    return result


# place() 의 회전 (z 축 둘레 0, 180, -90, 90 도) 을 좌표 치환으로 표현: (x 와 y 교환 여부, x 부호, y 부호)
_TURN = {"+y": (False, 1, 1), "-y": (False, -1, -1), "+x": (True, 1, -1), "-x": (True, -1, 1)}


def _rng(a, b):
    return tuple(sorted((a, b)))


def placed(node, x0, y0, normal):
    """place() 와 같은 배치를 기록에 적용"""
    if node is None:
        return None
    swap, sx, sy = _TURN[normal]
    if node.kind in ("fuse", "cut"):
        return Node(node.kind, None, None, [placed(k, x0, y0, normal) for k in node.kids])
    d = node.data
    if node.kind == "box":
        xs, ys = (d["y"], d["x"]) if swap else (d["x"], d["y"])
        data = dict(x=_rng(sx * xs[0] + x0, sx * xs[1] + x0), y=_rng(sy * ys[0] + y0, sy * ys[1] + y0), z=d["z"])
        return Node("box", node.label, data)
    axis, a, prof = d["axis"], d["a"], d["prof"]
    if axis == "z":  # 단면 (x, y) 를 회전과 이동

        def xy(u, v):
            return (sx * v + x0, sy * u + y0) if swap else (sx * u + x0, sy * v + y0)

        if prof[0] == "circle":
            prof = ("circle", *xy(prof[1], prof[2]), prof[3])
        elif prof[0] == "hex":
            prof = ("hex", *xy(prof[1], prof[2]), prof[3], (prof[4] + 30.0) % 60.0 if swap else prof[4])
        else:
            prof = ("poly", tuple(xy(u, v) for u, v in prof[1]))
        return Node("ext", node.label, dict(axis="z", a=a, prof=prof, d1=d.get("d1")))
    # 수평 축 돌출: 단면의 u 는 x 또는 y, v 는 z. 회전하면 돌출 축과 u 가 가리키는 축이 바뀜
    if axis == "y":  # u = x, 범위 = y
        new_axis, (su, tu), (sa, ta) = ("x", (sy, y0), (sx, x0)) if swap else ("y", (sx, x0), (sy, y0))
    else:  # axis x: u = y, 범위 = x
        new_axis, (su, tu), (sa, ta) = ("y", (sx, x0), (sy, y0)) if swap else ("x", (sy, y0), (sx, x0))
    if prof[0] == "circle":
        prof = ("circle", su * prof[1] + tu, prof[2], prof[3])
    elif prof[0] == "hex":
        prof = ("hex", su * prof[1] + tu, prof[2], prof[3], prof[4])
    else:
        prof = ("poly", tuple((su * u + tu, v) for u, v in prof[1]))
    return Node("ext", node.label, dict(axis=new_axis, a=_rng(sa * a[0] + ta, sa * a[1] + ta), prof=prof, d1=None))


def flatten(node):
    """중첩된 fuse 를 한 단계로 펼친 자식 목록"""
    out = []
    for k in node.kids:
        out += flatten(k) if k.kind == "fuse" else [k]
    return out


def count(node):
    """기본 도형 수"""
    return 1 if node.kind in ("box", "ext") else sum(count(k) for k in node.kids)
