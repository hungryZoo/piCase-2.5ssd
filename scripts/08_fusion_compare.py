# %% [markdown]
# Fusion 결과와 Python 형상 비교
# - 입력: out/fusion/report.json 과 out/fusion/step*/ (fusion/piCase_rack/piCase_rack.py 를 dev.json 과 함께 실행한 결과)
# - 비교 1: Fusion 이 내보낸 부품별 STEP 과 m1_rack.build() 의 부품 (부피, 경계 상자, 서로 겹치지 않는 부분의 부피)
# - 비교 2: Fusion 에서 사용자 매개변수를 바꾼 결과와, 같은 값을 PICASE_PARAMS 로 넣어 Python 에서 다시 만든 형상
# 출력: out/fusion/compare.json

# %% 준비
import json
import os
import subprocess
import sys
from pathlib import Path

from build123d import import_step

from picase import m1_rack

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "fusion"
TMP = ROOT / "out" / "tmp"
NAMES = ["base", "lid", "ear_r", "ear_l", "lid_clear", "slot_cover"]


def measure(a, b):
    """a: 기준 형상, b: 비교 형상. 부피 차이, 서로 겹치지 않는 부분의 부피, 경계 상자 차이의 최댓값"""
    ba, bb = a.bounding_box(), b.bounding_box()
    box = max(abs(p - q) for u, v in ((ba.min, bb.min), (ba.max, bb.max)) for p, q in zip(tuple(u), tuple(v)))
    return dict(
        volume=round(a.volume, 3), other=round(b.volume, 3), dvol=round(b.volume - a.volume, 4),
        diff=round((a - b).volume + (b - a).volume, 4), bbox=round(box, 5), solids=len(b.solids()),
    )


# %% Fusion 실행 보고서
report = json.loads((OUT / "report.json").read_text())
steps = [dict(part=p["name"], **s) for p in report["parts"] for s in p["steps"]]
failed = [s for s in steps if "error" in s]
notes = [n for s in steps for n in s.get("notes", [])]
worst = max(steps, key=lambda s: abs(s.get("dvol", 0.0)))
area_worst = max((s for s in steps if "area" in s), key=lambda s: abs(s["area"] - s["want_area"]))
cal = {k: v for k, v in report["cal"].items() if k != "probe"}
print("Fusion", report["fusion"], "방향 확인", cal, "소요", report["seconds"], "s")
print(f"단계 {len(steps)}개, 실패 {len(failed)}개, 타임라인 항목 {report['timeline']}개, 묶음 {report['groups']}개")
print("단계별 부피 차이 최대:", worst["part"], worst["name"], worst.get("dvol"))
print("스케치 넓이 차이 최대:", area_worst["part"], area_worst["name"], round(area_worst["area"] - area_worst["want_area"], 5))
print("치수", sum(s.get("n_dim", 0) for s in steps), "개, 그중 수식", sum(s.get("n_expr", 0) for s in steps), "개")
print("참고 사항", len(notes), "건:", sorted(set(notes))[:10])
print("정상이 아닌 타임라인 항목:", report.get("health"))

# %% Python 형상
model = m1_rack.build()
shapes = {**model["parts"], **model["alts"]}

# %% 비교 1: Fusion STEP 과 Python 부품
fusion = {n: import_step(OUT / "step" / f"{n}.step") for n in NAMES}
compare = {n: measure(shapes[n], fusion[n]) for n in NAMES}
for n in NAMES:
    print(n, compare[n])

# %% 비교 2: 매개변수 변경. 같은 변경을 Python 에 넣어 새 프로세스에서 다시 만든 뒤 Fusion 결과와 비교
CODE = (
    "import sys; from pathlib import Path; from build123d import export_step; from picase import m1_rack\n"
    "m = m1_rack.build(); out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)\n"
    "[export_step(s, out / f'{n}.step') for n, s in {**m['parts'], **m['alts']}.items() if n in sys.argv[2:]]\n"
)
tests = []
for i, row in enumerate(report.get("tests", [])):
    ref = TMP / f"fusion_test{i}"
    subprocess.run([sys.executable, "-c", CODE, str(ref), *NAMES], env=dict(os.environ, PICASE_PARAMS=json.dumps(row["change"])), check=True)
    res = {}
    for n in NAMES:
        a, b = import_step(ref / f"{n}.step"), import_step(OUT / f"step_test{i}" / f"{n}.step")
        res[n] = measure(a, b)
        res[n]["changed"] = round((a - shapes[n]).volume + (shapes[n] - a).volume, 3)  # 기본 형상에서 달라진 부피
    tests.append(dict(change=row["change"], health=row.get("health"), error=row.get("error"), parts=res))
    print(row["change"], "정상이 아닌 항목:", row.get("health"))
    for n in NAMES:
        print("  ", n, res[n])

# %% 매개변수를 되돌린 뒤의 부피 (처음 값과 같아야 함)
restored = {n: round(report["final"][n]["volume"] - compare[n]["other"], 4) for n in NAMES}
print("되돌린 뒤 부피 차이:", restored, "정상이 아닌 항목:", report.get("final_health"))

# %% 저장
(OUT / "compare.json").write_text(json.dumps(dict(
    fusion=report["fusion"], cal=cal, probe=report["cal"].get("probe"), seconds=report["seconds"], steps=len(steps), failed=[f"{s['part']}: {s['name']}" for s in failed],
    timeline=report["timeline"], groups=report["groups"], dims=sum(s.get("n_dim", 0) for s in steps), exprs=sum(s.get("n_expr", 0) for s in steps),
    notes=sorted(set(notes)), health=report.get("health"), compare=compare, tests=tests, restored=restored,
), ensure_ascii=False, indent=1))
print("저장:", OUT / "compare.json")
