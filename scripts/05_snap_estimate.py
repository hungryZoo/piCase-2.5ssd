# %% [markdown]
# 스냅 탭의 변형률과 끼움, 분리 힘 추정 (외팔보 근사, 공통 기본 치수 기준: 모델 2, 3 에 해당)
# - 탭은 분할선 아래(포켓에 들어가는 구간)가 TAB_T, 분할선 위가 ARM_T 인 두 단 외팔보로 계산.
# - 뚜껑 스커트와 윗판이 함께 휘는 양은 넣지 않으므로 힘이 실제보다 크게 나옴.
#   모델 1 의 처음 설계는 유한요소 해석(scripts/07_snap_compare.py) 값이 이 근사의 절반이었음.
# - 모델 1 은 슬릿 길이와 가로 보가 달라 07 의 해석 값을 사용.
# - 재료 물성은 출력 조건에 따라 달라지므로 값은 어림값.

# %% 준비
import json
import math
from pathlib import Path

from picase.common import ARM_T, CATCH_TOP, HOOK, LEAD_DEG, POCKET_CLR, RET_DEG, SEAT_PRE, TAB_EXT, TAB_L, TAB_T, TAB_W

OUT = Path(__file__).resolve().parents[1] / "out"
E = dict(PLA=3000.0, PETG=2000.0)  # 굽힘 탄성률 (MPa, 적층 방향 영향은 미반영)
MU = 0.3  # 마찰 계수 가정
N_TAB = 4

# %% 형상에서 정해지는 값
engage = HOOK - POCKET_CLR  # 걸쇠가 걸림 턱과 겹치는 깊이 = 끼울 때 탭이 휘는 양
rise = HOOK / math.tan(math.radians(LEAD_DEG))
below = 0.6 + 0.15 + POCKET_CLR + SEAT_PRE  # 탭 아래 끝에서 걸쇠 경사 시작까지
arm = TAB_L - below - rise  # 탭 뿌리에서 걸쇠 꼭대기까지
arm_thin = TAB_EXT - below - rise  # 그 가운데 분할선 아래 구간 (두께 TAB_T)
i_thin = TAB_W * TAB_T**3 / 12
i_thick = TAB_W * ARM_T**3 / 12
flex = (arm_thin**3 / i_thin + (arm**3 - arm_thin**3) / i_thick) / 3  # 힘 1 N, 탄성률 1 MPa 일 때의 휨 (mm)
strain_per_force = max(arm * ARM_T / (2 * i_thick), arm_thin * TAB_T / (2 * i_thin))  # 탄성률 1 MPa, 힘 1 N 기준

# %% 힘 추정
rows = {}
for name, e in E.items():
    p = engage * e / flex  # 걸쇠를 engage 만큼 미는 힘 (N)
    push = p * (MU + math.tan(math.radians(LEAD_DEG))) / (1 - MU * math.tan(math.radians(LEAD_DEG)))
    pull = p * (MU + math.tan(math.radians(RET_DEG))) / (1 - MU * math.tan(math.radians(RET_DEG)))
    rows[name] = dict(deflect_N=round(p, 1), push_total_N=round(push * N_TAB, 1), pull_total_N=round(pull * N_TAB, 1))
strain = strain_per_force * engage / flex  # 탄성률과 무관

# %% 출력과 저장
result = dict(engage_mm=round(engage, 2), seat_pre_mm=SEAT_PRE, arm_mm=round(arm, 1), arm_t_mm=ARM_T, strain_pct=round(strain * 100, 2),
              catch_top_mm=CATCH_TOP, force=rows)
print(json.dumps(result, indent=1, ensure_ascii=False))
(OUT / "snap_estimate.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
