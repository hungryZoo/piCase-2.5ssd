"""서버랙형 케이스. Pi 와 SSD 를 같은 높이에 나란히 배치한 1U 높이 케이스

구성: base (바닥, 낮은 벽, 전면 베젤, 귀 끼움 기둥), lid (윗판과 깊은 스커트),
      ear_l, ear_r (탈착식 랙 귀), slot_cover (귀를 뺐을 때 끼움 홈을 메우는 덮개, 2개 출력),
      lid_clear (투명 PETG 전용 얇은 뚜껑. lid 대신 사용)
배치: Pi 는 뒤쪽 오른편 (USB, 이더넷이 후면), SSD 는 왼편 (SATA 어댑터가 전면 쪽)
보드: Raspberry Pi 4 와 Pi 5 공용 (후면 개구, HDMI 개구, U자 젠더 자리가 두 보드의 커넥터 위치를 모두 덮음)
귀: 베젤 양 끝 뒤 기둥의 세로 도브테일 홈에 위에서 끼움. 뚜껑 윗판이 홈 위를 막아 빠지지 않음.
    귀를 빼면 옆면에 튀어나온 부분이 없어 옆으로 세워서 사용 가능.
"""
import math

from .common import *

NAME = "m1_rack"
ZP = derived("zp", H_UNDER + PI_T, "PCB 윗면 높이")  # 19.4
ZS = derived("zs", ZP - SPLIT_BELOW_PCB, "분할선 높이 (베이스 벽 윗면)")  # 16.8
H_EXT = param("h_ext", 44.45, "케이스 바깥 높이 (1U)")
Z_BOT = derived("z_bot", -FLOOR, "바닥 아랫면 높이")
Z_TOP = derived("z_top", Z_BOT + H_EXT, "뚜껑 윗면 높이")
Z_IN = derived("z_in", Z_TOP - TOP, "표준 뚜껑 윗판 안쪽 면 높이")

X_R = derived("x_r", PI_FACE_X + 0.5, "후면 벽 안쪽 면의 x")
IN_LEN = param("in_len", 120.5, "내부 길이 (전면 베젤 안쪽 면에서 후면 벽 안쪽 면까지)")
X_F = derived("x_f", X_R - IN_LEN, "전면 베젤 안쪽 면의 x")
Y_R = param("y_r", -0.5, "포트 쪽 벽 안쪽 면의 y")
DIV_Y0 = param("div_y0", 58.0, "Pi 칸과 SSD 칸 사이 칸막이의 y 시작")
DIV_Y1 = param("div_y1", 59.6, "칸막이의 y 끝")
SSD_X0 = derived("ssd_x0", X_R - 1.0 - SSD_L, "SSD 의 어댑터 쪽 끝 x")
SSD_Y0 = derived("ssd_y0", DIV_Y1 + 0.5, "SSD 의 칸막이 쪽 옆면 y")
Y_L = derived("y_l", SSD_Y0 + SSD_W + 0.5 + 3.05, "왼쪽 벽 안쪽 면의 y")
XO_R = derived("xo_r", X_R + WALL, "후면 벽 외면의 x")
YO_R = derived("yo_r", Y_R - WALL, "포트 쪽 벽 외면의 y")
YO_L = derived("yo_l", Y_L + WALL, "왼쪽 벽 외면의 y")
BEZEL_T = param("bezel_t", 3.2, "전면 베젤 두께")
EAR = param("ear_w", 12.0, "랙 귀가 옆으로 나온 폭")
TAB_X = (param("tab_x1", -10.0, "앞쪽 스냅 탭 중심 x"), param("tab_x2", 74.0, "뒤쪽 스냅 탭 중심 x"))
SSD_TOP = derived("ssd_top", SSD_LIFT + SSD_T, "SSD 윗면 높이")

# 팬 나사 머리 매립 (윗면 밖으로 나오지 않게)
FAN_XY1 = (param("fan_x", FAN_XY[0] - 2.5, "팬 중심 x"), param("fan_y", FAN_XY[1], "팬 중심 y"))  # 나사가 카메라(CSI) 커넥터 위에 오지 않도록 SD 쪽으로 2.5 이동
FAN_RECESS = param("fan_recess", 2.6, "팬 나사 머리 자리 깊이")
FAN_HEAD_D = param("fan_head_d", 7.0, "팬 나사 머리 자리 지름")
FAN_PAD = param("fan_pad_t", 2.2, "윗판 안쪽의 팬 받침 두께 (머리 자리 아래 살 1.6 확보)")
FAN_PAD_W = param("fan_pad_w", 35.0, "팬 받침 한 변 (머리 자리 둘레에 살 2 mm)")

# 투명 PETG 전용 얇은 뚜껑 (lid_clear). 바깥 면과 베이스 맞물림 치수는 표준 뚜껑과 같음
C_TOP = param("c_top_t", 1.2, "투명 뚜껑: 윗판 두께 (0.2 mm 층 6개, 0.3 mm 층 4개)")
C_WALL = derived("c_wall", TAB_T, "투명 뚜껑: 스커트 두께")  # 스커트 두께 1.8 (스냅 탭 두께와 같게 해서 탭 뿌리에 단차가 없게 함)
C_FIN_T = param("c_fin_t", 1.6, "투명 뚜껑: SSD 누름 리브 두께")
C_RIB_T = param("c_rib_t", 1.2, "투명 뚜껑: 윗판 보강 리브 두께")
C_RIB_H = param("c_rib_h", 8.0, "투명 뚜껑: 윗판 보강 리브 높이 (윗판 안쪽 면 기준)")
C_FRONT_T = param("c_front_t", 4.0, "투명 뚜껑: 전면 보강 턱 두께")  # (앞쪽 가장자리는 벽이 받치지 않아 가장 많이 처지는 자리)
C_RIB_X = (PI_HOLES[0][0], PI_HOLES[1][0])  # y 방향 리브의 x 위치 (Pi 누름 관 4개를 지남)
C_RIB_Y = ((DIV_Y0 + DIV_Y1) / 2, 96.0)  # x 방향 리브의 y 위치 (칸막이 위, SSD 칸 가운데)
C_ARM_T = param("c_arm_t", 2.6, "투명 뚜껑: 분할선 위쪽 스냅 탭 두께")  # (PETG 는 PLA 보다 무르므로 표준 뚜껑의 2.4 보다 두껍게, 스커트 안쪽에 덧살)

# 스냅 탭 자리 (벽 외면 위 중심, 바깥 방향)
SPOTS = [(TAB_X[0], YO_R, "-y"), (TAB_X[1], YO_R, "-y"), (TAB_X[0], YO_L, "+y"), (TAB_X[1], YO_L, "+y")]

# 뚜껑 앞 가장자리 받침 턱 (베젤 안쪽 면에서 나와 뚜껑 전면 보강 턱 아랫면을 받침)
FRONT_H = param("front_h", 4.5, "뚜껑 전면 보강 턱이 표준 윗판 안쪽 면에서 내려오는 깊이")
LEDGE_GAP = param("ledge_gap", 0.15, "받침 턱 윗면과 뚜껑 전면 보강 턱 아랫면 사이 틈")
LEDGE_L = param("ledge_l", 2.4, "받침 턱이 베젤 안쪽 면에서 나온 길이")
LEDGE_LAND = param("ledge_land", 0.4, "받침 턱 끝의 수직 면 높이 (그 아래는 45도)")
VENT_FLAT = param("vent_flat", 5.0, "전면 통풍구 육각형의 맞변 거리")
VENT_PITCH = param("vent_pitch", 6.6, "전면 통풍구 중심 간격 (구멍 사이 살 = 간격 - 맞변 거리)")
LEDGE_Z = derived("ledge_z", Z_IN - FRONT_H - LEDGE_GAP, "받침 턱 윗면 높이")

# 스냅 조임 (뚜껑 쪽 치수). 끼움 느낌이 알맞다고 한 예시 케이스와의 강성 비교로 정한 값 (scripts/06_snap_compare.py)
SNAP_L = param("snap_l", 11.0, "스냅 탭 휨 길이 (분할선 아래 길이 tab_ext 를 뺀 만큼이 슬릿 길이)")  # 탭 휨 길이: 분할선 위 슬릿 3 mm (처음 설계는 24, 슬릿 16 mm). 14 는 분리 힘 약 3/4, 18 은 약 1/2 (scripts/06_snap_compare.py)
C_SNAP_L = param("c_snap_l", 11.0, "투명 뚜껑: 스냅 탭 휨 길이")  # 슬릿 3 mm
# 가로 보 (x 중심, 아래 끝 z): 앞쪽 탭 바로 앞과 뒤쪽 탭 바로 앞. 아래 끝은 내부 부품 위로 여유를 둔 높이
BEAMS = ((-17.5, 24.0), (64.5, 30.0))
BEAM_HAUNCH = param("beam_haunch", 6.0, "가로 보 양 끝 덧살의 한 변")
FIN_T = param("fin_t", 2.0, "표준 뚜껑: SSD 누름 리브와 가로 보 두께")
FRONT_T = param("front_t", 2.4, "표준 뚜껑: 전면 보강 턱 두께")
C_BEAMS = ((-17.5, 24.0), (C_RIB_X[1], 30.0))  # 투명 뚜껑은 뒤쪽 보를 기존 윗판 리브 자리에 겹쳐 리브 줄 수를 늘리지 않음

# 끼움 시험 조각 (뚜껑에서 앞쪽 탭 한 쌍이 들어가는 구간만 잘라낸 띠)
FIT_X = (-19.9, -0.5)  # 뒤쪽 끝은 Pi 누름 관(x = -0.3 부터)에 걸리지 않는 자리

# 탈착식 귀
POST_L = param("post_l", 10.0, "귀 끼움 기둥 길이 (베젤 뒤, x 방향)")
POST_IN = derived("post_in", PAD, "귀 끼움 기둥이 벽 안쪽으로 두꺼워지는 양")
POST_X1 = derived("post_x1", X_F + POST_L, "귀 끼움 기둥 뒤쪽 끝 x")
POST_Z1 = derived("post_z1", Z_IN - CLR, "귀 끼움 기둥 윗면 높이 (뚜껑 윗판 바로 아래)")
SLOT_XC = derived("slot_xc", X_F + POST_L / 2, "귀 끼움 홈 중심 x")
SLOT_N = param("slot_n", 2.0, "귀 끼움 홈 입구 반폭")
SLOT_D = param("slot_d", 2.4, "귀 끼움 홈 깊이")
SLOT_TAN = math.tan(math.radians(30.0))  # 도브테일 옆면 기울기 (깊이 방향 기준 30도)
SLOT_Z0 = derived("slot_z0", Z_BOT + 6.0, "귀 끼움 홈 아래 끝 높이 (막힘)")
EAR_CLR = param("ear_clr", 0.2, "귀와 본체 사이 틈")
FLANGE_T = param("flange_t", 2.6, "귀의 옆판 두께")
SIDES = ((YO_R, -1), (YO_L, +1))  # (벽 외면 y, 바깥 방향 부호)


def _dove(y_o, s, d0, d1, off, z0, z1):
    """도브테일 단면 기둥. d: 벽 외면에서 안쪽으로 잰 깊이, off: 반폭을 줄이는 양 (끼움 틈)"""

    def pt(sign, d):
        return (SLOT_XC + sign * (SLOT_N - off + d * SLOT_TAN), y_o - s * d)

    return prism_xy([pt(-1, d0), pt(+1, d0), pt(+1, d1), pt(-1, d1)], z0, z1)


def _slot(y_o, s):
    """기둥 외면의 세로 홈 (위가 열림)과 입구 모따기"""
    with feat("귀 끼움 홈"):
        cuts = [_dove(y_o, s, -0.1, SLOT_D, 0.0, SLOT_Z0, POST_Z1 + 1.0)]
        ya, yb = sorted((y_o + s * 0.1, y_o - s * SLOT_D))
        for sg in (-1, 1):
            xa = SLOT_XC + sg * (SLOT_N - 0.05)
            xb = SLOT_XC + sg * (SLOT_N + 0.6)
            cuts.append(prism_xz([(xa, POST_Z1 + 0.05), (xb, POST_Z1 + 0.05), (xa, POST_Z1 - 0.6)], ya, yb))
    return cuts


def _ear(y_o, s):
    """랙 귀 한 개: 베젤과 같은 면의 앞판, 기둥 옆에 붙는 옆판, 홈에 들어가는 혀"""
    x0, x1 = X_F - BEZEL_T, X_F
    ya, yb = sorted((y_o + s * EAR_CLR, y_o + s * EAR))
    fa, fb = sorted((y_o + s * EAR_CLR, y_o + s * (EAR_CLR + FLANGE_T)))
    with feat("귀 판"):
        plate = box(x0, x1, ya, yb, Z_BOT, Z_TOP)
        flange = box(x0, POST_X1 - 0.5, fa, fb, Z_BOT, Z_TOP)
    zt0, zt1 = SLOT_Z0 + 0.2, POST_Z1 + 0.1
    d_end = SLOT_D - EAR_CLR
    with feat("귀 혀"):
        tongue = _dove(y_o, s, -EAR_CLR - 0.1, d_end, EAR_CLR, zt0, zt1)
    # 혀 아래 끝은 45도 (세워서 출력할 때 허공에서 시작하지 않도록)
    dq = d_end + 0.3
    with feat("귀 혀 아래 경사"):
        ramp = prism_yz(
            [
                (y_o + s * EAR_CLR, zt0 - 0.1),
                (y_o - s * dq, zt0 - 0.1),
                (y_o - s * dq, zt0 - 0.1 + dq + EAR_CLR),
            ],
            SLOT_XC - 5.0,
            SLOT_XC + 5.0,
        )
    yc = y_o + s * (EAR / 2 + 0.4)
    holes = []
    with feat("랙 나사 구멍"):
        for zc in (Z_BOT + 11.0, Z_TOP - 11.0):
            holes += [
                cyl_x(yc - 1.2, zc, x0 - 0.5, x1 + 0.5, 4.6),
                cyl_x(yc + 1.2, zc, x0 - 0.5, x1 + 0.5, 4.6),
                box(x0 - 0.5, x1 + 0.5, yc - 1.2, yc + 1.2, zc - 2.3, zc + 2.3),
            ]
    return cut(fuse([plate, flange, cut(tongue, [ramp])]), holes)


def _cover(y_o, s):
    """귀를 뺐을 때 홈을 메우는 덮개 (바깥 면이 벽 외면과 같은 면, 위쪽에 손톱 홈)"""
    zt1 = POST_Z1 + 0.1
    with feat("홈 덮개"):
        body = _dove(y_o, s, 0.0, SLOT_D - EAR_CLR, EAR_CLR, SLOT_Z0 + 0.2, zt1)
    ya, yb = sorted((y_o + s * 0.1, y_o - s * 0.8))
    with feat("손톱 홈"):
        nail = box(SLOT_XC - 5.0, SLOT_XC + 5.0, ya, yb, zt1 - 4.0, zt1 - 3.0)
    return cut(body, [nail])


def _bezel():
    x0, x1 = X_F - BEZEL_T, X_F
    with feat("전면 베젤"):
        plate = box(x0, x1, YO_R, YO_L, Z_BOT, Z_TOP)
    # 받침 턱: 귀 끼움 기둥 사이 전체 폭. 단면은 윗면이 수평이고 밑면이 45도
    with feat("뚜껑 받침 턱"):
        ledge = prism_xz(
            [
                (x1 - 0.1, LEDGE_Z),
                (x1 + LEDGE_L, LEDGE_Z),
                (x1 + LEDGE_L, LEDGE_Z - LEDGE_LAND),
                (x1 - 0.1, LEDGE_Z - LEDGE_LAND - LEDGE_L - 0.1),
            ],
            Y_R + POST_IN - 0.1,
            Y_L - POST_IN + 0.1,
        )
    cuts, through = [], []
    flat, pitch = VENT_FLAT, VENT_PITCH  # 구멍 사이 살 1.6
    dy = pitch * math.sqrt(3) / 2
    for i in range(24):
        y = 4.5 + i * dy
        if y > Y_L - 3.0 or 54.0 < y < 64.5:
            continue
        for j in range(5):
            z = 4.3 + j * pitch + (pitch / 2 if i % 2 else 0)
            with feat("전면 통풍구"):
                cuts.append(hex_x(y, z, x0 - 0.5, x1 + 0.5, flat))
            if z + flat / 2 > LEDGE_Z - LEDGE_LAND - LEDGE_L:  # 받침 턱 높이에 걸치는 구멍은 턱까지 관통 (통풍 면적 유지)
                with feat("받침 턱 통풍구"):
                    through.append(hex_x(y, z, x1 - 0.5, x1 + LEDGE_L + 0.5, flat))
    return fuse([cut(plate, cuts), cut(ledge, through)])


def _lips():
    segs = []
    for a, b in ((POST_X1 + 0.5, TAB_X[0] - 8.3), (TAB_X[0] + 8.3, 2.7), (60.3, TAB_X[1] - 8.3), (TAB_X[1] + 8.3, X_R - 0.3)):
        segs.append(lip_x(a, b, Y_R, -1, ZS))
    for a, b in ((POST_X1 + 0.5, TAB_X[0] - 8.3), (TAB_X[0] + 8.3, TAB_X[1] - 8.3), (TAB_X[1] + 8.3, X_R - 0.3)):
        segs.append(lip_x(a, b, Y_L, +1, ZS))
    segs.append(lip_y(BAY_Y1 + 0.65, Y_L - 0.3, X_R, +1, ZS))
    return [s[0] for s in segs], [s[1] for s in segs]


def _lid(snap, rabbets, top=TOP, wall=WALL, fin_t=FIN_T, fin_x=(24.0, 56.0), front_t=FRONT_T, grid=None, beams=()):
    """뚜껑 한 개. 기본 인자는 표준 뚜껑.

    top, wall 을 줄이면 바깥 면은 그대로이고 안쪽 면이 바깥으로 이동.
    베이스와 맞물리는 턱 자리, 스냅 탭, 팬 받침 아랫면(팬 위치), 귀 끼움 기둥 위의 막음 면 높이는 표준 뚜껑과 같게 유지.
    grid: 윗판 보강 리브 dict(x=y 방향 리브의 x 위치, y=x 방향 리브의 y 위치, t=두께, h=높이)
    beams: 가로 보 [(x 중심, 아래 끝 z)]. 양쪽 스커트를 윗판 아래에서 이어 스냅 탭을 밀 때 스커트가 벌어지는 것을 줄임
    """
    xl = X_F + CLR
    z_in = Z_TOP - top
    dw = WALL - wall  # 스커트 안쪽 면이 바깥으로 이동한 양
    yr, yl, xr = Y_R - dw, Y_L + dw, X_R + dw  # 스커트 안쪽 면
    tube_add, tube_cut = pi_tubes(ZP, z_in)
    zr = ZS + LIP_H + 0.6
    fins = []
    with feat("SSD 누름 리브"):
        for x in fin_x:  # SSD 누름 리브 (왼쪽 스커트)
            fins += [box(x, x + fin_t, 126.0, Y_L - 0.2, SSD_TOP + 0.3, z_in + 0.1), box(x, x + fin_t, 126.0, yl + 0.1, zr, z_in + 0.1)]
        for y in (84.0, 108.0):  # SSD 누름 리브 (후면 스커트)
            fins += [box(84.0, X_R - 0.2, y, y + fin_t, SSD_TOP + 0.3, z_in + 0.1), box(84.0, xr + 0.1, y, y + fin_t, zr, z_in + 0.1)]
    pad_w = FAN_PAD_W / 2
    with feat("윗판과 스커트"):
        add = [
            box(xl, XO_R, YO_R, YO_L, z_in, Z_TOP),
            box(xl, XO_R, YO_R, yr, ZS, z_in + 0.1),
            box(xl, XO_R, yl, YO_L, ZS, z_in + 0.1),
            box(xr, XO_R, YO_R, YO_L, ZS, z_in + 0.1),
        ]
    with feat("전면 보강 턱"):  # 아랫면이 베젤 받침 턱에 얹힘
        add.append(box(xl, xl + front_t, yr - 0.1, yl + 0.1, Z_IN - FRONT_H, z_in + 0.1))
    with feat("팬 받침"):
        add.append(box(FAN_XY1[0] - pad_w, FAN_XY1[0] + pad_w, FAN_XY1[1] - pad_w, FAN_XY1[1] + pad_w, Z_IN - FAN_PAD, z_in + 0.1))
    if top < TOP:  # 귀 끼움 기둥 위는 표준 두께 유지 (귀와 홈 덮개가 위로 빠지지 않게 막는 면)
        with feat("귀 끼움 기둥 위 막음 면"):
            add += [
                box(xl, POST_X1 + 2.0, YO_R, Y_R + POST_IN + 2.0, Z_IN, z_in + 0.1),
                box(xl, POST_X1 + 2.0, Y_L - POST_IN - 2.0, YO_L, Z_IN, z_in + 0.1),
            ]
    if grid:  # 윗판 보강 리브 (윗판 안쪽 면에서 아래로)
        t, zb = grid["t"], z_in - grid["h"]
        with feat("윗판 보강 리브"):
            add += [box(x - t / 2, x + t / 2, yr - 0.1, yl + 0.1, zb, z_in + 0.1) for x in grid["x"]]
            add += [box(xl + front_t - 0.1, xr + 0.1, y - t / 2, y + t / 2, zb, z_in + 0.1) for y in grid["y"]]  # 전면 보강 턱 뒤에서 시작 (베젤 받침 턱 자리 비움)
    for xc, zb in beams:  # 가로 보 (양쪽 스커트를 잇는 윗판 아래 리브)
        with feat("가로 보"):
            add.append(box(xc - fin_t / 2, xc + fin_t / 2, yr - 0.1, yl + 0.1, zb, z_in + 0.1))
            for yw, s in ((yr, 1.0), (yl, -1.0)):  # 보 양 끝의 45도 덧살 (보 아래 모서리와 스커트가 만나는 자리의 응력 집중 완화)
                pts = [(yw - s * 0.1, zb - BEAM_HAUNCH), (yw - s * 0.1, zb + 0.1), (yw + s * BEAM_HAUNCH, zb + 0.1), (yw + s * BEAM_HAUNCH, zb)]
                add.append(prism_yz(pts, xc - fin_t / 2, xc + fin_t / 2))
    with feat("귀 끼움 기둥 자리"):  # 스커트 앞 끝과 전면 보강 턱 양 끝
        post_clear = [
            box(xl - 0.5, POST_X1 + CLR, YO_R - 0.5, Y_R + POST_IN + CLR, ZS - 1.0, Z_IN),
            box(xl - 0.5, POST_X1 + CLR, Y_L - POST_IN - CLR, YO_L + 0.5, ZS - 1.0, Z_IN),
        ]
    cuts = (
        rabbets
        + post_clear
        + side_notches(ZP, YO_R, Y_R, ZS - 0.5)
        + rear_bay(ZP, X_R, XO_R, ZS - 0.5)
        + fan_features(Z_IN - FAN_PAD, Z_TOP, "hex", xy=FAN_XY1, recess=FAN_RECESS, head_d=FAN_HEAD_D)
        + tube_cut
        + snap["lid_cut"]
    )
    lid = cut(fuse(add + tube_add + fins), cuts)
    return fuse([lid] + snap["lid_add"])


def _snap(**kw):
    return snap_set(ZS, SPOTS, pad="floor", pad_floor=-0.1, **kw)


def make_lid(clear=False, rabbets=None, beams=None, **snap_kw):
    """뚜껑 한 개. clear: 투명 PETG 전용 얇은 뚜껑. beams, snap_kw: 가로 보와 스냅 조임 치수 덮어쓰기 (비교 계산용)"""
    rabbets = _lips()[1] if rabbets is None else rabbets
    if not clear:
        kw = dict(tab_l=SNAP_L)
        kw.update(snap_kw)
        return _lid(_snap(**kw), rabbets, beams=BEAMS if beams is None else beams)
    kw = dict(tab_l=C_SNAP_L, arm_t=C_ARM_T, lid_wall=C_WALL, arm_top=Z_TOP - C_TOP + 0.1)
    kw.update(snap_kw)
    return _lid(
        _snap(**kw),
        rabbets,
        top=C_TOP,
        wall=C_WALL,
        fin_t=C_FIN_T,
        fin_x=[x - C_FIN_T / 2 for x in C_RIB_X],
        front_t=C_FRONT_T,
        grid=dict(x=C_RIB_X, y=C_RIB_Y, t=C_RIB_T, h=C_RIB_H),
        beams=C_BEAMS if beams is None else beams,
    )


def build():
    snap = _snap()
    lips, rabbets = _lips()
    hol_add, hol_cut = holster(ZP, X_R, XO_R, Z_BOT, 0.0, 0.0)

    # ------------------------------------------------------------ base
    with feat("바닥과 벽"):
        base_add = [
            box(X_F - 0.1, XO_R, YO_R, YO_L, Z_BOT, 0),
            box(X_F - 0.1, XO_R, YO_R, Y_R, -0.1, ZS),
            box(X_F - 0.1, XO_R, Y_L, YO_L, -0.1, ZS),
            box(X_R, XO_R, YO_R, YO_L, -0.1, ZS),
        ]
    with feat("포트 아래 벽"):
        base_add.append(box(X_R, XO_R, BAY_Y0 + CLR, BAY_Y1 - CLR, ZS - 0.1, ZP - 0.3))
    with feat("칸막이"):
        base_add.append(box(-6.0, X_R, DIV_Y0, DIV_Y1, -0.1, 12.0))
    with feat("SSD 받침 리브"):
        base_add += [box(-10.0, 86.0, 70.0, 73.0, -0.1, SSD_LIFT), box(-10.0, 86.0, 117.0, 120.0, -0.1, SSD_LIFT)]
    with feat("SSD 왼쪽 위치 리브"):
        base_add += [
            box(8.0, 13.0, SSD_Y0 + SSD_W + 0.5, Y_L + 0.1, -0.1, 11.0),
            box(43.0, 48.0, SSD_Y0 + SSD_W + 0.5, Y_L + 0.1, -0.1, 11.0),
        ]
    with feat("SSD 뒤쪽 멈춤"):
        base_add += [box(X_R - 0.6, X_R + 0.1, 72.0, 76.0, -0.1, 11.0), box(X_R - 0.6, X_R + 0.1, 120.0, 124.0, -0.1, 11.0)]
    base_add.append(_bezel())
    with feat("귀 끼움 기둥"):
        base_add += [
            box(X_F - 0.1, POST_X1, YO_R, Y_R + POST_IN, -0.1, POST_Z1),  # 오른쪽
            box(X_F - 0.1, POST_X1, Y_L - POST_IN, YO_L, -0.1, POST_Z1),  # 왼쪽
        ]
    base_add += pi_standoffs(-0.1, ZP) + lips + hol_add + snap["base_add"]
    with feat("고무발 자리"):
        feet = [
            cyl(x, y, Z_BOT - 0.1, Z_BOT + 0.6, 10.4)
            for x in (X_F + 12, XO_R - 12)
            for y in (YO_R + 12, YO_L - 12)
        ]
    slots = [c for y_o, s in SIDES for c in _slot(y_o, s)]
    base = cut(fuse(base_add), hol_cut + snap["base_cut"] + feet + slots)

    # ------------------------------------------------------------ lid
    lid = make_lid(rabbets=rabbets)
    lid_clear = make_lid(clear=True, rabbets=rabbets)
    # 끼움 시험 조각: 본 뚜껑을 출력하기 전에 베이스에 끼워 조임 정도를 확인하는 띠
    strip = box(FIT_X[0], FIT_X[1], YO_R - 1.0, YO_L + 1.0, ZS - TAB_EXT - 1.0, Z_TOP + 1.0)
    fit_test, fit_test_clear = lid & strip, lid_clear & strip

    # 내부 부품 더미. dummies 는 Pi 4 장착 구성, boards 는 다른 보드를 장착할 때 바뀌는 더미 (보드와 U자 젠더)
    dummies = {}
    dummies.update(dummy_pi(ZP))
    dummies.update(dummy_uturn(ZP))
    board_keys = list(dummies)
    boards = dict(pi5={**dummy_pi(ZP, "pi5"), **dummy_uturn(ZP, "pi5")})
    dummies.update(dummy_ssd(SSD_X0, SSD_Y0, SSD_LIFT, -1))
    dummies.update(dummy_fan(Z_IN, xy=FAN_XY1, drop=FAN_PAD, recess=FAN_RECESS))
    # ------------------------------------------------------------ 귀와 홈 덮개
    ear_r, ear_l = _ear(YO_R, -1), _ear(YO_L, +1)
    cover = _cover(YO_R, -1)
    # 덮개는 좌우 대칭이라 한 종류. 왼쪽 자리는 홈 중심을 지나는 수직축으로 180도 돌린 위치.
    places = dict(slot_cover=[[0.0, 0.0, 0.0], [2 * SLOT_XC, YO_R + YO_L, 180.0]])
    info = dict(ZP=ZP, ZS=ZS, Z_BOT=Z_BOT, Z_TOP=Z_TOP, Z_IN=Z_IN, lift=dict(lid=1.0), alt_places=places, fan_recess=FAN_RECESS, board_keys=board_keys,
                clear=dict(top=C_TOP, wall=C_WALL, rib_t=C_RIB_T, rib_h=C_RIB_H, front_t=C_FRONT_T, rib_x=list(C_RIB_X), rib_y=list(C_RIB_Y)))
    return dict(
        name=NAME,
        parts=dict(base=base, lid=lid, ear_l=ear_l, ear_r=ear_r),
        alts=dict(slot_cover=cover, lid_clear=lid_clear),
        extras=dict(fit_test=fit_test, fit_test_clear=fit_test_clear),
        orient=dict(slot_cover=(90, 0, 0), fit_test=(180, 0, 0), fit_test_clear=(180, 0, 0)),  # 바깥 면이 베드에 닿는 자세
        dummies=dummies,
        boards=boards,
        info=info,
    )
