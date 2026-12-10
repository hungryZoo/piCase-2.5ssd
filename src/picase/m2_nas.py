"""모델 2: DAS/NAS형. SSD 를 바닥에 두고 그 위 데크에 Pi 를 올린 2층 박스

구성: base (SSD 칸과 높은 벽), deck (Pi 받침과 케이블 감개), lid (윗판과 스커트)
배치: SSD 는 아래층 오른편 (SATA 어댑터가 전면 쪽, 케이블은 왼편으로 나옴),
      Pi 는 위층 오른편 뒤쪽, 위층 왼편은 남는 케이블을 감아 두는 자리
"""
from .common import *

NAME = "m2_nas"
DECK_T = 1.6
DECK_Z0 = SSD_LIFT + SSD_T + 0.7  # 데크 밑면 10.5
DECK_Z1 = DECK_Z0 + DECK_T
ZP = DECK_Z1 + H_UNDER + PI_T  # PCB 윗면 31.5
ZS = ZP - SPLIT_BELOW_PCB  # 분할선 28.9
Z_IN = ZP + H_TOP
Z_TOP = Z_IN + TOP
Z_BOT = -FLOOR
R_OUT = 4.0

X_R = PI_FACE_X + 0.5
SSD_X0 = X_R - 1.0 - SSD_L
X_F = SSD_X0 - AD_D - 1.0
Y_R = -0.5
SSD_Y0 = 2.7
DIV_Y0 = SSD_Y0 + SSD_W + 0.5
DIV_Y1 = DIV_Y0 + 1.6
Y_L = DIV_Y1 + 26.0
XO_F, XO_R, YO_R, YO_L = X_F - WALL, X_R + WALL, Y_R - WALL, Y_L + WALL
TAB_X = (-18.0, 74.0)
SPOOL_Y = 79.5  # 케이블 감개 중심
SPOOL_X = (12.0, 66.0)
SPOOL_R = 15.0


def _lips():
    segs = [
        lip_x(TAB_X[0] + 8.3, 2.7, Y_R, -1, ZS),
        lip_x(60.3, TAB_X[1] - 8.3, Y_R, -1, ZS),
        lip_x(TAB_X[0] + 8.3, TAB_X[1] - 8.3, Y_L, +1, ZS),
        lip_y(Y_R + 5.0, Y_L - 5.0, X_F, -1, ZS),
        lip_y(BAY_Y1 + 0.65, Y_L - 5.0, X_R, +1, ZS),
    ]
    return [s[0] for s in segs], [s[1] for s in segs]


def spools(z0, cy):
    """남는 케이블을 감는 고리 두 개 (윗단이 45도로 벌어져 케이블이 빠지지 않음)"""
    out = []
    for cx in SPOOL_X:
        body = cyl(cx, cy, z0 - 0.1, z0 + 9.0, 2 * SPOOL_R)
        flare = cone(cx, cy, z0 + 7.0, z0 + 8.5, 2 * SPOOL_R, 2 * SPOOL_R + 3.0) + cyl(cx, cy, z0 + 8.5, z0 + 9.0, 2 * SPOOL_R + 3.0)
        ring = (body + flare) - cyl(cx, cy, z0 - 1, z0 + 10, 2 * SPOOL_R - 3.2)
        out.append(ring)
    return out


def build():
    snap = snap_set(
        ZS,
        [(TAB_X[0], YO_R, "-y"), (TAB_X[1], YO_R, "-y"), (TAB_X[0], YO_L, "+y"), (TAB_X[1], YO_L, "+y")],
        pad="chamfer",
    )
    lips, rabbets = _lips()
    hol_add, hol_cut = holster(ZP, X_R, XO_R, Z_BOT, 0.0, DECK_Z1 + 0.5)

    # ------------------------------------------------------------ base
    shell = rbox(XO_F, XO_R, YO_R, YO_L, Z_BOT, ZS, R_OUT) - rbox(X_F, X_R, Y_R, Y_L, 0, ZS + 1, R_OUT - WALL)
    base_add = [
        shell,
        box(X_R, XO_R, BAY_Y0 + CLR, BAY_Y1 - CLR, ZS - 0.1, ZP - 0.3),  # 포트 아래 벽
        prism_yz([(Y_R - 0.1, DECK_Z0 - 3.6), (Y_R + 2.5, DECK_Z0 - 1.0), (Y_R + 2.5, DECK_Z0), (Y_R - 0.1, DECK_Z0)], -9.0, X_R + 0.1),  # 데크 받침 턱 (오른쪽)
        prism_yz([(Y_L + 0.1, DECK_Z0 - 3.6), (Y_L - 2.5, DECK_Z0 - 1.0), (Y_L - 2.5, DECK_Z0), (Y_L + 0.1, DECK_Z0)], -9.0, X_R + 0.1),  # 데크 받침 턱 (왼쪽)
        box(-10.0, X_R + 0.1, DIV_Y0, DIV_Y1, -0.1, DECK_Z0),  # SSD 칸막이 겸 데크 받침
        box(-12.0, 86.0, 12.0, 15.0, -0.1, SSD_LIFT),  # SSD 받침 리브
        box(-12.0, 86.0, 58.0, 61.0, -0.1, SSD_LIFT),
        box(10.0, 14.0, Y_R - 0.1, SSD_Y0 - 0.5, -0.1, 7.0),  # SSD 오른쪽 위치 리브
        box(60.0, 64.0, Y_R - 0.1, SSD_Y0 - 0.5, -0.1, 7.0),
        box(X_R - 0.6, X_R + 0.1, 20.0, 24.0, -0.1, 9.0),  # SSD 뒤쪽 멈춤
        box(X_R - 0.6, X_R + 0.1, 50.0, 54.0, -0.1, 9.0),
    ]
    base_add += lips + hol_add + snap["base_add"]
    # 전면 장식: 드라이브 베이 문 테두리 홈, 손잡이 홈, 통풍 슬릿
    fx0, fx1 = XO_F - 0.1, XO_F + 0.6
    def roof(z1, d, y0, y1):  # 홈 윗면을 45도로 남기는 쐐기 (수평 오버행 제거)
        return prism_xz([(XO_F - 0.2, z1 + 0.05), (XO_F + d + 0.05, z1 + 0.05), (XO_F + d + 0.05, z1 - d - 0.25)], y0, y1)

    door = cut(
        box(fx0, fx1, 5.0, Y_L - 5.5, 0.5, 25.5),
        [box(fx0 - 1, fx1 + 1, 6.0, Y_L - 6.5, 1.5, 24.5), roof(25.5, 0.6, 4.9, Y_L - 5.4), roof(1.5, 0.6, 6.0, Y_L - 6.5)],
    )
    handle = cut(box(fx0, XO_F + 1.2, 28.0, Y_L - 28.5, 16.5, 21.5), [roof(21.5, 1.2, 27.9, Y_L - 28.4)])
    deco = [door, handle]
    deco += [box(XO_F - 0.1, X_F + 0.1, y, y + 2.0, 4.0, 13.0) for y in (12 + 8.5 * i for i in range(10))]
    feet = [cyl(x, y, Z_BOT - 0.1, Z_BOT + 0.6, 10.4) for x in (XO_F + 12, XO_R - 12) for y in (YO_R + 12, YO_L - 12)]
    base = cut(fuse(base_add), hol_cut + snap["base_cut"] + deco + feet)

    # ------------------------------------------------------------ deck
    plate = cut(
        rbox(-9.5, X_R - 0.3, Y_R + 0.3, Y_L - 0.3, DECK_Z0, DECK_Z1, 2.0),
        [
            box(TAB_X[1] - 8.6, TAB_X[1] + 8.6, Y_R, Y_R + PAD + 0.4, DECK_Z0 - 1, DECK_Z1 + 1),
            box(TAB_X[1] - 8.6, TAB_X[1] + 8.6, Y_L - PAD - 0.4, Y_L, DECK_Z0 - 1, DECK_Z1 + 1),
        ],
    )
    trim = [  # 받침이 데크 밖이나 스냅 보강부 자리로 나가지 않도록 잘라 내는 범위
        box(-30, 120, Y_R - 10, Y_R + 0.3, DECK_Z0 - 1, ZP + 6),
        box(TAB_X[1] - 8.6, TAB_X[1] + 8.6, Y_R, Y_R + PAD + 0.4, DECK_Z0 - 1, ZP + 6),
    ]
    deck = cut(fuse([plate] + pi_standoffs(DECK_Z1 - 0.1, ZP) + spools(DECK_Z1, SPOOL_Y)), trim)

    # ------------------------------------------------------------ lid
    tube_add, tube_cut = pi_tubes(ZP, Z_IN)
    lshell = rbox(XO_F, XO_R, YO_R, YO_L, ZS, Z_TOP, R_OUT) - rbox(X_F, X_R, Y_R, Y_L, ZS - 1, Z_IN, R_OUT - WALL)
    vents = [box(x, x + 2.4, Y_L - 0.1, YO_L + 0.1, ZP + 4.0, ZP + 16.0) for x in range(0, 60, 8)]
    vents += [box(XO_F - 0.1, X_F + 0.1, y, y + 2.0, ZP + 6.0, ZP + 16.0) for y in (12 + 8.5 * i for i in range(10))]
    lid_cut = (
        rabbets
        + side_notches(ZP, YO_R, Y_R, ZS - 0.5)
        + rear_bay(ZP, X_R, XO_R, ZS - 0.5)
        + fan_features(Z_IN, Z_TOP, "slots")
        + tube_cut
        + vents
        + snap["lid_cut"]
    )
    lid = cut(fuse([lshell] + tube_add), lid_cut)
    lid = fuse([lid] + snap["lid_add"])

    dummies = {}
    dummies.update(dummy_pi(ZP))
    dummies.update(dummy_uturn(ZP))
    dummies.update(dummy_ssd(SSD_X0, SSD_Y0, SSD_LIFT, +1))
    dummies.update(dummy_fan(Z_IN))
    info = dict(ZP=ZP, ZS=ZS, Z_BOT=Z_BOT, Z_TOP=Z_TOP, Z_IN=Z_IN)
    return dict(name=NAME, parts=dict(base=base, deck=deck, lid=lid), dummies=dummies, info=info)
