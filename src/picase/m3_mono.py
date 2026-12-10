"""모델 3: 자유 설계 "핀 모놀리스". 낮은 받침대 위에 가로 핀을 두른 한 덩어리 덮개를 씌우는 2층 케이스

구성: base (받침대, SSD 칸, 안쪽 맞춤 벽), deck (Pi 받침과 케이블 감개), lid (핀을 두른 깊은 덮개)
배치: 모델 2 와 같은 2층 배치. 분할선이 바닥 가까이에 있어 덮개가 옆면 전체를 덮음.
      측면 포트는 벽을 PCB 에서 2.8 mm 띄운 닫힌 창, 후면 포트 아래 벽은 받침대에서 올라옴.
"""
from build123d import Axis, chamfer

from .common import *
from .m2_nas import SPOOL_X, SPOOL_R, spools

NAME = "m3_mono"
PLATE = 2.4
DECK_T = 1.6
DECK_Z0 = SSD_LIFT + SSD_T + 0.7
DECK_Z1 = DECK_Z0 + DECK_T
ZP = DECK_Z1 + H_UNDER + PI_T
ZS = 6.0  # 덮개 아래 끝 (받침대 높이)
Z_IN = ZP + H_TOP
Z_TOP = Z_IN + TOP
Z_BOT = -PLATE
R_OUT = 8.0
SIDE_GAP = 2.8  # 포트 쪽 벽 안쪽 면과 PCB 모서리 사이

# 덮개 안쪽 면
X_RI = PI_FACE_X + 0.5
Y_RI = -SIDE_GAP
# 받침대 안쪽 맞춤 벽 (덮개 안쪽 면에서 CLR 만큼 들어간 곳이 바깥 면)
WX1 = X_RI - CLR
WY0 = Y_RI + CLR
SSD_X0 = WX1 - WALL - 0.5 - SSD_L
SSD_Y0 = WY0 + WALL + 0.55
WX0 = SSD_X0 - AD_D - 1.0 - WALL
X_FI = WX0 - CLR
DIV_Y0 = SSD_Y0 + SSD_W + 0.5
DIV_Y1 = DIV_Y0 + 1.6
Y_LI = 101.0
WY1 = Y_LI - CLR
XO_F, XO_R, YO_R, YO_L = X_FI - WALL, X_RI + WALL, Y_RI - WALL, Y_LI + WALL
R_W = R_OUT - WALL - CLR  # 맞춤 벽 바깥 모서리 반경
TAB_X = (-20.0, 72.0)
SPOOL_Y = 78.6
RIDGE_P = 1.2  # 핀 돌출
RIDGE_H = 2.4
RIDGE_PITCH = 4.5
RIDGE_Z = [9.0 + RIDGE_PITCH * i for i in range(9)]


def _ridges():
    slab = rbox(XO_F - RIDGE_P, XO_R + RIDGE_P, YO_R - RIDGE_P, YO_L + RIDGE_P, 0, RIDGE_H, R_OUT + RIDGE_P)
    edges = slab.edges().group_by(Axis.Z)[0] + slab.edges().group_by(Axis.Z)[-1]
    slab = chamfer(edges, RIDGE_P - 0.02)
    ring = slab - rbox(XO_F + 0.4, XO_R - 0.4, YO_R + 0.4, YO_L - 0.4, -1, RIDGE_H + 1, R_OUT - 0.4)
    return [Pos(0, 0, z) * ring for z in RIDGE_Z]


def build():
    snap = snap_set(
        ZS,
        [(TAB_X[0], YO_R, "-y"), (TAB_X[1], YO_R, "-y"), (TAB_X[0], YO_L, "+y"), (TAB_X[1], YO_L, "+y")],
        pad=None,
        relief_top=DECK_Z1 + 0.1,
    )
    hol_add, hol_cut = holster(ZP, X_RI, XO_R, Z_BOT, 0.0, DECK_Z1 + 0.5)
    wi = (WX0 + WALL, WX1 - WALL, WY0 + WALL, WY1 - WALL)  # 맞춤 벽 안쪽 면

    # ------------------------------------------------------------ base
    hollow = rbox(wi[0], wi[1], wi[2], wi[3], -0.05, 60, 1.0)  # SSD 모서리가 닿지 않도록 안쪽 모서리는 작게
    plinth = rbox(XO_F, XO_R, YO_R, YO_L, Z_BOT, ZS, R_OUT)
    wall = rbox(WX0, WX1, WY0, WY1, ZS - 0.1, DECK_Z0, R_W)
    rim = rbox(WX0, WX1, WY0, WY1, DECK_Z0 - 0.1, DECK_Z1, R_W) - rbox(WX0 + 1.2, WX1 - 1.2, WY0 + 1.2, WY1 - 1.2, DECK_Z0 - 1, DECK_Z1 + 1, R_W - 1.2)
    shell = cut(fuse([plinth, wall]), [hollow]) + rim
    base_add = [
        shell,
        box(X_RI, XO_R, BAY_Y0 + CLR, BAY_Y1 - CLR, ZS - 0.1, ZP - 0.3),  # 후면 포트 아래 벽
        box(WX1 - 0.1, X_RI + 0.1, BAY_Y0 + CLR, BAY_Y1 - CLR, ZS - 0.1, DECK_Z1),
        box(-12.0, wi[1] + 0.1, DIV_Y0, DIV_Y1, -0.1, DECK_Z0),  # SSD 칸막이 겸 데크 받침
        box(-14.0, 84.0, 10.0, 13.0, -0.1, SSD_LIFT),  # SSD 받침 리브
        box(-14.0, 84.0, 56.0, 59.0, -0.1, SSD_LIFT),
    ]
    base_add += hol_add
    feet = [cyl(x, y, Z_BOT - 0.1, Z_BOT + 0.6, 10.4) for x in (XO_F + 14, XO_R - 14) for y in (YO_R + 14, YO_L - 14)]
    base = cut(fuse(base_add), hol_cut + snap["base_cut"] + feet)

    # ------------------------------------------------------------ deck
    dx0, dx1, dy0, dy1 = -13.5, WX1 - 1.2 - 0.15, WY0 + 1.2 + 0.15, WY1 - 1.2 - 0.15
    plate = rbox(dx0, dx1, dy0, dy1, DECK_Z0, DECK_Z1, R_W - 1.35)
    trim = [box(-30, 120, dy0 - 10, dy0, DECK_Z0 - 1, ZP + 6)]
    deck = cut(fuse([plate] + pi_standoffs(DECK_Z1 - 0.1, ZP) + spools(DECK_Z1, SPOOL_Y)), trim)

    # ------------------------------------------------------------ lid
    tube_add, tube_cut = pi_tubes(ZP, Z_IN)
    outer = rbox(XO_F, XO_R, YO_R, YO_L, ZS, Z_TOP, R_OUT)
    outer = chamfer(outer.edges().group_by(Axis.Z)[-1], 1.5)
    lshell = outer - rbox(X_FI, X_RI, Y_RI, Y_LI, ZS - 1, Z_IN, R_OUT - WALL)
    valleys = [z + RIDGE_H + 0.3 for z in RIDGE_Z[4:8]]
    vents = [box(x, x + 12.0, Y_LI - 0.1, YO_L + 0.1, z, z + 1.5) for z in valleys for x in (-26 + 15 * i for i in range(7))]
    vents += [box(XO_F - 0.1, X_FI + 0.1, y, y + 12.0, z, z + 1.5) for z in valleys for y in (10 + 15 * i for i in range(5))]
    flat = [box(1.5, 62.0, YO_R - 3.0, YO_R, ZP - 4.6, ZP + 11.5)]  # 측면 창 둘레는 핀 없이 평평하게
    lid_cut = (
        side_windows(ZP, YO_R, Y_RI)
        + flat
        + rear_bay(ZP, X_RI, XO_R, ZS - 0.5)
        + fan_features(Z_IN, Z_TOP, "rings")
        + tube_cut
        + vents
        + snap["lid_cut"]
    )
    lid = cut(fuse([lshell] + _ridges() + tube_add), lid_cut)
    lid = fuse([lid] + snap["lid_add"])

    dummies = {}
    dummies.update(dummy_pi(ZP))
    dummies.update(dummy_uturn(ZP))
    dummies.update(dummy_ssd(SSD_X0, SSD_Y0, SSD_LIFT, +1))
    dummies.update(dummy_fan(Z_IN))
    info = dict(ZP=ZP, ZS=ZS, Z_BOT=Z_BOT, Z_TOP=Z_TOP, Z_IN=Z_IN)
    return dict(name=NAME, parts=dict(base=base, deck=deck, lid=lid), dummies=dummies, info=info)
