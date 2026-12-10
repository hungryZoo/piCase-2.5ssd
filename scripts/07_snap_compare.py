# %% [markdown]
# 스냅 끼움 강성 비교 (선형 탄성 유한요소 해석, 2차 사면체 요소)
# - 대상: 모델 1 의 뚜껑 (처음 설계와 조임을 높인 설계, 표준과 투명 PETG 전용, 슬릿 길이를 바꾼 표준 뚜껑), 끼움 시험 조각,
#   사용자가 끼움 느낌이 알맞다고 한 예시 케이스 (Pi4 SSD Case, 뚜껑 탭의 세모 돌기가 베이스 벽 안쪽 홈에 걸리는 방식)
# - 방법: 걸쇠 자리마다 옆 방향 힘 1 N 을 따로 주어 밀림 행렬(mm/N)을 구하고, 뚜껑 쪽과 베이스 쪽을 더한 뒤
#   모든 걸쇠가 걸림 깊이만큼 벌어지는 조건의 자리별 힘을 구함 (뚜껑을 똑바로 들어 올릴 때 걸쇠가 턱을 넘는 순간).
# - 구속: 강체 운동 6개만 막음 (윗면 또는 밑면의 꼭짓점 세 개). 손으로 잡는 힘과 내부 부품의 받침은 넣지 않음.
# - 분리 힘: 옆 방향 힘 합계 × (마찰 계수 + tan 45도) / (1 - 마찰 계수 × tan 45도). 끼움 힘은 끼움 경사각으로 같은 식.
# - 걸쇠 모서리가 출력에서 둥글어지는 영향은 넣지 않은 값이므로 실제 힘은 이보다 작음. 설계끼리의 비교에 사용.
# - 예시 케이스 파일은 저장소 밖(REF_DIR)에 있음. 없으면 예시 케이스 셀은 건너뜀.

# %% 준비
import json
import math
import time
from pathlib import Path

import numpy as np
from build123d import export_brep, import_step

from picase import m1_rack as m1
from picase.common import HOOK, LEAD_DEG, POCKET_CLR, SLIT, TAB_EXT, TAB_T, TAB_W
from picase.fea import elastic_model, facets_in_box, pin_321, solve, tet_mesh, unit_force, von_mises

OUT = Path(__file__).resolve().parents[1] / "out"
BREP = OUT / "brep" / "m1_rack"
WORK = OUT / "snap"
WORK.mkdir(parents=True, exist_ok=True)
REF_DIR = Path.home() / "Downloads" / "pi4-ssd-case-model_files"
E_MPA = dict(PLA=3000.0, PETG=2000.0)
E0, NU, MU = E_MPA["PLA"], 0.36, 0.3
H_MAX, H_TAB = 2.5, 0.8
ENGAGE = HOOK - POCKET_CLR  # 모델 1: 걸쇠가 걸림 턱을 넘을 때 옆으로 밀리는 양


def cam(deg):
    """경사면(수직 기준 각도)에서 옆 방향 힘을 뚜껑을 밀거나 당기는 힘으로 바꾸는 배수"""
    t = math.tan(math.radians(deg))
    return (MU + t) / (1.0 - MU * t)


# %% 모델 1 의 뚜껑 변형 (처음 설계: 유격 0.4, 탭 두께 1.8, 슬릿 16 mm, 가로 보 없음)
OLD = dict(seat_pre=-0.4, arm_t=TAB_T, tab_l=24.0, slit_end=SLIT, beams=())
variants = dict(lid_old=m1.make_lid(**OLD), clear_old=m1.make_lid(clear=True, **OLD))
# 슬릿 길이 민감도: 탭 길이(SNAP_L) 를 기본 11 에서 14, 18 로 늘린 표준 뚜껑 (늘릴수록 느슨). 슬릿 길이는 탭 길이 - 8 mm.
TAB_L_ALT = (14.0, 18.0)
variants.update({f"lid_l{int(v)}": m1.make_lid(tab_l=v) for v in TAB_L_ALT})
for name, part in variants.items():
    export_brep(part, str(WORK / f"{name}.brep"))

# %% 모델 1 의 하중 자리 (걸쇠와 걸림 턱. 벽 외면에서 안쪽으로 잰 깊이로 상자를 잡음)
def m1_boxes(d0, d1, z0, z1, half):
    rows = []
    for tx, yo, normal in m1.SPOTS:
        s = -1.0 if normal == "-y" else 1.0  # 바깥 방향 부호
        ya, yb = sorted((yo - s * d0, yo - s * d1))
        rows.append(((tx - half, tx + half, ya, yb, z0, z1), s))
    return rows


zt = m1.ZS - TAB_EXT
HOOK_BOX = m1_boxes(TAB_T + 0.01, TAB_T + HOOK + 0.01, zt + 0.5, zt + 4.5, TAB_W / 2 + 0.05)  # 걸쇠 면
CATCH_BOX = m1_boxes(TAB_T + POCKET_CLR + 0.01, TAB_T + POCKET_CLR + 1.24, zt + 2.7, zt + 4.1, TAB_W / 2 + 0.4)  # 걸림 턱 아랫면
TAB_ZONE = m1_boxes(0.0, 4.0, zt - 1.0, m1.Z_TOP, 8.0)  # 요소를 잘게 나누는 구간
FRONT = [0, 2]  # 끼움 시험 조각에 들어 있는 앞쪽 탭 두 곳

# %% 예시 케이스의 하중 자리 (단면에서 잰 값: 탭 폭 10, 두께 2.0, 세모 돌기 높이 1.0, 위아래 면 45도, 틈 0)
REF_TABS = [(-1.0, -42.5), (-1.0, 42.5), (1.0, -37.5), (1.0, 37.5)]  # (끝 벽 부호, 탭 중심 y)
REF_ENGAGE = 1.0
REF_BOX = [((min(s * 68.41, s * 69.45), max(s * 68.41, s * 69.45), yc - 5.05, yc + 5.05, 10.35, 12.45), s) for s, yc in REF_TABS]
REF_ZONE = [((min(s * 62.0, s * 70.5), max(s * 62.0, s * 70.5), yc - 9.0, yc + 9.0, -0.5, 25.5), s) for s, yc in REF_TABS]
has_ref = REF_DIR.exists()
if has_ref:
    for key in ("Base", "Lid"):
        export_brep(import_step(str(REF_DIR / f"Pi4 SSD Case {key}.step")), str(WORK / f"ref_{key.lower()}.brep"))

# %% 해석 대상 목록
# axis: 힘 방향 좌표축, sign: 바깥 방향 부호에 곱하는 값 (+1 바깥으로, -1 안쪽으로), pin_z: 강체 운동을 막는 면의 높이
def job(file, boxes, zone, axis, sign, pin_z):
    return dict(file=file, boxes=boxes, zone=zone, axis=axis, sign=sign, pin_z=pin_z)


jobs = dict(
    lid_old=job(WORK / "lid_old.brep", HOOK_BOX, TAB_ZONE, 1, +1.0, m1.Z_TOP),
    lid_new=job(BREP / "lid.brep", HOOK_BOX, TAB_ZONE, 1, +1.0, m1.Z_TOP),
    clear_old=job(WORK / "clear_old.brep", HOOK_BOX, TAB_ZONE, 1, +1.0, m1.Z_TOP),
    clear_new=job(BREP / "alt_lid_clear.brep", HOOK_BOX, TAB_ZONE, 1, +1.0, m1.Z_TOP),
    fit_test=job(BREP / "extra_fit_test.brep", [HOOK_BOX[i] for i in FRONT], [TAB_ZONE[i] for i in FRONT], 1, +1.0, m1.Z_TOP),
    fit_test_clear=job(BREP / "extra_fit_test_clear.brep", [HOOK_BOX[i] for i in FRONT], [TAB_ZONE[i] for i in FRONT], 1, +1.0, m1.Z_TOP),
    base=job(BREP / "base.brep", CATCH_BOX, TAB_ZONE, 1, -1.0, m1.Z_BOT),
)
for v in TAB_L_ALT:
    jobs[f"lid_l{int(v)}"] = job(WORK / f"lid_l{int(v)}.brep", HOOK_BOX, TAB_ZONE, 1, +1.0, m1.Z_TOP)
if has_ref:
    jobs["ref_lid"] = job(WORK / "ref_lid.brep", REF_BOX, REF_ZONE, 0, -1.0, 25.0)
    jobs["ref_base"] = job(WORK / "ref_base.brep", REF_BOX, REF_ZONE, 0, +1.0, 0.0)

# %% 메시, 강성 행렬, 걸쇠 자리별 단위 하중 풀이와 밀림 행렬 (PLA 탄성률 기준. 밀림은 탄성률에 반비례)
res = {}
for name, jb in jobs.items():
    t0 = time.time()
    mesh = tet_mesh(jb["file"], H_MAX, refine=[(b, H_TAB) for b, _ in jb["zone"]])
    model = elastic_model(mesh, E0, NU, lambda basis, z=jb["pin_z"], m=mesh: pin_321(m, basis, z))
    forces = []
    for box, s in jb["boxes"]:
        d = np.zeros(3)
        d[jb["axis"]] = s * jb["sign"]
        forces.append(unit_force(mesh, facets_in_box(mesh, box), d))
    us = [solve(model, f) for f in forces]
    C = np.array([[float(fi @ uj) for uj in us] for fi in forces])
    res[name] = dict(model=model, us=us, C=C)
    print(f"{name}: 자유도 {model['ndof']}, 자리별 단독 밀림 {np.round(np.diag(C), 3)} mm/N, {time.time() - t0:.0f} s")

# %% 모든 걸쇠가 걸림 깊이만큼 벌어질 때의 자리별 힘, 분리와 끼움 힘, 변형률
# 변형률은 등가 응력 / 탄성률. 하중을 직접 준 걸쇠 둘레는 빼고, 요소 상위 0.1% 를 뺀 값(p999)과 최댓값을 함께 기록.
# 최댓값은 모서리 한 점에서 나오고 요소 크기에 따라 달라지므로 설계끼리의 비교에는 p999 를 사용.
def strain_of(part, F, scale, skip):
    r = res[part]
    u = sum(Fi * ui for Fi, ui in zip(F, r["us"])) * scale
    vm, cen = von_mises(r["model"], u)
    keep = np.ones(len(vm), dtype=bool)
    for x0, x1, y0, y1, z0, z1 in skip:
        keep &= ~((cen[0] > x0) & (cen[0] < x1) & (cen[1] > y0) & (cen[1] < y1) & (cen[2] > z0) & (cen[2] < z1))
    eps = vm / E0 * 100.0
    k = int(np.argmax(np.where(keep, eps, 0.0)))
    return dict(p999_pct=round(float(np.percentile(eps[keep], 99.9)), 2), max_pct=round(float(eps[k]), 2), max_at=[round(float(c), 1) for c in cen[:, k]])


def grow(box, m):
    return (box[0] - m, box[1] + m, box[2] - m, box[3] + m, box[4] - m, box[5] + m)


def evaluate(lid, base, engage, material, lead_deg, idx=None, base_material=None):
    s_l = E0 / E_MPA[material]
    s_b = E0 / E_MPA[base_material or material]
    Cb = res[base]["C"] if idx is None else res[base]["C"][np.ix_(idx, idx)]
    C = res[lid]["C"] * s_l + Cb * s_b
    F = np.linalg.solve(C, np.full(len(C), engage))
    boxes = [b for b, _ in jobs[lid]["boxes"]]
    row = dict(
        material=material,
        engage_mm=engage,
        side_force_N=[round(float(f), 1) for f in F],
        stiffness_N_per_mm=[round(float(f / engage), 1) for f in F],
        pull_total_N=round(float(F.sum() * cam(45.0)), 0),
        push_total_N=round(float(F.sum() * cam(lead_deg)), 0),
        lid_strain=strain_of(lid, F, s_l, [grow(b, 1.0) for b in boxes]),
    )
    if idx is None and base.startswith("ref"):
        row["base_strain"] = strain_of(base, F, s_b, [grow(b, 1.0) for b in boxes])
    return row


# 모델 1 의 베이스는 PLA 로 출력한 것을 그대로 쓰는 조건 (뚜껑 재료만 바뀜)
table = dict(
    lid_old_PLA=evaluate("lid_old", "base", ENGAGE, "PLA", LEAD_DEG),
    lid_new_PLA=evaluate("lid_new", "base", ENGAGE, "PLA", LEAD_DEG),
    lid_new_PETG=evaluate("lid_new", "base", ENGAGE, "PETG", LEAD_DEG, base_material="PLA"),
    clear_old_PETG=evaluate("clear_old", "base", ENGAGE, "PETG", LEAD_DEG, base_material="PLA"),
    clear_new_PETG=evaluate("clear_new", "base", ENGAGE, "PETG", LEAD_DEG, base_material="PLA"),
    clear_new_PLA=evaluate("clear_new", "base", ENGAGE, "PLA", LEAD_DEG),
    fit_test_PLA=evaluate("fit_test", "base", ENGAGE, "PLA", LEAD_DEG, idx=FRONT),
    fit_test_clear_PETG=evaluate("fit_test_clear", "base", ENGAGE, "PETG", LEAD_DEG, idx=FRONT, base_material="PLA"),
)
for v in TAB_L_ALT:
    table[f"lid_l{int(v)}_PLA"] = evaluate(f"lid_l{int(v)}", "base", ENGAGE, "PLA", LEAD_DEG)
if has_ref:
    table["ref_PLA"] = evaluate("ref_lid", "ref_base", REF_ENGAGE, "PLA", 45.0)
    table["ref_PETG"] = evaluate("ref_lid", "ref_base", REF_ENGAGE, "PETG", 45.0)
for k, v in table.items():
    print(k, v)

# %% 저장
result = dict(E_mpa=E_MPA, mu=MU, h_max_mm=H_MAX, h_tab_mm=H_TAB, table=table,
              single_mm_per_N={k: np.round(np.diag(v["C"]), 4).tolist() for k, v in res.items()})
(OUT / "snap_compare.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
