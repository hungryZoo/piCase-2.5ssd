# %% [markdown]
# 모델 생성과 내보내기
# - out/brep: 조립 위치 그대로의 정확한 형상 (간섭 확인과 렌더링 입력). 대체 부품은 alt_, 시험 조각은 extra_ 접두사,
#   내부 부품 더미는 dummy_ (Pi 4 장착 구성), 다른 보드를 장착할 때 바뀌는 더미는 bd_<보드>_ 접두사
# - out/stl: 출력 방향으로 눕힌 STL (뚜껑은 윗면이 베드에 닿도록 뒤집음)
# - out/step: 조립 위치의 STEP (대체 부품은 <모델>_alt.step)

# %% 준비
import json
import time
from pathlib import Path

from build123d import Compound, Pos, Rot, export_brep, export_step, export_stl

from picase import m1_rack

OUT = Path(__file__).resolve().parents[1] / "out"
for d in ("brep", "stl", "step"):
    (OUT / d).mkdir(parents=True, exist_ok=True)

# %% 모델 생성
t0 = time.time()
models = {}
for mod in (m1_rack,):
    t = time.time()
    models[mod.NAME] = mod.build()
    print(f"{mod.NAME}: {time.time() - t:.1f} s")
print(f"전체 {time.time() - t0:.1f} s")

# %% 출력 대상 (조립 부품, 같은 자리를 대신 차지하는 대체 부품, 끼움 시험 조각)
printable = {name: {**m["parts"], **m.get("alts", {}), **m.get("extras", {})} for name, m in models.items()}

# %% 형상 요약 (솔리드 수, 유효성, 부피, 크기)
summary = {}
for name, group in printable.items():
    for pname, part in group.items():
        bb = part.bounding_box()
        size = [round(bb.max.X - bb.min.X, 2), round(bb.max.Y - bb.min.Y, 2), round(bb.max.Z - bb.min.Z, 2)]
        summary[f"{name}_{pname}"] = dict(
            solids=len(part.solids()), valid=bool(part.is_valid), volume_cm3=round(part.volume / 1000, 1), size_mm=size
        )
        print(f"{name}_{pname}: {summary[f'{name}_{pname}']}")
bad = [k for k, v in summary.items() if v["solids"] != 1 or not v["valid"]]
print("형상 이상:", bad if bad else "없음")

# %% BREP 저장 (조립 위치)
for name, m in models.items():
    d = OUT / "brep" / name
    d.mkdir(exist_ok=True)
    for pname, part in m["parts"].items():
        export_brep(part, str(d / f"{pname}.brep"))
    for pname, part in m.get("alts", {}).items():
        export_brep(part, str(d / f"alt_{pname}.brep"))
    for pname, part in m.get("extras", {}).items():
        export_brep(part, str(d / f"extra_{pname}.brep"))
    for old in list(d.glob("dummy_*.brep")) + list(d.glob("bd_*.brep")):
        old.unlink()  # 이름이 바뀌거나 없어진 더미가 남지 않게 지움
    for dname, part in m["dummies"].items():
        export_brep(part, str(d / f"dummy_{dname}.brep"))
    for bname, group in m.get("boards", {}).items():
        for dname, part in group.items():
            export_brep(part, str(d / f"bd_{bname}_{dname}.brep"))
    (d / "info.json").write_text(json.dumps(m["info"], indent=1))

# %% STL 저장 (출력 방향)
def to_bed(part, rot):
    p = Rot(*rot) * part
    bb = p.bounding_box()
    return Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * p


for name, m in models.items():
    orient = m.get("orient", {})
    for pname, part in printable[name].items():
        rot = orient.get(pname, (180, 0, 0) if pname.startswith("lid") else (0, 0, 0))
        bed = to_bed(part, rot)
        export_stl(bed, str(OUT / "stl" / f"{name}_{pname}.stl"), tolerance=0.02, angular_tolerance=0.2)
        bb = bed.bounding_box()
        summary[f"{name}_{pname}"]["bed_mm"] = [round(bb.max.X - bb.min.X, 1), round(bb.max.Y - bb.min.Y, 1), round(bb.max.Z, 1)]

# %% STEP 저장 (조립 위치)
for name, m in models.items():
    for suffix, group in (("", m["parts"]), ("_alt", m.get("alts", {}))):
        if not group:
            continue
        items = []
        for pname, part in group.items():
            part.label = f"{name}_{pname}"
            items.append(part)
        export_step(Compound(children=items, label=name + suffix), str(OUT / "step" / f"{name}{suffix}.step"))

# %% 요약 저장
(OUT / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
print(json.dumps({k: v["bed_mm"] for k, v in summary.items()}, indent=1))
