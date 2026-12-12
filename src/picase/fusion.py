"""Fusion 스크립트용 단계 목록 생성

record.Node 트리(기본 도형의 합집합과 차집합)를 Fusion 타임라인에 올릴 단계 목록으로 변환.
  - 같은 피처 이름, 같은 연산, 같은 돌출 축과 범위의 도형을 스케치 1개와 돌출 1개로 묶음
  - 상자는 세 축 어느 쪽으로도 돌출할 수 있으므로, 같은 피처의 다른 도형과 가장 많이 묶이는 축을 고름
  - 합집합 안의 차집합(예: 통풍구를 뚫은 베젤)은 별도 바디로 만든 뒤 결합
  - 단계마다 build123d 로 같은 연산을 재생. 재생은 단계 목록에 적은 좌표만으로 형상을 다시 만들므로
    원래 형상과 같은지 비교하면 단계 목록이 맞는지 확인됨. 단계 후 부피는 Fusion 실행 결과와 대조하는 기준값
단면 좌표 (u, v): 돌출 축이 z 이면 (x, y), y 이면 (x, z), x 이면 (y, z)
"""
import math

from build123d import Align, Circle, Cone, Plane, Polygon, Pos, extrude

from .param import expr
from .record import flatten

TOL = 1e-6
# 돌출 축별 기준 좌표계 (단면 u, v 와 돌출 방향). 축 y 는 오른손 좌표계가 되도록 v 를 뒤집어 그림
PLANES = dict(
    z=(Plane.XY, 1.0),
    y=(Plane(origin=(0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0)), -1.0),
    x=(Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)), 1.0),
)
AXIS_ORDER = dict(z=0, y=1, x=2)


def val(x):
    """값과 Fusion 수식 (e: 그대로, n: 부호를 바꾼 것). 매개변수와 무관하면 값만"""
    d = dict(v=round(float(x), 9))
    e = expr(x)
    if e:
        d["e"], d["n"] = e, expr(-x)
    return d


def _key(x):
    return (round(float(x), 6), expr(x))


# ------------------------------------------------------------ 도형 → 돌출 방법
def options(node):
    """도형 하나를 돌출로 만드는 방법 [(축, (a0, a1), 단면)]. 상자는 세 축 모두 가능"""
    d = node.data
    if node.kind == "box":
        x, y, z = d["x"], d["y"], d["z"]
        return [("z", z, ("rect", x, y)), ("y", y, ("rect", x, z)), ("x", x, ("rect", y, z))]
    return [(d["axis"], d["a"], d["prof"])]


def taper_of(node, a):
    """원뿔의 테이퍼 각 (도). 돌출 방향으로 넓어지면 양수"""
    d1 = node.data.get("d1") if node.kind == "ext" else None
    if d1 is None:
        return 0.0
    return round(math.degrees(math.atan((float(d1) - float(node.data["prof"][3])) / 2.0 / (float(a[1]) - float(a[0])))), 9)


def group_run(nodes):
    """같은 연산으로 이어지는 도형 목록을 (피처 이름, 축, 범위, 테이퍼) 별 묶음으로 나눔. 묶음 순서는 처음 나온 순서"""
    out = []
    labels = list(dict.fromkeys(n.label for n in nodes))
    for label in labels:
        items = [n for n in nodes if n.label == label]
        groups = {}  # key → dict
        boxes = []
        for n in items:
            if n.kind == "box":
                boxes.append(n)
                continue
            axis, a, prof = options(n)[0]
            k = (axis, _key(a[0]), _key(a[1]), taper_of(n, a))
            groups.setdefault(k, dict(label=label, axis=axis, a=a, taper=k[3], profs=[])).get("profs").append(prof)
        while boxes:  # 가장 많은 상자가 함께 묶이는 (축, 범위) 부터 배정. 동률이면 이미 있는 묶음, 그다음 z, y, x 순
            cand = {}
            for b in boxes:
                for axis, a, prof in options(b):
                    cand.setdefault((axis, _key(a[0]), _key(a[1]), 0.0), []).append((b, a, prof))
            best = max(cand, key=lambda k: (len(cand[k]), k in groups, -AXIS_ORDER[k[0]]))
            for b, a, prof in cand[best]:
                groups.setdefault(best, dict(label=label, axis=best[0], a=a, taper=0.0, profs=[])).get("profs").append(prof)
            taken = {id(b) for b, _, _ in cand[best]}
            boxes = [b for b in boxes if id(b) not in taken]
        out += list(groups.values())
    return out


# ------------------------------------------------------------ 단면과 솔리드 (재생용)
def outline(prof):
    """단면의 꼭짓점 (원은 None)"""
    if prof[0] == "rect":
        (u0, u1), (v0, v1) = prof[1], prof[2]
        return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if prof[0] == "poly":
        return list(prof[1])
    if prof[0] == "hex":
        cu, cv, flat, rot = prof[1:]
        r = float(flat) / math.sqrt(3)
        return [(float(cu) + r * math.cos(math.radians(rot + 60 * k)), float(cv) + r * math.sin(math.radians(rot + 60 * k))) for k in range(6)]
    return None


def bbox(prof):
    if prof[0] == "circle":
        cu, cv, r = float(prof[1]), float(prof[2]), float(prof[3]) / 2
        return cu - r, cu + r, cv - r, cv + r
    pts = outline(prof)
    us, vs = [float(p[0]) for p in pts], [float(p[1]) for p in pts]
    return min(us), max(us), min(vs), max(vs)


def _ccw(pts):
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if a > 0 else pts[::-1]


def face(prof, sv=1.0):
    """단면의 2차원 면. sv: v 부호 (축 y 의 기준 좌표계는 v 를 뒤집음)"""
    if prof[0] == "circle":
        return Pos(float(prof[1]), sv * float(prof[2])) * Circle(float(prof[3]) / 2)
    return Polygon(*_ccw([(float(u), sv * float(v)) for u, v in outline(prof)]), align=None)


def solid(axis, a, prof, taper=0.0):
    """단계 목록의 값만으로 만든 돌출 솔리드"""
    plane, sv = PLANES[axis]
    a0, a1 = float(a[0]), float(a[1])
    if taper:  # 원뿔 (z 축 전용). 시작 지름은 단면의 원, 끝 지름은 테이퍼 각으로 정해짐
        r0 = float(prof[3]) / 2
        r1 = r0 + (a1 - a0) * math.tan(math.radians(taper))
        return Pos(float(prof[1]), float(prof[2]), a0) * Cone(r0, r1, a1 - a0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return plane.location * (Pos(0, 0, a0) * extrude(face(prof, sv), a1 - a0))


def sketch_info(profs):
    """한 스케치에 그릴 단면들의 합친 넓이와, 단면 사이에 갇힌 빈 영역(선택하면 안 되는 프로파일)의 수"""
    boxes = [bbox(p) for p in profs]
    apart = True
    for i in range(len(boxes)):
        for j in range(i):
            a, b = boxes[i], boxes[j]
            if a[0] <= b[1] + TOL and b[0] <= a[1] + TOL and a[2] <= b[3] + TOL and b[2] <= a[3] + TOL:
                apart = False
    faces = [face(p) for p in profs]
    if apart:
        return sum(f.area for f in faces), 0
    u = faces[0]
    for f in faces[1:]:
        u = u + f
    return sum(f.area for f in u.faces()), sum(len(f.inner_wires()) for f in u.faces())


def split_no_holes(profs):
    """단면 사이에 빈 영역이 갇히지 않도록 스케치를 나눔 (예: 우물 정자 모양으로 교차하는 리브)"""
    bins = []
    for p in profs:
        for b in bins:
            if sketch_info(b + [p])[1] == 0:
                b.append(p)
                break
        else:
            bins.append([p])
    return bins


# ------------------------------------------------------------ 단면 직렬화
def prof_json(prof):
    if prof[0] == "rect":
        (u0, u1), (v0, v1) = prof[1], prof[2]
        return dict(k="rect", u=val(u0), v=val(v0), w=val(u1 - u0), h=val(v1 - v0))
    if prof[0] == "circle":
        return dict(k="circle", c=[val(prof[1]), val(prof[2])], d=val(prof[3]))
    if prof[0] == "hex":
        return dict(k="hex", c=[val(prof[1]), val(prof[2])], f=val(prof[3]), rot=prof[4])
    return dict(k="poly", p=[[val(u), val(v)] for u, v in prof[1]])


# ------------------------------------------------------------ 단계 목록
class Plan:
    """부품 하나의 단계 목록과 재생 결과"""

    def __init__(self):
        self.steps = []
        self.names = set()
        self.notes = []

    def name(self, label):
        n, i = label, 2
        while n in self.names:
            n, i = f"{label} {i}", i + 1
        self.names.add(n)
        return n

    def first_label(self, node):
        while node.kind in ("fuse", "cut"):
            node = node.kids[0]
        return node.label

    def extrude(self, shape, g, op, body, profs=None):
        """묶음 g 를 shape 에 적용하고 단계를 추가. 단면 사이에 빈 영역이 갇히면 스케치를 나눔"""
        profs = g["profs"] if profs is None else profs
        for part in split_no_holes(profs) if len(profs) > 1 else [profs]:
            for p in part:
                s = solid(g["axis"], g["a"], p, g["taper"])
                shape = s if shape is None else (shape - s if op == "cut" else shape + s)
            area, holes = sketch_info(part)
            assert holes == 0, (g["label"], holes)
            a0, a1 = g["a"]
            self.steps.append(dict(
                t="ext", op=op, body=body, label=g["label"], axis=g["axis"], a0=val(a0), a1=val(a1), len=val(a1 - a0), taper=g["taper"],
                prof=[prof_json(p) for p in part], area=round(area, 6), vol=round(shape.volume, 4), solids=len(shape.solids()),
            ))
        return shape

    def build(self, node, body):
        """node 를 body 라는 바디로 만드는 단계를 추가하고 재생 결과를 반환"""
        if node.kind in ("box", "ext"):
            return self.extrude(None, group_run([node])[0], "new", body)
        if node.kind == "fuse":
            kids = flatten(node)
            shape = self.build(kids[0], body)
            pending = [("g", g) for g in group_run([k for k in kids[1:] if k.kind in ("box", "ext")])]
            pending += [("c", k) for k in kids[1:] if k.kind not in ("box", "ext")]
            subs = {}
            while pending:
                rest, moved = [], False
                for kind, item in pending:
                    if kind == "g":  # 지금 바디에 닿는 단면만 결합하고, 닿지 않는 단면은 뒤로 미룸
                        ok = [p for p in item["profs"] if len((shape + solid(item["axis"], item["a"], p, item["taper"])).solids()) == 1]
                        bad = [p for p in item["profs"] if not any(p is q for q in ok)]
                        if ok:
                            shape, moved = self.extrude(shape, item, "join", body, ok), True
                        if bad:
                            rest.append(("g", dict(item, profs=bad)))
                    else:  # 차집합이 들어 있는 덩어리: 별도 바디로 만든 뒤 결합
                        if id(item) not in subs:
                            sub = Plan()
                            sub.names = self.names
                            tool = self.name(self.first_label(item))
                            subs[id(item)] = (sub, tool, sub.build(item, tool))
                        sub, tool, ts = subs[id(item)]
                        if len((shape + ts).solids()) == 1:
                            shape, moved = shape + ts, True
                            self.steps += sub.steps
                            self.notes += sub.notes
                            self.steps.append(dict(t="combine", op="join", body=body, tool=tool, label=self.first_label(item),
                                                   vol=round(shape.volume, 4), solids=len(shape.solids())))
                        else:
                            rest.append((kind, item))
                assert moved, ("바디에 닿지 않는 도형", [(k, i.get("label") if k == "g" else self.first_label(i)) for k, i in rest])
                pending = rest
            return shape
        # cut
        shape = self.build(node.kids[0], body)
        tools = node.kids[1:]
        for g in group_run([k for k in tools if k.kind in ("box", "ext")]):
            keep = [p for p in g["profs"] if (shape & solid(g["axis"], g["a"], p, g["taper"])).volume > 1e-6]
            if len(keep) < len(g["profs"]):  # 바디에 닿지 않는 제거 단면 (Fusion 에서는 대상이 없으면 오류)
                self.notes.append(f"{body}: '{g['label']}' 제거 단면 {len(g['profs']) - len(keep)}개는 바디에 닿지 않아 제외")
            if keep:
                shape = self.extrude(shape, g, "cut", body, keep)
        for k in tools:
            if k.kind not in ("box", "ext"):
                tool = self.name(self.first_label(k))
                sub = Plan()
                sub.names = self.names
                ts = sub.build(k, tool)
                shape = shape - ts
                self.steps += sub.steps
                self.steps.append(dict(t="combine", op="cut", body=body, tool=tool, label=self.first_label(k), vol=round(shape.volume, 4), solids=len(shape.solids())))
        return shape
