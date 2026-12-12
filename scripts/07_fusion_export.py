# %% [markdown]
# Fusion 스크립트용 단계 목록 생성
# - 입력: m1_rack.build() 의 부품에 붙어 있는 형상 구성 기록 (picase.record)
# - 출력: fusion/piCase_rack/features.json (매개변수, 부품별 스케치와 돌출 단계, 단계 후 부피)
# - 확인: 단계 목록만으로 build123d 에서 형상을 다시 만들어 원래 부품과 비교 (부피, 서로 겹치지 않는 부분의 부피)
# Fusion 에서는 fusion/piCase_rack/piCase_rack.py 가 이 파일을 읽어 타임라인을 만듦.

# %% 준비
import json
import re
import time
from pathlib import Path

from picase import m1_rack, param
from picase.fusion import Plan
from picase.record import count, node_of

ROOT = Path(__file__).resolve().parents[1]
DST = ROOT / "fusion" / "piCase_rack"
DST.mkdir(parents=True, exist_ok=True)
(ROOT / "out" / "fusion").mkdir(parents=True, exist_ok=True)

# %% 모델 생성
model = m1_rack.build()
shapes = {**model["parts"], **model["alts"]}
PARTS = [  # (부품 이름, Fusion 구성요소 이름 뒤에 붙는 설명, 처음에 보이게 할지)
    ("base", "베이스", True),
    ("lid", "뚜껑", True),
    ("ear_r", "귀 (포트 쪽)", True),
    ("ear_l", "귀 (SSD 쪽)", True),
    ("lid_clear", "투명 PETG 전용 얇은 뚜껑 (뚜껑 대신 사용)", False),
    ("slot_cover", "귀를 뺐을 때 끼움 홈을 메우는 덮개", False),
]

# %% 부품별 단계 목록 생성과 재생
plans, replays = {}, {}
for name, _, _ in PARTS:
    t = time.time()
    node = node_of(shapes[name])
    assert node is not None, name
    plans[name] = Plan()
    replays[name] = plans[name].build(node, name)
    print(f"{name}: 기본 도형 {count(node)}개 → 단계 {len(plans[name].steps)}개, {time.time() - t:.1f} s")

# %% 재생 결과와 원래 부품 비교
compare = {}
for name, _, _ in PARTS:
    a, b = shapes[name], replays[name]
    diff = (a - b).volume + (b - a).volume
    compare[name] = dict(volume=round(a.volume, 3), replay=round(b.volume, 3), diff=round(diff, 6), solids=len(b.solids()))
    print(name, compare[name])
assert all(v["diff"] < 1e-3 and v["solids"] == 1 for v in compare.values())

# %% 단계 요약 (종류별 수, 치수 수, 제외한 제거 단면)
summary = {}
for name, _, _ in PARTS:
    st = plans[name].steps
    ext = [s for s in st if s["t"] == "ext"]
    summary[name] = dict(
        steps=len(st), sketches=len(ext), combines=len(st) - len(ext), profiles=sum(len(s["prof"]) for s in ext),
        labels=len(dict.fromkeys(s["label"] for s in st)), notes=plans[name].notes,
    )
    print(name, summary[name])

# %% 쓰이는 매개변수만 추림 (단계의 수식에 나오는 이름과, 그 이름의 수식이 참조하는 이름)
text = json.dumps({n: plans[n].steps for n, _, _ in PARTS}, ensure_ascii=False)
used = set()
todo = set(re.findall(r"[a-z_][a-z0-9_]*", " ".join(re.findall(r'"[en]": "([^"]*)"', text)))) & set(param.REGISTRY)
while todo:
    n = todo.pop()
    used.add(n)
    e = param.REGISTRY[n]["expr"]
    if e:
        todo |= (set(re.findall(r"[a-z_][a-z0-9_]*", e)) & set(param.REGISTRY)) - used
params = [dict(name=n, expr=r["expr"], value=round(r["value"], 9), comment=r["comment"]) for n, r in param.REGISTRY.items() if n in used]
unused = [n for n in param.REGISTRY if n not in used]
print(f"매개변수 {len(params)}개 사용, 미사용 {unused}")

# %% 수식이 사라진 연산 (매개변수끼리의 곱, 나눗셈). 해당 값은 Fusion 에서 고정 숫자가 됨
dropped = sorted(set(param.DROPPED))
print("수식이 사라진 연산:", dropped)

# %% 저장
data = dict(
    name="piCase_rack",
    params=params,
    parts=[dict(name=n, title=t, visible=v, volume=compare[n]["volume"], steps=plans[n].steps) for n, t, v in PARTS],
)
(DST / "features.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
(ROOT / "out" / "fusion" / "export.json").write_text(json.dumps(dict(compare=compare, summary=summary, params=len(params), unused=unused, dropped=dropped), ensure_ascii=False, indent=1))
print("저장:", DST / "features.json", round((DST / "features.json").stat().st_size / 1024), "kB")
