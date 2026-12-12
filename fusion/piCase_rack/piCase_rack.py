"""piCase 서버랙형 케이스를 Fusion 타임라인으로 생성

실행: Fusion 의 유틸리티 > 애드인 > 스크립트 및 애드인 (Shift+S) 에서 이 폴더를 추가하고 실행.
같은 폴더의 features.json (scripts/07_fusion_export.py 가 만든 단계 목록) 을 읽어 새 문서에
사용자 매개변수, 구성요소, 스케치, 돌출, 결합 피처를 순서대로 만들고 피처 이름별로 타임라인을 묶음.

스케치 치수
  - 사각형: 한 꼭짓점의 원점 기준 위치 2개, 가로와 세로 길이
  - 원: 중심의 원점 기준 위치 2개, 지름
  - 다각형: 꼭짓점마다 원점 기준 위치 2개
  - 육각형(통풍구): 정다각형 구속, 가로 또는 세로 변 1개, 맞변 거리 1개, 중심의 원점 기준 위치 2개.
    스케치 하나에서 육각형 구속에 걸린 시간이 한도를 넘으면 나머지는 고정 선으로 그림
  매개변수와 연결된 치수는 수식으로, 나머지는 숫자로 들어감.
  좌표가 0 인 점은 치수 대신 원점과 정렬 구속. Fusion 은 스케치에서 처음 치수를 넣은 점과 좌표값이 같은
  원점 기준 치수를 과도 구속으로 거부하므로, 그런 좌표는 그 점과 나란히 놓는 구속으로 대신함.

같은 폴더에 dev.json 이 있으면 개발용 확인 모드: 결과 보고서, 부품별 STEP, f3d 를 지정한 폴더에 저장.
"""
import json
import math
import os
import time
import traceback

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.realpath(__file__))
MM = 0.1  # mm → cm (Fusion API 내부 길이 단위)
OPS = dict(
    new=adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    join=adsk.fusion.FeatureOperations.JoinFeatureOperation,
    cut=adsk.fusion.FeatureOperations.CutFeatureOperation,
)
HORIZ = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
VERT = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
POSITIVE = adsk.fusion.ExtentDirections.PositiveExtentDirection
HEX_BUDGET = 40.0  # 스케치 하나에서 육각형을 다각형 구속으로 그리는 데 쓰는 시간 한도 (s). 넘으면 나머지는 고정 선
LOG = None  # 개발용 확인 모드에서 진행 기록을 남길 파일


def log(msg):
    if LOG:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def last_line():
    return traceback.format_exc(limit=1).strip().splitlines()[-1]


def vi(text):
    return adsk.core.ValueInput.createByString(text)


def mm(v):
    return f"{v:.9g} mm"


def sval(x, neg=False):
    """단계 목록의 값 → Fusion 수식 문자열 (매개변수 수식이 없으면 숫자). neg: 부호를 바꾼 값"""
    if neg:
        return x.get("n") or mm(-x["v"])
    return x.get("e") or mm(x["v"])


def p3(x, y, z=0.0):
    return adsk.core.Point3D.create(x, y, z)


# ================================================================ 방향 확인
def calibrate(app):
    """원점 평면별 돌출 방향(스케치 법선이 축의 +방향인지)과 테이퍼 각의 부호를 임시 문서에서 실제로 돌출해 확인"""
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    cal = {}
    try:
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        root = design.rootComponent
        ext = root.features.extrudeFeatures
        for axis, plane, idx in (("z", root.xYConstructionPlane, 2), ("y", root.xZConstructionPlane, 1), ("x", root.yZConstructionPlane, 0)):
            sk = root.sketches.add(plane)
            sk.sketchCurves.sketchCircles.addByCenterRadius(p3(0, 0), 0.5)
            inp = ext.createInput(sk.profiles.item(0), OPS["new"])
            inp.startExtent = adsk.fusion.OffsetStartDefinition.create(vi("10 mm"))
            inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(vi("20 mm")), POSITIVE)
            bb = ext.add(inp).bodies.item(0).boundingBox
            lo = (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z)[idx]
            cal[axis] = 1 if lo > 0 else -1
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.sketchCurves.sketchCircles.addByCenterRadius(p3(10, 10), 0.5)
        inp = ext.createInput(sk.profiles.item(0), OPS["new"])
        inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(vi("10 mm")), POSITIVE, vi("10 deg"))
        vol = ext.add(inp).bodies.item(0).volume
        cal["taper"] = 1 if vol > math.pi * 0.25 * 1.0 else -1  # 양수 각이 넓어지는 쪽이면 +1
        if LOG:
            try:
                cal["probe"] = probe(root)
            except Exception:
                cal["probe"] = traceback.format_exc()
    finally:
        doc.close(False)
    return cal


# ================================================================ 스케치
class Sketcher:
    """단면을 스케치에 그리고 치수와 구속을 붙임. 단면 좌표 (u, v) 는 돌출 축이 z 이면 (x, y), y 이면 (x, z), x 이면 (y, z)"""

    def __init__(self, comp, axis, notes):
        plane = dict(z=comp.xYConstructionPlane, y=comp.xZConstructionPlane, x=comp.yZConstructionPlane)[axis]
        self.axis = axis
        self.notes = notes
        self.sk = comp.sketches.add(plane)
        self.sk.isComputeDeferred = True
        self.lines = self.sk.sketchCurves.sketchLines
        self.dims = self.sk.sketchDimensions
        self.gc = self.sk.geometricConstraints
        self.org = self.sk.originPoint
        o, pu, pv = self.pt(0, 0), self.pt(10, 0), self.pt(0, 10)
        self.u_horiz = abs(pu.x - o.x) > abs(pu.y - o.y)  # u 가 스케치의 가로 방향인지
        self.u_angle = math.atan2(pu.y - o.y, pu.x - o.x)
        self.hand = 1.0 if (pu.x - o.x) * (pv.y - o.y) - (pu.y - o.y) * (pv.x - o.x) > 0 else -1.0
        self.hex_time = 0.0  # 이 스케치에서 육각형 다각형 구속에 쓴 시간
        self.n_hex = 0
        self.n_dim = 0
        self.n_expr = 0
        self.retry = []  # 계산을 미룬 동안 실패한 구속과 치수 (만드는 함수, 설명, 수식, 값, 대체 구속)
        self.first = None  # 원점 기준 위치 치수를 처음 넣은 점과 그 좌표
        self.n_align = 0  # 원점 기준 치수 대신 첫 점과 나란히 놓는 구속을 넣은 수
        self.skipped = []  # 계산을 켠 뒤에도 실패해서 뺀 구속과 치수
        self.final = False

    def pt(self, u, v):
        """단면 좌표 (mm) → 스케치 좌표"""
        x, y, z = dict(z=(u, v, 0.0), y=(u, 0.0, v), x=(0.0, u, v))[self.axis]
        return self.sk.modelToSketchSpace(p3(x * MM, y * MM, z * MM))

    def expr(self, dim, text, value):
        """치수에 수식을 넣고 값이 그대로인지 확인"""
        self.n_dim += 1
        if not text:
            return
        try:
            dim.parameter.expression = text
            self.n_expr += 1
            if abs(dim.parameter.value / MM - value) > 1e-4:
                self.notes.append(f"치수 수식 값 불일치: {text} = {dim.parameter.value / MM:.5f}, 기준 {value:.5f}")
        except Exception:
            self.notes.append(f"치수 수식 실패: {text}: {last_line()}")

    def add(self, make, what, text=None, value=None, alt=None):
        """구속이나 치수 하나를 추가. 스케치 계산을 미룬 동안 실패하면 계산을 켠 뒤(finish) 다시 시도.
        그때도 실패하면 alt 가 주는 대체 구속을 넣고, 그것도 없으면 생략"""
        try:
            d = make()
        except Exception:
            if not self.final:
                self.retry.append((make, what, text, value, alt))
                return
            msg = last_line()
            other = alt() if alt else None
            if other is not None:
                try:
                    other()
                    self.n_align += 1
                    return
                except Exception:
                    msg = last_line()
            self.skipped.append(f"{what}: {msg}")
            return
        if value is not None:
            self.expr(d, text, value)

    def pos(self, point, cu, cv, what):
        """점의 원점 기준 위치. 좌표가 0 이면 치수 대신 원점과 정렬 구속"""
        zu, zv = abs(cu["v"]) < 1e-7, abs(cv["v"]) < 1e-7
        if zu and zv:
            self.add(lambda: self.gc.addCoincident(point, self.org), f"{what} 원점 일치")
            return
        for c, is_u, zero in ((cu, True, zu), (cv, False, zv)):
            horiz = is_u == self.u_horiz
            if zero:
                fn = self.gc.addVerticalPoints if horiz else self.gc.addHorizontalPoints
                self.add(lambda fn=fn: fn(self.org, point), f"{what} 원점 정렬")
                continue

            def make(horiz=horiz):
                g = point.geometry
                text = p3(g.x / 2, g.y - 0.15) if horiz else p3(g.x - 0.15, g.y / 2)
                return self.dims.addDistanceDimension(self.org, point, HORIZ if horiz else VERT, text)

            def alt(horiz=horiz, c=c, k=0 if is_u else 1):
                # Fusion 은 스케치에서 처음 치수를 넣은 점과 좌표값이 같은 원점 기준 치수를 과도 구속으로 거부함.
                # 두 좌표의 수식이 같으면 그 점과 나란히 놓는 구속으로 대신함 (수식이 다르면 대신하지 않음)
                p0, c0 = self.first[0], self.first[1][k]
                if p0 is point or abs(c0["v"] - c["v"]) > 1e-7 or c0.get("e") != c.get("e"):
                    return None
                fn = self.gc.addVerticalPoints if horiz else self.gc.addHorizontalPoints
                return lambda: fn(p0, point)

            self.add(make, f"{what} 위치 {'u' if is_u else 'v'}={c['v']:.4g}", c.get("e" if c["v"] > 0 else "n"), abs(c["v"]), alt)
        if self.first is None:
            self.first = (point, (cu, cv))

    def length(self, a, b, c, along_u, what):
        """두 점 사이의 한 방향 길이"""
        horiz = along_u == self.u_horiz

        def make():
            ga, gb = a.geometry, b.geometry
            text = p3((ga.x + gb.x) / 2, ga.y - 0.1) if horiz else p3(ga.x - 0.1, (ga.y + gb.y) / 2)
            return self.dims.addDistanceDimension(a, b, HORIZ if horiz else VERT, text)

        self.add(make, f"{what} 길이 {c['v']:.4g}", c.get("e"), c["v"])

    def chain(self, pts):
        """닫힌 꺾은선"""
        out = [self.lines.addByTwoPoints(pts[0], pts[1])]
        for q in pts[2:]:
            out.append(self.lines.addByTwoPoints(out[-1].endSketchPoint, q))
        out.append(self.lines.addByTwoPoints(out[-1].endSketchPoint, out[0].startSketchPoint))
        return out

    def rect(self, p):
        u0, v0, w, h = p["u"]["v"], p["v"]["v"], p["w"]["v"], p["h"]["v"]
        ls = self.chain([self.pt(u0, v0), self.pt(u0 + w, v0), self.pt(u0 + w, v0 + h), self.pt(u0, v0 + h)])
        for line, along_u in zip(ls, (True, False, True, False)):
            fn = self.gc.addHorizontal if along_u == self.u_horiz else self.gc.addVertical
            self.add(lambda fn=fn, line=line: fn(line), "사각형 변 방향")
        self.pos(ls[0].startSketchPoint, p["u"], p["v"], "사각형")
        self.length(ls[0].startSketchPoint, ls[0].endSketchPoint, p["w"], True, "사각형")
        self.length(ls[1].startSketchPoint, ls[1].endSketchPoint, p["h"], False, "사각형")

    def circle(self, p):
        c = self.sk.sketchCurves.sketchCircles.addByCenterRadius(self.pt(p["c"][0]["v"], p["c"][1]["v"]), p["d"]["v"] / 2 * MM)
        self.pos(c.centerSketchPoint, p["c"][0], p["c"][1], "원")

        def make():
            g = c.centerSketchPoint.geometry
            return self.dims.addDiameterDimension(c, p3(g.x + p["d"]["v"] * MM * 0.4, g.y + p["d"]["v"] * MM * 0.4))

        self.add(make, f"원 지름 {p['d']['v']:.4g}", p["d"].get("e"), p["d"]["v"])

    def poly(self, p):
        ls = self.chain([self.pt(u["v"], v["v"]) for u, v in p["p"]])
        for line, (u, v) in zip(ls, p["p"]):
            self.pos(line.startSketchPoint, u, v, "다각형 꼭짓점")

    def hexagon(self, p, polygon=True):
        cu, cv, flat = p["c"][0]["v"], p["c"][1]["v"], p["f"]["v"]
        r = flat / math.sqrt(3)
        ls = None
        if polygon and self.hex_time < HEX_BUDGET:
            t = time.time()
            try:
                got = self.lines.addScribedPolygon(self.pt(cu, cv), 6, self.u_angle + self.hand * math.radians(p["rot"]), r * MM, True)
                ls = [got.item(i) for i in range(got.count)]
                cp = None  # 다각형 구속이 만든 중심점 (위치 치수는 이 점에 넣어야 다각형이 따라옴)
                for i in range(self.gc.count - 1, max(self.gc.count - 6, -1), -1):
                    pc = adsk.fusion.PolygonConstraint.cast(self.gc.item(i))
                    if pc:
                        cp = pc.centerPoint
                        break
                if cp is None:
                    raise RuntimeError("다각형 구속의 중심점을 찾지 못함")
            except Exception:
                self.notes.append("육각형 다각형 구속 실패, 고정 선으로 대체: " + last_line())
                if ls:  # 선은 이미 그려진 경우: 그 선을 고정하고 끝냄
                    for line in ls:
                        line.isFixed = True
                    return
        if ls:
            for line in ls:  # 회전 고정: 가로 또는 세로로 놓인 변 하나
                a, b = line.startSketchPoint.geometry, line.endSketchPoint.geometry
                if abs(a.y - b.y) < 1e-7 or abs(a.x - b.x) < 1e-7:
                    fn = self.gc.addHorizontal if abs(a.y - b.y) < 1e-7 else self.gc.addVertical
                    self.add(lambda fn=fn, line=line: fn(line), "육각형 변 방향")
                    break
            a0, b0 = ls[0].startSketchPoint.geometry, ls[0].endSketchPoint.geometry
            for other in ls[1:]:  # 크기: 마주 보는 두 변 사이의 거리
                a1, b1 = other.startSketchPoint.geometry, other.endSketchPoint.geometry
                if abs((b0.x - a0.x) * (b1.y - a1.y) - (b0.y - a0.y) * (b1.x - a1.x)) < 1e-9:

                    def make(other=other, cp=cp, ls=ls):
                        g = cp.geometry
                        return self.dims.addOffsetDimension(ls[0], other, p3(g.x + r * MM, g.y + r * MM))

                    self.add(make, f"육각형 맞변 거리 {flat:.4g}", p["f"].get("e"), flat)
                    break
            if "e" in p["c"][0] or "e" in p["c"][1]:
                self.pos(cp, p["c"][0], p["c"][1], "육각형 중심")
            else:
                cp.isFixed = True
            self.hex_time += time.time() - t
            self.n_hex += 1
            if self.hex_time >= HEX_BUDGET:
                self.notes.append(f"육각형 {self.n_hex}개까지 다각형 구속, 나머지는 고정 선 (시간 한도 {HEX_BUDGET:.0f} s)")
            return
        k = [math.radians(p["rot"] + 60 * i) for i in range(6)]
        for line in self.chain([self.pt(cu + r * math.cos(a), cv + r * math.sin(a)) for a in k]):
            line.isFixed = True

    def draw(self, p, hex_polygon=True):
        if p["k"] == "rect":
            self.rect(p)
        elif p["k"] == "circle":
            self.circle(p)
        elif p["k"] == "poly":
            self.poly(p)
        else:
            self.hexagon(p, hex_polygon)

    def finish(self):
        """스케치 계산을 다시 켜고, 미룬 동안 실패한 구속과 치수를 다시 넣은 뒤, 모든 프로파일과 넓이 합(mm2)을 반환"""
        self.sk.isComputeDeferred = False
        self.final = True
        todo, self.retry = self.retry, []
        for make, what, text, value, alt in todo:
            self.add(make, what, text, value, alt)
        if todo:
            log(f"    다시 시도 {len(todo)}건 중 실패 {len(self.skipped)}건" + (f": {todo[0][1]}" if todo else ""))
        if self.skipped:
            kinds = sorted({k.split(":")[0].split(" u=")[0].split(" v=")[0] for k in self.skipped})
            self.notes.append(f"구속 또는 치수 {len(self.skipped)}건 생략 ({', '.join(kinds)[:120]}): {self.skipped[0][-90:]}")
        col = adsk.core.ObjectCollection.create()
        area = 0.0
        for i in range(self.sk.profiles.count):
            pr = self.sk.profiles.item(i)
            col.add(pr)
            area += pr.areaProperties(adsk.fusion.CalculationAccuracy.MediumCalculationAccuracy).area / MM / MM
        return col, area


# ================================================================ 개발용 진단
def kinds(coll):
    out = {}
    for i in range(coll.count):
        k = coll.item(i).objectType.split("::")[-1]
        out[k] = out.get(k, 0) + 1
    return out


def sketch_diag(sk):
    """구속 종류별 수, 치수 수, 완전 구속이 아닌 점의 스케치 좌표 (mm)"""
    free = []
    for i in range(sk.sketchPoints.count):
        q = sk.sketchPoints.item(i)
        if not q.isFullyConstrained:
            free.append([round(q.geometry.x / MM, 3), round(q.geometry.y / MM, 3)])
    return dict(con=kinds(sk.geometricConstraints), dims=sk.sketchDimensions.count, points=sk.sketchPoints.count, free=free[:16], n_free=len(free))


def probe(root):
    """치수 추가가 거부되는 조건 확인 (임시 문서에서 실행)"""
    out = {}

    def dims(sk, point, order, tag, res):
        for orient, nm in order:
            try:
                sk.sketchDimensions.addDistanceDimension(sk.originPoint, point, orient, p3(point.geometry.x / 2 + 0.05, point.geometry.y / 2 - 0.05))
                res.append(f"{tag}{nm} ok")
            except Exception:
                res.append(f"{tag}{nm} FAIL {last_line()[-40:]}")

    hv, vh = ((HORIZ, "h"), (VERT, "v")), ((VERT, "v"), (HORIZ, "h"))
    for defer in (False, True):
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.isComputeDeferred = defer
        cs = [sk.sketchCurves.sketchCircles.addByCenterRadius(p3(x, y), 0.2) for x, y in ((0.35, 0.35), (6.15, 0.35), (0.35, 5.25), (2.0, 3.0))]
        res = [f"draw: {kinds(sk.geometricConstraints)}"]
        for i, (c, order) in enumerate(zip(cs, (hv, vh, hv, hv))):
            dims(sk, c.centerSketchPoint, order, f"c{i}", res)
        sk.isComputeDeferred = False
        res.append(f"full={sk.isFullyConstrained} {kinds(sk.geometricConstraints)} dims={sk.sketchDimensions.count}")
        out[f"circles defer={defer}"] = res
    sk = root.sketches.add(root.xYConstructionPlane)
    pts = [p3(1.0, 1.0), p3(2.0, 1.0), p3(2.0, 1.5), p3(1.2, 1.8)]
    ls = [sk.sketchCurves.sketchLines.addByTwoPoints(pts[0], pts[1])]
    for q in pts[2:]:
        ls.append(sk.sketchCurves.sketchLines.addByTwoPoints(ls[-1].endSketchPoint, q))
    ls.append(sk.sketchCurves.sketchLines.addByTwoPoints(ls[-1].endSketchPoint, ls[0].startSketchPoint))
    res = [f"draw: {kinds(sk.geometricConstraints)}"]
    for i, line in enumerate(ls):
        dims(sk, line.startSketchPoint, hv, f"v{i}", res)
    res.append(f"full={sk.isFullyConstrained} {kinds(sk.geometricConstraints)} dims={sk.sketchDimensions.count}")
    out["poly"] = res
    sk = root.sketches.add(root.xYConstructionPlane)
    q = sk.sketchPoints.add(p3(0.5, 0.7))
    res = []
    dims(sk, q, hv, "p", res)
    res.append(f"full={sk.isFullyConstrained} dims={sk.sketchDimensions.count}")
    out["point"] = res
    return out


# ================================================================ 단계 실행
def bodies_of(comp, name, pieces):
    """이름이 name 인 바디와, 그 바디가 제거로 나뉘어 생긴 조각들"""
    out = [comp.bRepBodies.itemByName(n) for n in pieces.get(name, [name])]
    out = [b for b in out if b is not None]
    if not out:
        raise RuntimeError(f"바디 없음: {name}")
    return out


def settle(comp, name, before, pieces):
    """피처 뒤에 새로 생긴 바디에 이름을 붙이고 name 의 조각으로 등록 (제거로 바디가 나뉘면 조각마다 바디가 생김)"""
    known = [n for n in pieces.get(name, []) if comp.bRepBodies.itemByName(n) is not None]
    for i in range(comp.bRepBodies.count):
        b = comp.bRepBodies.item(i)
        if b.name in before or b.name in known:
            continue
        k = 2
        while f"{name} 조각 {k}" in known:
            k += 1
        b.name = name if name not in known else f"{name} 조각 {k}"
        known.append(b.name)
    pieces[name] = known
    return len(known)


def names_in(comp):
    return {comp.bRepBodies.item(i).name for i in range(comp.bRepBodies.count)}


def do_extrude(comp, step, cal, name, opts, pieces):
    notes = []
    s = Sketcher(comp, step["axis"], notes)
    t = time.time()
    for i, p in enumerate(step["prof"]):
        s.draw(p, opts.get("hex_polygon", True))
        if i % 10 == 9:
            log(f"    단면 {i + 1}/{len(step['prof'])} {time.time() - t:.1f} s")
    profs, area = s.finish()
    log(f"    스케치 계산 {time.time() - t:.1f} s, 프로파일 {profs.count}개")
    ext = comp.features.extrudeFeatures
    inp = ext.createInput(profs, OPS[step["op"]])
    sgn = cal[step["axis"]]
    a0, a1 = step["a0"], step["a1"]
    off_v, off_s, has_e = (a0["v"], sval(a0), "e" in a0) if sgn > 0 else (-a1["v"], sval(a1, True), "e" in a1)
    if has_e or abs(off_v) > 1e-9:
        inp.startExtent = adsk.fusion.OffsetStartDefinition.create(vi(off_s))
    dist = adsk.fusion.DistanceExtentDefinition.create(vi(sval(step["len"])))
    if step["taper"]:
        if sgn < 0:
            raise RuntimeError("테이퍼 돌출은 스케치 법선이 축의 +방향인 평면에서만 지원")
        inp.setOneSideExtent(dist, POSITIVE, vi(f"{step['taper'] * cal['taper']:.9g} deg"))
    else:
        inp.setOneSideExtent(dist, POSITIVE)
    if step["op"] != "new":
        try:
            inp.participantBodies = bodies_of(comp, step["body"], pieces)
        except RuntimeError:
            raise
        except Exception:
            pass  # 결합(join)에는 대상 지정이 적용되지 않는 경우가 있음
    before = names_in(comp)
    f = ext.add(inp)
    n_solid = settle(comp, step["body"], before, pieces)
    for obj in (s.sk, f):
        try:
            obj.name = name
        except Exception:
            notes.append(f"이름 지정 실패: {name}")
    try:
        s.sk.isLightBulbOn = False
    except Exception:
        pass
    full = None
    try:
        full = bool(s.sk.isFullyConstrained)
    except Exception:
        pass
    diag = sketch_diag(s.sk) if (full is False and LOG) else None
    return dict(first=s.sk, last=f, area=area, n_prof=profs.count, n_dim=s.n_dim, n_expr=s.n_expr, n_skip=len(s.skipped), n_align=s.n_align, hex_s=round(s.hex_time, 1), full=full, solids=n_solid, notes=notes, diag=diag, skipped=s.skipped[:12])


def do_combine(comp, step, name, pieces):
    tools = adsk.core.ObjectCollection.create()
    for b in bodies_of(comp, step["tool"], pieces):
        tools.add(b)
    comb = comp.features.combineFeatures
    inp = comb.createInput(bodies_of(comp, step["body"], pieces)[0], tools)
    inp.operation = OPS[step["op"]]
    inp.isKeepToolBodies = False
    before = names_in(comp)
    f = comb.add(inp)
    pieces.pop(step["tool"], None)
    n_solid = settle(comp, step["body"], before, pieces)
    try:
        f.name = name
    except Exception:
        pass
    return dict(first=f, last=f, solids=n_solid, notes=[])


def bbox_mm(body):
    b = body.boundingBox
    return [round(v / MM, 4) for v in (b.minPoint.x, b.minPoint.y, b.minPoint.z, b.maxPoint.x, b.maxPoint.y, b.maxPoint.z)]


def build(app, data, cal, opts, progress=None):
    """새 문서에 전체 모델을 만들고 결과 요약을 반환"""
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    report = dict(params=[], parts=[], errors=0)
    try:  # 부품 디자인에는 하위 구성요소를 만들 수 없으므로 혼합 디자인으로 바꿈
        design.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType
    except Exception:
        report["intent_error"] = traceback.format_exc(limit=1).strip().splitlines()[-1]
    try:
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    except Exception:
        pass
    root = design.rootComponent

    for p in data["params"]:
        up = design.userParameters.add(p["name"], vi(p["expr"] or mm(p["value"])), "mm", p["comment"])
        if abs(up.value / MM - p["value"]) > 1e-6:
            report["params"].append(f"{p['name']}: {up.value / MM} (기준 {p['value']})")

    total = sum(len(part["steps"]) for part in data["parts"])
    done = 0
    occs, groups = [], []
    for part in data["parts"]:
        for o in occs:  # 앞서 만든 부품은 숨김 (결합과 제거가 다른 부품의 바디에 걸리지 않게)
            o.isLightBulbOn = False
        occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        comp = occ.component
        comp.name = part["name"]
        comp.description = part["title"]
        occs.append(occ)
        res = dict(name=part["name"], steps=[], errors=[])
        pieces = {}  # 바디 이름 → 그 바디와 조각들의 이름
        counts = {}
        for st in part["steps"]:
            counts[st["label"]] = counts.get(st["label"], 0) + 1
        seen = {}
        run = None  # 타임라인 묶음: [이름, 첫 항목, 끝 항목]
        for st in part["steps"]:
            done += 1
            label = st["label"]
            seen[label] = seen.get(label, 0) + 1
            name = label if counts[label] == 1 else f"{label} {seen[label]}"
            if st["t"] == "combine":
                name = f"{st['tool']} 결합" if st["op"] == "join" else f"{st['tool']} 제거"
            t = time.time()
            row = dict(name=name, op=st["op"], t=st["t"])
            try:
                r = do_extrude(comp, st, cal, name, opts, pieces) if st["t"] == "ext" else do_combine(comp, st, name, pieces)
                vol = sum(b.volume for b in bodies_of(comp, st["body"], pieces)) / MM**3
                row.update(vol=round(vol, 3), want=st["vol"], dvol=round(vol - st["vol"], 4), solids=r["solids"], want_solids=st["solids"])
                if st["t"] == "ext":
                    row.update(area=round(r["area"], 4), want_area=st["area"], n_prof=r["n_prof"], n_dim=r["n_dim"], n_expr=r["n_expr"], n_skip=r["n_skip"], n_align=r["n_align"], hex_s=r["hex_s"], full=r["full"])
                    if r["diag"]:
                        row.update(diag=r["diag"], skipped=r["skipped"])
                if r["notes"]:
                    row["notes"] = r["notes"]
                # 타임라인 묶음: 별도 바디(예: 전면 베젤)는 만들기부터 결합까지 한 묶음, 그 밖에는 같은 피처 이름끼리
                key = st["tool"] if st["t"] == "combine" else (st["body"] if st["body"] != part["name"] else label)
                if run is not None and run[0] == key:
                    run[2] = r["last"]
                else:
                    run = [key, r["first"], r["last"]]
                    groups.append((part["name"], run))
            except Exception:
                row["error"] = traceback.format_exc()
                res["errors"].append(name)
                report["errors"] += 1
                run = None
            row["s"] = round(time.time() - t, 2)
            log(f"{part['name']} {done}/{total} {name} {row['s']} s" + (" 실패" if "error" in row else f" 부피 차이 {row.get('dvol')}"))
            res["steps"].append(row)
            if progress is not None:
                progress.progressValue = done
                progress.message = f"{part['name']}: {name} ({done}/{total})"
                adsk.doEvents()
                if progress.wasCancelled:
                    raise RuntimeError("사용자가 취소함")
        try:
            b = bodies_of(comp, part["name"], pieces)[0]
            res.update(volume=round(b.volume / MM**3, 3), want=part["volume"], bbox=bbox_mm(b), bodies=comp.bRepBodies.count)
        except Exception:
            res["errors"].append("최종 바디 없음")
            report["errors"] += 1
        report["parts"].append(res)

    # 타임라인 묶음. 뒤에서부터 만들어야 앞쪽 항목의 위치가 바뀌지 않음
    made = 0
    for pname, (key, first, last) in reversed(groups):
        try:
            i0, i1 = first.timelineObject.index, last.timelineObject.index
            if i1 > i0 >= 0:
                g = design.timeline.timelineGroups.add(i0, i1)
                g.name = f"{pname}: {key}"
                made += 1
        except Exception:
            report.setdefault("group_errors", []).append(f"{pname}: {key}")
    report["groups"] = made
    for occ, part in zip(occs, data["parts"]):
        occ.isLightBulbOn = bool(part["visible"])
    try:
        app.activeViewport.fit()
    except Exception:
        pass
    report["timeline"] = design.timeline.count
    return design, report


# ================================================================ 개발용 확인
def health(design):
    """타임라인에서 정상이 아닌 항목"""
    bad = []
    tl = design.timeline
    ok = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState, adsk.fusion.FeatureHealthStates.UnknownFeatureHealthState)
    for i in range(tl.count):
        try:
            it = tl.item(i)
            if it.healthState not in ok:
                bad.append(f"{it.name}: {it.errorOrWarningMessage}"[:200])
        except Exception:
            pass
    return bad


def volumes(design, data):
    out = {}
    for occ in design.rootComponent.occurrences:
        b = occ.component.bRepBodies.itemByName(occ.component.name)
        if b is not None:
            out[occ.component.name] = dict(volume=round(b.volume / MM**3, 3), bbox=bbox_mm(b), bodies=occ.component.bRepBodies.count)
    return out


def export_steps(design, folder):
    os.makedirs(folder, exist_ok=True)
    em = design.exportManager
    for occ in design.rootComponent.occurrences:
        shown = occ.isLightBulbOn
        occ.isLightBulbOn = True  # 숨긴 구성요소는 빈 파일로 나감
        em.execute(em.createSTEPExportOptions(os.path.join(folder, occ.component.name + ".step"), occ.component))
        occ.isLightBulbOn = shown


def dev_checks(design, data, dev, report):
    """보고서와 STEP, f3d 저장. dev["tests"] 의 매개변수 변경도 차례로 적용해서 결과를 기록한 뒤 원래 값으로 되돌림"""
    out = dev["out"]
    os.makedirs(out, exist_ok=True)
    export_steps(design, os.path.join(out, "step"))
    report["health"] = health(design)
    base = {p["name"]: (p["expr"] or mm(p["value"])) for p in data["params"]}
    report["tests"] = []
    for i, change in enumerate(dev.get("tests", [])):
        row = dict(change=change)
        t = time.time()
        try:
            ps = [design.userParameters.itemByName(n) for n in change]
            design.modifyParameters(ps, [vi(mm(v)) for v in change.values()])
            adsk.doEvents()
            row.update(volumes=volumes(design, data), health=health(design))
            export_steps(design, os.path.join(out, f"step_test{i}"))
        except Exception:
            row["error"] = traceback.format_exc()
        try:
            ps = [design.userParameters.itemByName(n) for n in change]
            design.modifyParameters(ps, [vi(base[n]) for n in change])
            adsk.doEvents()
        except Exception:
            row["restore_error"] = traceback.format_exc()
        row["s"] = round(time.time() - t, 1)
        report["tests"].append(row)
    report["final"] = volumes(design, data)
    report["final_health"] = health(design)
    em = design.exportManager
    em.execute(em.createFusionArchiveExportOptions(os.path.join(out, data["name"] + ".f3d")))


def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    dev = None
    report = dict(started=time.strftime("%Y-%m-%d %H:%M:%S"), fusion=app.version)
    t0 = time.time()
    progress = None
    try:
        with open(os.path.join(HERE, "features.json"), encoding="utf-8") as f:
            data = json.load(f)
        dev_path = os.path.join(HERE, "dev.json")
        if os.path.exists(dev_path):
            with open(dev_path, encoding="utf-8") as f:
                dev = json.load(f)
        opts = dev or {}
        if dev:
            global LOG
            os.makedirs(dev["out"], exist_ok=True)
            LOG = os.path.join(dev["out"], "run.log")
            open(LOG, "w").close()
        cal = calibrate(app)
        report["cal"] = cal
        log(f"방향 확인 {cal}")
        progress = ui.createProgressDialog()
        progress.isCancelButtonShown = True
        progress.show("piCase 서버랙형 케이스 생성", "준비", 0, sum(len(p["steps"]) for p in data["parts"]), 0)
        design, built = build(app, data, cal, opts, progress)
        report.update(built)
        progress.hide()
        progress = None
        if dev:
            dev_checks(design, data, dev, report)
        else:
            worst = max((abs(s.get("dvol", 0.0)) for p in report["parts"] for s in p["steps"]), default=0.0)
            skip = sum(s.get("n_skip", 0) for p in report["parts"] for s in p["steps"])
            loose = sum(1 for p in report["parts"] for s in p["steps"] if s.get("full") is False)
            ui.messageBox(
                f"완료: 부품 {len(report['parts'])}개, 타임라인 항목 {report['timeline']}개, 묶음 {report['groups']}개\n"
                f"실패한 단계 {report['errors']}개, 단계별 부피 차이 최대 {worst:.3f} mm3\n"
                f"생략한 구속과 치수 {skip}건, 완전 구속이 아닌 스케치 {loose}개\n소요 {time.time() - t0:.0f} s",
                "piCase",
            )
    except Exception:
        report["fatal"] = traceback.format_exc()
        if progress is not None:
            try:
                progress.hide()
            except Exception:
                pass
        if not dev:
            ui.messageBox("실패:\n" + report["fatal"], "piCase")
    finally:
        report["seconds"] = round(time.time() - t0, 1)
        if dev:
            try:
                os.makedirs(dev["out"], exist_ok=True)
                with open(os.path.join(dev["out"], "report.json"), "w", encoding="utf-8") as f:
                    json.dump(report, f, ensure_ascii=False, indent=1)
            except Exception:
                pass
