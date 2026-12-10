# %% [markdown]
# 간섭과 조립 경로 확인
# (1) 조립 상태에서 케이스 부품과 내부 부품 더미 사이, 케이스 부품끼리의 겹침 부피
# (2) 부품을 위로 들어 올리는 경로에서의 겹침 부피 (끼우고 빼는 동작의 통과 여부)
# 스냅 걸쇠는 끼운 상태에서 걸림 턱에 SEAT_PRE 만큼 겹치도록 설계 (위아래 유격 제거용 예압).
# 이 겹침은 탭 자리의 작은 조각으로 따로 세고, 나머지 겹침만 간섭으로 집계. 뚜껑 경로의 겹침도 위치가 탭 자리인지 함께 확인.
# 보드: 기본 구성은 Raspberry Pi 4. Pi 5 를 장착한 구성은 보드와 U자 젠더 더미만 바꿔 "m1_rack@pi5" 로 같은 항목을 확인.

# %% 준비
import json
from pathlib import Path

from build123d import Pos, Rot, import_brep

from picase import m1_rack
from picase.common import TAB_W, box

OUT = Path(__file__).resolve().parents[1] / "out"
MODELS = ("m1_rack",)
TOL = 0.05  # mm3 미만 겹침은 수치 오차로 간주
TABS = {m1_rack.NAME: m1_rack.TAB_X}
PRE_MAX = 1.5  # 스냅 예압 겹침으로 보는 조각 부피 상한 (mm3). 설계값은 조각당 0.8


def load(name):
    d = OUT / "brep" / name
    files = sorted(d.glob("*.brep"))
    parts = {p.stem: import_brep(str(p)) for p in files if not p.stem.startswith(("dummy_", "alt_", "extra_", "bd_"))}
    dummies = {p.stem[6:]: import_brep(str(p)) for p in files if p.stem.startswith("dummy_")}
    alts = {p.stem[4:]: import_brep(str(p)) for p in files if p.stem.startswith("alt_")}
    info = json.loads((d / "info.json").read_text())
    return parts, dummies, alts, info


def bb_hit(a, b):
    A, B = a.bounding_box(), b.bounding_box()
    return not (
        A.max.X < B.min.X or B.max.X < A.min.X or A.max.Y < B.min.Y or B.max.Y < A.min.Y or A.max.Z < B.min.Z or B.max.Z < A.min.Z
    )


def overlap(a, b):
    """겹침 부피와 겹친 영역의 경계 상자"""
    if not bb_hit(a, b):
        return 0.0, None
    c = a & b
    v = sum(s.volume for s in c.solids()) if c is not None else 0.0
    if v < TOL:
        return 0.0, None
    bb = c.bounding_box()
    return v, [round(x, 1) for x in (bb.min.X, bb.max.X, bb.min.Y, bb.max.Y, bb.min.Z, bb.max.Z)]


def overlap_snap(m, lid, base):
    """뚜껑과 베이스의 겹침을 스냅 예압 조각(탭 자리, PRE_MAX 이하)과 나머지로 나눔. 반환 (예압 조각 부피 목록, 나머지 부피, 나머지 경계 상자)"""
    if not bb_hit(lid, base):
        return [], 0.0, None
    c = lid & base
    pre, rest, lo, hi = [], 0.0, [1e9] * 3, [-1e9] * 3
    for s in c.solids() if c is not None else []:
        if s.volume < TOL:
            continue
        bb = s.bounding_box()
        xc = (bb.min.X + bb.max.X) / 2
        if s.volume <= PRE_MAX and bb.max.X - bb.min.X <= TAB_W + 0.1 and any(abs(xc - tx) < 1.0 for tx in TABS[m.split("@")[0]]):
            pre.append(round(s.volume, 2))
            continue
        rest += s.volume
        lo = [min(a, b) for a, b in zip(lo, (bb.min.X, bb.min.Y, bb.min.Z))]
        hi = [max(a, b) for a, b in zip(hi, (bb.max.X, bb.max.Y, bb.max.Z))]
    bbox = [round(v, 1) for pair in zip(lo, hi) for v in pair] if rest else None
    return pre, rest, bbox


data = {m: load(m) for m in MODELS}

# 다른 보드를 장착한 구성 ("<모델>@<보드>"): 케이스 부품은 같고 보드와 U자 젠더 더미만 바뀜
CONFIGS = list(MODELS)
for m in MODELS:
    parts, dummies, alts, info = data[m]
    d = OUT / "brep" / m
    for bname in sorted({p.stem.split("_")[1] for p in d.glob("bd_*.brep")}):
        swap = {p.stem[len(f"bd_{bname}_") :]: import_brep(str(p)) for p in sorted(d.glob(f"bd_{bname}_*.brep"))}
        rest = {k: v for k, v in dummies.items() if k not in info["board_keys"]}
        data[f"{m}@{bname}"] = (parts, {**swap, **rest}, alts, info)
        CONFIGS.append(f"{m}@{bname}")
print("구성:", CONFIGS)


def lids_of(m):
    """표준 뚜껑과 대체 뚜껑 (같은 자리에 끼우는 다른 버전)"""
    parts, dummies, alts, info = data[m]
    return {"lid": parts["lid"], **{k: v for k, v in alts.items() if k.startswith("lid")}}


# %% (1) 조립 상태 간섭
# usb3 더미는 U자 젠더의 수 단자가 꽂히는 자리이므로 젠더와의 겹침은 제외. 팬 나사는 팬을 관통하므로 팬과의 겹침도 제외.
static, preload = {}, {}
for m in CONFIGS:
    parts, dummies, alts, info = data[m]
    rows = []
    names = list(parts)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            if {a, b} == {"lid", "base"}:
                continue  # 아래에서 뚜껑 종류별로 스냅 예압과 나눠 집계
            v, bb = overlap(parts[a], parts[b])
            if v:
                rows.append((a, b, round(v, 2), bb))
        for dn, d in dummies.items():
            v, bb = overlap(parts[a], d)
            if v:
                rows.append((a, dn, round(v, 2), bb))
    dn = list(dummies)
    for i, a in enumerate(dn):
        for b in dn[i + 1 :]:
            if {a, b} <= {"uturn", "usb3", "plug"} or {a, b} == {"fan", "screws"}:
                continue
            v, bb = overlap(dummies[a], dummies[b])
            if v:
                rows.append((a, b, round(v, 2), bb))
    for an, a in lids_of(m).items():
        pre, v, bb = overlap_snap(m, a, parts["base"])  # 뚜껑과 베이스: 스냅 예압 조각과 나머지
        preload[m if an == "lid" else f"{m}_{an}"] = pre
        if v:
            rows.append((an, "base", round(v, 2), bb))
        if an == "lid":
            continue
        # 대체 뚜껑: 표준 뚜껑 자리에 놓고 나머지 부품, 더미와 비교
        for b, pb in {**{k: v for k, v in parts.items() if k not in ("lid", "base")}, **dummies}.items():
            v, bb = overlap(a, pb)
            if v:
                rows.append((an, b, round(v, 2), bb))
    static[m] = rows
    print(f"[{m}] 조립 상태 간섭 {len(rows)}건")
    for r in rows:
        print("   ", r)
    for k, pre in preload.items():
        if k.startswith(m):
            print(f"    스냅 예압 겹침 [{k}]: {len(pre)}곳 {pre} mm3")

# %% (2) 조립 경로
# 뚜껑: 위로 들어 올림. Pi, SSD: 각각 위로 들어 올림 (아래 부품은 제자리).
LIFT = (0.5, 1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 30, 40, 50)
paths = {}


def sweep(moving, fixed, lifts=LIFT):
    out = []
    for dz in lifts:
        hits = []
        for mn, mv in moving.items():
            sh = Pos(0, 0, dz) * mv
            for fn, fx in fixed.items():
                v, bb = overlap(sh, fx)
                if v:
                    hits.append((mn, fn, round(v, 2), bb))
        if hits:
            out.append((dz, hits))
    return out


for m in CONFIGS:
    parts, dummies, alts, info = data[m]
    pi_group = {k: v for k, v in dummies.items() if k not in ("ssd", "adapter", "fan", "screws")}
    ssd_group = {k: dummies[k] for k in ("ssd", "adapter")}
    res = {}
    lower = {k: v for k, v in parts.items() if k != "lid"}
    under = {**lower, **{k: v for k, v in dummies.items() if k not in ("fan", "screws")}}
    for ln, lid in lids_of(m).items():
        res[ln] = sweep({ln: lid}, under)
    res["pi"] = sweep(pi_group, lower)
    if "@" not in m:  # SSD 경로는 보드와 무관하므로 기본 구성에서만 계산
        res["ssd"] = sweep(ssd_group, {"base": parts["base"]})
    ears = {k: v for k, v in parts.items() if k.startswith("ear")}
    if ears and "@" not in m:  # 귀를 위로 빼는 경로 (뚜껑을 연 상태)
        res["ear"] = sweep(ears, {"base": parts["base"]})
    paths[m] = res
    for k, rows in res.items():
        print(f"[{m}] {k} 경로: 겹침 발생 높이 {len(rows)}곳")
        for dz, hits in rows:
            for h in hits:
                print(f"    dz={dz}: {h}")

# %% (3) 뚜껑 경로 겹침의 위치 분류
# 뚜껑을 들어 올리는 동안 베이스와 겹치는 조각이 전부 스냅 탭 걸쇠 자리(탭 중심 x, 탭 폭 이내)인지 확인.
lid_hits = {}
for m in MODELS:
    parts = data[m][0]
    for ln, lid in lids_of(m).items():
        key = m if ln == "lid" else f"{m}_{ln}"
        total, outside, peak, last = 0, 0, 0.0, 0.0
        for dz in LIFT:
            c = (Pos(0, 0, dz) * lid) & parts["base"]
            for s in c.solids() if c is not None else []:
                if s.volume < TOL:
                    continue
                bb = s.bounding_box()
                xc = (bb.min.X + bb.max.X) / 2
                at_tab = any(abs(xc - tx) < 1.0 for tx in TABS[m]) and bb.max.X - bb.min.X <= TAB_W + 0.1
                total += 1
                outside += 0 if at_tab else 1
                peak = max(peak, s.volume)
                last = max(last, dz)
        lid_hits[key] = dict(pieces=total, outside_tabs=outside, peak_mm3=round(peak, 2), free_above_mm=last)
        print(f"[{key}] 뚜껑 경로 겹침 조각 {total}개, 탭 자리 밖 {outside}개, 조각당 최대 {peak:.2f} mm3, 겹침이 끝나는 들어 올림 높이 {last} mm 초과")

# %% (4) 대체 부품 (귀를 뺀 구성에서 끼움 홈을 메우는 덮개)
# 덮개를 각 자리에 놓고 귀를 제외한 부품과의 겹침, 위로 빼는 경로의 겹침 확인.
alt_rows = {}
for m in MODELS:
    parts, dummies, alts, info = data[m]
    if not alts:
        continue
    fixed = {k: v for k, v in parts.items() if not k.startswith("ear")}
    rows = []
    for an, a in alts.items():
        if an.startswith("lid"):  # 대체 뚜껑은 (1), (2), (3) 에서 확인
            continue
        for dx, dy, ang in info.get("alt_places", {}).get(an, [[0.0, 0.0, 0.0]]):
            placed = Pos(dx, dy, 0) * Rot(0, 0, ang) * a
            for fn, fx in fixed.items():
                v, bb = overlap(placed, fx)
                if v:
                    rows.append(("static", an, fn, round(v, 2), bb))
            for dz, hits in sweep({an: placed}, {"base": parts["base"]}):
                rows += [("path", dz) + h for h in hits]
    alt_rows[m] = rows
    print(f"[{m}] 대체 부품 간섭 {len(rows)}건")
    for r in rows:
        print("   ", r)

# %% (5) 귀와 홈 덮개의 빠짐 방지
# 뚜껑을 닫은 상태에서 귀나 덮개를 위로 1 mm 올리면 뚜껑과 겹쳐야 하고 (뚜껑이 위를 막음),
# 아래로 1 mm 내리면 베이스와 겹쳐야 함 (홈 아래 끝이 막힘).
capture = {}
for m in MODELS:
    parts, dummies, alts, info = data[m]
    movers = {k: v for k, v in parts.items() if k.startswith("ear")}
    for an, a in alts.items():
        if an.startswith("lid"):
            continue
        for i, (dx, dy, ang) in enumerate(info.get("alt_places", {}).get(an, [[0.0, 0.0, 0.0]])):
            movers[f"{an}_{i}"] = Pos(dx, dy, 0) * Rot(0, 0, ang) * a
    if not movers:
        continue
    rows = {}
    for ln, lid in lids_of(m).items():
        for mk, v in movers.items():
            k = mk if ln == "lid" else f"{ln}:{mk}"
            up = overlap(Pos(0, 0, 1.0) * v, lid)[0]
            down = overlap(Pos(0, 0, -1.0) * v, parts["base"])[0]
            rows[k] = dict(up_blocked=bool(up > 0), down_blocked=bool(down > 0), up_mm3=round(up, 2), down_mm3=round(down, 2))
            print(f"[{m}] {k}: 위로 막힘 {up > 0} ({up:.2f} mm3), 아래로 막힘 {down > 0} ({down:.2f} mm3)")
    capture[m] = rows

# %% (6) 팬 나사 머리 매립 확인
# 나사 더미(큰 머리 가정)의 가장 높은 점이 뚜껑 윗면보다 낮은지,
# 나사 끝과 너트가 PCB 위 부품 더미에서 얼마나 떨어져 있는지 확인.
flush = {}
for m in CONFIGS:
    parts, dummies, alts, info = data[m]
    if not info.get("fan_recess"):
        continue
    sb = dummies["screws"].bounding_box()
    below = [k for k in dummies if k not in ("screws", "fan", "ssd", "adapter")]
    gaps = {k: round(dummies["screws"].distance_to(dummies[k]), 2) for k in below}
    near = sorted(gaps.items(), key=lambda kv: kv[1])[:3]
    flush[m] = dict(head_top=round(sb.max.Z, 2), lid_top=info["Z_TOP"], flush=bool(sb.max.Z <= info["Z_TOP"]),
                    tip_above_pcb=round(sb.min.Z - info["ZP"], 2), nearest=near)
    print(f"[{m}] 나사 머리 윗면 {sb.max.Z:.2f}, 뚜껑 윗면 {info['Z_TOP']:.2f}, 매립 {sb.max.Z <= info['Z_TOP']}, "
          f"나사 끝 PCB 위 {sb.min.Z - info['ZP']:.2f} mm, 가까운 부품 {near}")

# %% (7) 뚜껑 앞 가장자리 받침과 위아래 유격
# 받침: 뚜껑 앞쪽 끝(전면 보강 턱)만 잘라 아래로 내렸을 때 베젤 안쪽 받침 턱과 겹치기 시작하는 이동량과 받침 면적.
# 유격: 뚜껑 전체를 위로 올렸을 때 스냅 예압 조각 말고 새로 겹치는 조각이 생기는지 (0.05 mm 에서 바로 걸쇠가 걸리면 유격 없음).
front = {}
m = "m1_rack"
parts, dummies, alts, info = data[m]
nose = box(m1_rack.X_F - 1.0, m1_rack.X_F + 6.0, m1_rack.YO_R - 1.0, m1_rack.YO_L + 1.0, info["Z_IN"] - 8.0, info["Z_TOP"] + 1.0)
for ln, lid in lids_of(m).items():
    piece = lid & nose
    row = {}
    for dz in (0.1, 0.2, 0.25):
        v, bb = overlap(Pos(0, 0, -dz) * piece, parts["base"])
        row[f"down_{dz}"] = round(v, 2)
        if dz == 0.25 and v:
            row["rest_area_mm2"] = round(v / (dz - m1_rack.LEDGE_GAP), 0)
            row["rest_y"] = bb[2:4]
    up = overlap(Pos(0, 0, 0.05) * lid, parts["base"])[0]
    row["up_0.05_mm3"] = round(up, 2)
    front[ln] = row
    print(f"[{m}] {ln}: 앞 가장자리 {row}")

# %% (8) SSD 묶음을 기울여 넣는 경로
# 베젤 안쪽 받침 턱이 어댑터 자리 위로 나와 있어 SSD 묶음(SSD 와 어댑터)은 수직으로 내릴 수 없음 ((2) 의 ssd 경로 겹침).
# 어댑터 쪽을 먼저 낮춰 받침 턱 아래로 넣고 뒤쪽을 내리는 자세 순서에서 베이스와의 겹침을 확인.
# 자세: (기울기 도, 뒤로 물린 거리 mm, 들어 올림 mm). 회전축은 어댑터 앞쪽 아래 모서리.
SSD_POSES = [(15, 6.0, 30.0), (15, 6.0, 15.0), (15, 6.0, 0.0), (15, 3.5, 0.0), (12, 3.0, 0.0), (10, 2.4, 0.0), (8, 1.7, 0.0), (6, 1.3, 0.0), (4, 0.9, 0.0), (2, 0.5, 0.0), (0, 0.0, 0.0)]
ab = dummies["adapter"].bounding_box()
ssd_tilt = []
for ang, dx, dz in SSD_POSES:
    mv = Pos(ab.min.X + dx, 0, ab.min.Z + dz) * Rot(0, -ang, 0) * Pos(-ab.min.X, 0, -ab.min.Z)
    v = sum(overlap(mv * dummies[k], parts["base"])[0] for k in ("ssd", "adapter"))
    ssd_tilt.append((ang, dx, dz, round(v, 2)))
print(f"[{m}] SSD 묶음 기울임 경로: 자세 {len(ssd_tilt)}개, 겹침이 있는 자세 {sum(1 for r in ssd_tilt if r[3] > 0)}개")

# %% (9) 포트 앞 개구
# 커넥터 앞면을 케이스 밖으로 밀어 낸 기둥(커넥터 단면 그대로)이 베이스, 뚜껑과 겹치지 않는지 확인 (플러그가 지나는 자리).
# 후면 커넥터는 +x 방향, 옆면 커넥터는 -y 방향. 보드별로 커넥터 위치가 다르므로 구성마다 계산.
REAR, SIDE = ("usb2", "usb3", "eth"), ("usbc", "hdmi0", "hdmi1", "audio")
port_open = {}
for m in CONFIGS:
    parts, dummies, alts, info = data[m]
    shells = {"base": parts["base"], **lids_of(m)}
    rows = {}
    for k in REAR + SIDE:
        if k not in dummies:
            continue
        b = dummies[k].bounding_box()
        if k in REAR:
            col = box(b.max.X, m1_rack.XO_R + 5.0, b.min.Y, b.max.Y, info["ZP"] + 0.1, b.max.Z)
        else:
            col = box(b.min.X, b.max.X, m1_rack.YO_R - 5.0, max(b.min.Y, m1_rack.Y_R - 0.4), info["ZP"] + 0.1, b.max.Z)
        rows[k] = {sn: round(overlap(col, sh)[0], 2) for sn, sh in shells.items()}
    port_open[m] = rows
    blocked = {k: v for k, v in rows.items() if any(v.values())}
    print(f"[{m}] 포트 앞 개구: 커넥터 {len(rows)}개, 막힌 커넥터 {len(blocked)}개 {blocked if blocked else ''}")

# %% 저장
(OUT / "check.json").write_text(
    json.dumps(
        dict(static=static, preload=preload, paths=paths, lid_hits=lid_hits, alts=alt_rows, capture=capture, flush=flush, front=front, ssd_tilt=ssd_tilt, port_open=port_open),
        indent=1,
        ensure_ascii=False,
    )
)
