# %% [markdown]
# 출력성 점검. out/stl 의 출력 자세 STL 에서 크기와 아래를 향한 면(오버행, 브리지 후보)을 집계
# - 한계 각도: 수평에서 45도 미만으로 누운 아랫면 (법선 z 성분 < -0.707)
# - 바닥면(z 최소)은 제외

# %% 준비
import json
from pathlib import Path

import numpy as np
import trimesh

OUT = Path(__file__).resolve().parents[1] / "out"
BED = 180.0  # A1 mini 기준 한 변 (mm)
NZ_LIMIT = -0.7072
MIN_AREA = 4.0  # 이보다 작은 면 묶음은 표에서 제외 (mm2)

# %% STL 읽기
stl = {p.stem: trimesh.load_mesh(p) for p in sorted((OUT / "stl").glob("*.stl"))}

# %% 크기와 아랫면 묶음 집계
report = {}
for name, m in stl.items():
    size = m.extents
    zmin = m.bounds[0][2]
    down = (m.face_normals[:, 2] < NZ_LIMIT) & (m.triangles_center[:, 2] > zmin + 0.3)
    idx = np.where(down)[0]
    groups = []
    if len(idx):
        adj = m.face_adjacency
        keep = down[adj[:, 0]] & down[adj[:, 1]]
        comps = trimesh.graph.connected_components(adj[keep], nodes=idx)
        for c in comps:
            area = float(m.area_faces[c].sum())
            if area < MIN_AREA:
                continue
            v = m.triangles[c].reshape(-1, 3)
            lo, hi = v.min(0), v.max(0)
            span = hi - lo
            groups.append(dict(area=round(area, 1), short=round(float(min(span[0], span[1])), 1),
                               long=round(float(max(span[0], span[1])), 1), z=round(float(lo[2] - zmin), 1),
                               flat=bool(span[2] < 0.05)))
    groups.sort(key=lambda g: -g["short"])
    report[name] = dict(size=[round(float(s), 1) for s in size], fits=bool(max(size[0], size[1]) <= BED),
                        volume_cm3=round(float(m.volume) / 1000, 1), watertight=bool(m.is_watertight),
                        down_area=round(float(m.area_faces[idx].sum()), 1), groups=groups)

# %% 출력
for name, r in report.items():
    print(f"{name}: {r['size']} mm, 베드 적합 {r['fits']}, 부피 {r['volume_cm3']} cm3, 닫힌 메시 {r['watertight']}, 아랫면 {r['down_area']} mm2")
    for g in r["groups"][:6]:
        print(f"   짧은 변 {g['short']:5.1f}  긴 변 {g['long']:6.1f}  높이 {g['z']:5.1f}  면적 {g['area']:7.1f}  수평면 {g['flat']}")

# %% 저장
(OUT / "printability.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
