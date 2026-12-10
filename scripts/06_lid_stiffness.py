# %% [markdown]
# 뚜껑 윗판의 처짐과 응력 비교 (선형 탄성 유한요소 해석, 2차 사면체 요소)
# - 대상: 모델 1 의 표준 뚜껑 (PLA 가정) 과 투명 PETG 전용 얇은 뚜껑 (lid_clear)
# - 구속 두 가지
#   - front_free: 스커트 아랫면 (베이스 벽 윗면에 얹히는 면) 고정. 앞쪽 가장자리는 자유 (받침 턱이 없는 처음 베이스).
#   - front_rest: 위 조건에 더해 전면 보강 턱 아랫면이 베젤 안쪽 받침 턱에 얹힌 상태 (위아래 방향만 구속).
#     받침 턱과의 틈(LEDGE_GAP)만큼은 먼저 처진 뒤에 닿으므로, 앞쪽 가장자리를 누를 때의 처짐은 이 값에 틈을 더한 것보다 작음.
# - 하중: 윗면의 지름 10 mm 원 안에 10 N (손가락으로 누르는 조건). 격자점마다 따로 계산.
# - Pi 누름 관과 SSD 누름 리브가 0.3 mm 처진 뒤 내부 부품에 닿아 받쳐 주는 효과는 넣지 않음 (처짐을 크게 보는 조건).
# - 탄성률과 항복 강도는 출력 조건에 따라 달라지는 어림값. 처짐은 탄성률에 반비례.

# %% 준비
import json
import time
from pathlib import Path

import numpy as np
from skfem import FacetBasis, LinearForm, asm

from picase import m1_rack as m1
from picase.fea import ELEM, elastic_model, solve, tet_mesh, von_mises

OUT = Path(__file__).resolve().parents[1] / "out"
BREP = OUT / "brep" / "m1_rack"
ZS, Z_TOP = m1.ZS, m1.Z_TOP
Z_REST = m1.Z_IN - m1.FRONT_H  # 전면 보강 턱 아랫면
X_REST = m1.X_F + m1.LEDGE_L  # 받침 턱 끝
CASES = dict(
    lid=dict(file="lid.brep", material="PLA", E=3000.0, nu=0.36, yield_mpa=50.0),
    lid_clear=dict(file="alt_lid_clear.brep", material="PETG", E=2000.0, nu=0.38, yield_mpa=45.0),
)
SUPPORTS = ("front_free", "front_rest")
LOAD_N = 10.0
PATCH_R = 5.0
H_MAX = 2.5  # 요소 크기 상한 (mm)
PITCH = 12.0  # 하중점 격자 간격 (mm)
FRONT_BAND = 14.0  # 앞쪽 가장자리에서 이 거리 안의 하중점을 앞 가장자리 구간으로 집계 (mm)

# %% 사면체 메시 생성
meshes = {}
for name, c in CASES.items():
    t0 = time.time()
    meshes[name] = tet_mesh(BREP / c["file"], H_MAX)
    print(f"{name}: 절점 {meshes[name].p.shape[1]}, 요소 {meshes[name].t.shape[1]}, {time.time() - t0:.1f} s")


# %% 강성 행렬 조립과 분해 (구속 조건별)
def fixed_dofs(mesh, support):
    def pick(basis):
        skirt = mesh.facets_satisfying(lambda x: np.abs(x[2] - ZS) < 1e-3, boundaries_only=True)
        dofs = basis.get_dofs(skirt).all()
        if support == "front_rest":
            rest = mesh.facets_satisfying(lambda x: (np.abs(x[2] - Z_REST) < 1e-3) & (x[0] < X_REST), boundaries_only=True)
            dofs = np.union1d(dofs, basis.get_dofs(rest).all(["u^3"]))
        return dofs

    return pick


models = {}
for name, c in CASES.items():
    for sup in SUPPORTS:
        t0 = time.time()
        models[name, sup] = elastic_model(meshes[name], c["E"], c["nu"], fixed_dofs(meshes[name], sup))
        md = models[name, sup]
        print(f"{name} {sup}: 자유도 {md['ndof']}, 구속 자유도 {md['ndof'] - len(md['free'])}, 조립과 분해 {time.time() - t0:.1f} s")


# %% 하중 벡터 (윗면의 원형 영역에 고르게 분포한 아래 방향 힘)
@LinearForm
def unit_z(v, w):
    return v.value[2]


tops = {}
for name, mesh in meshes.items():
    idx = mesh.facets_satisfying(lambda x: np.abs(x[2] - Z_TOP) < 1e-3, boundaries_only=True)
    tops[name] = (idx, mesh.p[:, mesh.facets[:, idx]].mean(axis=1))


def load_vector(name, x0, y0):
    idx, mid = tops[name]
    sel = idx[np.hypot(mid[0] - x0, mid[1] - y0) < PATCH_R]
    if len(sel) < 3:
        return None
    f = asm(unit_z, FacetBasis(meshes[name], ELEM, facets=sel, intorder=2))
    area = f.sum()
    if area < 0.5 * np.pi * PATCH_R**2:  # 구멍이나 가장자리에 걸친 점은 제외
        return None
    return -LOAD_N * f / area


# %% 하중점 격자별 처짐 (하중이 한 일에서 구한 하중 영역 평균 처짐)
bb = meshes["lid"].p
xs = np.arange(bb[0].min() + 8.0, bb[0].max() - 6.0, PITCH)
ys = np.arange(bb[1].min() + 8.0, bb[1].max() - 6.0, PITCH)
X_EDGE = float(bb[0].min())
defl = {}
for (name, sup), model in models.items():
    t0 = time.time()
    rows = []
    for x0 in xs:
        for y0 in ys:
            f = load_vector(name, x0, y0)
            if f is None:
                continue
            rows.append((float(x0), float(y0), float(f @ solve(model, f)) / LOAD_N))
    defl[name, sup] = np.array(rows)
    print(f"{name} {sup}: 하중점 {len(rows)}개, {time.time() - t0:.1f} s")

# %% 처짐 요약 (전체에서 가장 많이 처지는 점, 앞 가장자리 구간에서 가장 많이 처지는 점, 평균)
summary = {}
for (name, sup), d in defl.items():
    i = int(np.argmax(d[:, 2]))
    fr = d[d[:, 0] < X_EDGE + FRONT_BAND]
    j = int(np.argmax(fr[:, 2]))
    summary.setdefault(name, dict(material=CASES[name]["material"], E_mpa=CASES[name]["E"]))[sup] = dict(
        worst_mm=round(float(d[i, 2]), 3),
        worst_xy=[round(float(d[i, 0]), 1), round(float(d[i, 1]), 1)],
        front_worst_mm=round(float(fr[j, 2]), 3),
        front_worst_xy=[round(float(fr[j, 0]), 1), round(float(fr[j, 1]), 1)],
        mean_mm=round(float(d[:, 2].mean()), 3),
        points=int(len(d)),
    )
    print(name, sup, summary[name][sup])

# %% 가장 많이 처지는 점에 하중을 줬을 때의 등가 응력
# 최댓값은 뾰족한 안쪽 모서리 한 곳에서 나오며 요소를 줄일수록 커지는 값이라, 재료 강도와의 비교에는 상위 0.1% 를 뺀 값(p999)을 사용.
for (name, sup), model in models.items():
    c = CASES[name]
    row = summary[name][sup]
    vm, cen = von_mises(model, solve(model, load_vector(name, *row["worst_xy"])))
    k = int(np.argmax(vm))
    p999 = float(np.percentile(vm, 99.9))
    row.update(
        stress_p999_mpa=round(p999, 1),
        yield_mpa=c["yield_mpa"],
        stress_over_yield_pct=round(100.0 * p999 / c["yield_mpa"], 0),
        stress_corner_mpa=round(float(vm[k]), 1),
        stress_corner_at=[round(float(v), 1) for v in cen[:, k]],
    )
    print(name, sup, row)

# %% 저장
result = dict(load_N=LOAD_N, patch_d_mm=2 * PATCH_R, h_max_mm=H_MAX, front_band_mm=FRONT_BAND, ledge_gap_mm=m1.LEDGE_GAP, summary=summary,
              deflection={f"{n}:{s}": np.round(v, 3).tolist() for (n, s), v in defl.items()})
(OUT / "lid_stiffness.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
