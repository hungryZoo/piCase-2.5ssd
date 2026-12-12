"""공통 치수, 형상 도우미, 공용 피처 (스냅 탭, 포트 개구, 팬 마운트, Pi 받침)

좌표계 (Pi 기준)
  X: Pi 긴 변. x=0 은 SD카드 쪽 PCB 모서리, x=85 는 USB/이더넷 쪽 모서리 (커넥터 면 x=88)
  Y: Pi 짧은 변. y=0 은 USB-C/HDMI/오디오 쪽 모서리, y=56 은 GPIO 쪽 모서리
  Z: 위쪽. z=0 은 베이스의 내부 바닥면, zp 는 PCB 윗면 높이
단위 mm.
"""
import math

from build123d import (
    Align,
    Box,
    Cone,
    Cylinder,
    Part,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    RegularPolygon,
    Rot,
    extrude,
)

from .param import derived, param
from .record import feat, node_of, op, placed, prim

A0 = (Align.MIN, Align.MIN, Align.MIN)
CCM = (Align.CENTER, Align.CENTER, Align.MIN)

# ---------------------------------------------------------------- 출력 공차
WALL = param("wall", 2.4, "외벽 두께 (0.4 노즐 6줄)")
FLOOR = param("floor_t", 2.0, "바닥 두께")
TOP = param("top_t", 2.0, "뚜껑 윗판 두께")
CLR = param("clr", 0.25, "맞물림 면 사이 틈")

# ---------------------------------------------------------------- Raspberry Pi 4B
PI_L, PI_W, PI_T = 85.0, 56.0, param("pcb_t", 1.4, "Pi 기판 두께")
PI_HOLES = ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5))
PI_FACE_X = param("pi_face_x", 88.0, "USB, 이더넷 커넥터 앞면의 x")
# 보드별 커넥터 위치 (공식 기구 도면). usb2, usb3, eth: 중심 y, hdmi0, hdmi1: 중심 x, usb_top, eth_top: PCB 윗면 기준 높이
# Pi 5 의 높이는 도면에 치수가 없어 도면의 옆면 형상에서 읽은 값
BOARDS = dict(
    pi4=dict(usb2=9.0, usb3=27.0, eth=45.75, hdmi0=26.0, hdmi1=39.5, usb_top=16.0, eth_top=13.5),
    pi5=dict(usb2=47.0, usb3=29.1, eth=10.2, hdmi0=25.8, hdmi1=39.2, usb_top=16.45, eth_top=13.9),
)
USB2_Y, USB3_Y, ETH_Y = (BOARDS["pi4"][k] for k in ("usb2", "usb3", "eth"))
USBC_X = param("usbc_x", 11.2, "USB-C 중심 x (두 보드 공통)")
AUDIO_X = param("audio_x", 54.0, "오디오 잭 중심 x (Pi 4 에만 있음)")  # USB-C 는 두 보드가 같은 자리, 오디오 잭은 Pi 4 에만 있음
HDMI0_X, HDMI1_X = BOARDS["pi4"]["hdmi0"], BOARDS["pi4"]["hdmi1"]
USB_LOW_PORT_Z = 4.0  # 아래쪽 USB 포트 중심 높이 (PCB 윗면 기준, 추정값)

# ---------------------------------------------------------------- U자형 USB 젠더 (사진 기준 추정)
UT_W = 16.0  # 폭 (Pi y 방향)
UT_H = 24.0  # 수 단자에서 암 단자 방향 전체 길이 (상품 표기 2.4 cm)
UT_TOP = 2.9  # 수 단자 중심에서 몸체 윗면까지
UT_BASE_D = param("ut_base_d", 7.0, "U자 젠더: 커넥터 면 밖으로 나오는 몸체 깊이")
UT_GAP = param("ut_gap", 1.0, "U자 젠더: Pi 커넥터 면과 젠더 몸체 사이 틈")
UT_ARM_L = 15.0  # 암 단자 쪽 몸체 길이 (몸체 바깥 면 기준)
UT_ARM_T = 9.0  # 암 단자 쪽 몸체 두께

# ---------------------------------------------------------------- 유그린 SATA-USB 어댑터
AD_L = 70.0  # SSD 폭 방향 길이
AD_D = 19.0  # SSD 길이 방향 깊이
AD_T = 11.0  # 두께 (추정값)
PLUG_W, PLUG_T, PLUG_L = 14.0, 7.5, 15.0  # USB-A 플러그 몰드 (두께는 추정값)
RELIEF_L = 10.0  # 케이블 보호 슬리브 길이
CABLE_D = 4.0

# ---------------------------------------------------------------- 2.5인치 SSD
SSD_L = param("ssd_l", 100.0, "SSD 길이")
SSD_W = param("ssd_w", 69.85, "SSD 폭")
SSD_T = param("ssd_t", 6.8, "SSD 두께")
SSD_LIFT = param("ssd_lift", 3.0, "SSD 아래 받침 리브 높이 (어댑터가 SSD 밑면보다 내려오는 여유)")
AD_BELOW, AD_ABOVE = 3.0, 3.5  # 어댑터 포켓의 SSD 밑면 아래, 윗면 위 여유

# ---------------------------------------------------------------- 30 mm 팬
FAN = 30.0
FAN_T = 7.0  # 3007 기준, 3010 도 장착 가능
FAN_PITCH = param("fan_pitch", 24.0, "팬 나사 구멍 간격 (30 mm 팬)")
FAN_SCREW_D = param("fan_screw_d", 3.4, "팬 나사 관통 구멍 지름 (M2.5, M3 공용)")
GRILL_FLAT = param("grill_flat", 4.8, "팬 흡기 그릴 육각형의 맞변 거리")
GRILL_PITCH = param("grill_pitch", 6.2, "팬 흡기 그릴 중심 간격")
FAN_XY = (33.0, 30.0)  # SoC 와 RAM 방열판 위
SCREW_L = 15.5  # 팬 나사 길이 (머리 아래 길이로 가정한 최악 조건)

# ---------------------------------------------------------------- 높이
H_UNDER = param("h_under", 18.0, "PCB 밑면 아래 공간 (U자 젠더와 케이블 플러그)")
H_TOP = 20.0  # PCB 윗면에서 뚜껑 안쪽 면까지
SPLIT_BELOW_PCB = param("split_below_pcb", 2.6, "분할선이 PCB 윗면보다 낮은 정도 (측면 포트 개구 아래 끝)")

# ---------------------------------------------------------------- 스냅 탭
TAB_W = param("tab_w", 10.0, "스냅 탭 폭")
TAB_T = param("tab_t", 1.8, "스냅 탭 두께 (포켓에 들어가는 구간)")
TAB_L = 24.0  # 탭 휨 길이 기본값 (서버랙형은 m1_rack.SNAP_L 로 지정)
TAB_EXT = param("tab_ext", 8.0, "스냅 탭이 분할선 아래로 내려오는 길이")
CATCH_TOP = param("catch_top", 1.2, "걸림 턱 윗면이 분할선보다 낮은 정도 (PCB 밑면 핀과의 여유)")
SLIT = param("slit_w", 1.0, "스냅 탭 양옆 슬릿 폭")
HOOK = param("hook", 1.05, "걸쇠 돌출")
POCKET_CLR = param("pocket_clr", 0.25, "탭 안쪽 면과 베이스 포켓 사이 틈")
GROOVE = derived("groove", HOOK + 0.2, "걸쇠가 들어가는 홈 깊이")
LEAD_DEG = 30.0  # 끼울 때 경사 (수직 기준)
RET_DEG = 45.0  # 뺄 때 경사 (수직 기준). 45도면 당겨서 분리 가능
PAD = param("pad_t", 2.6, "스냅 포켓 뒤 보강 두께")
PAD_W = param("pad_w", 16.0, "스냅 포켓 뒤 보강 폭")
PAD_H = param("pad_h", 12.0, "스냅 포켓 뒤 보강 높이 (바닥까지 내리지 않는 형식일 때)")
# 뚜껑 쪽 조임 치수 (베이스 쪽 포켓, 홈, 걸림 턱 형상과 무관. 값을 바꿔도 베이스는 그대로)
SEAT_PRE = param("seat_pre", 0.1, "끼운 상태에서 걸쇠 윗면이 걸림 턱 아랫면에 겹치는 양 (스냅 조임)")  # 끼운 상태에서 걸쇠 윗면이 걸림 턱 아랫면에 겹치는 양 (위아래 유격 없이 탭이 이만큼 휜 채 뚜껑을 누름)
ARM_T = derived("arm_t", WALL, "분할선 위쪽 스냅 탭 두께")  # 분할선 위쪽 탭 두께 (스커트 두께 그대로 두어 휨 강성 확보)
ARM_TAPER = 2.5  # 분할선 바로 위에서 TAB_T 에서 ARM_T 로 두꺼워지는 구간의 높이와 두께 비
SLIT_END = param("slit_end_d", 2.0, "슬릿 위 끝의 둥근 구멍 지름 (탭 뿌리의 응력 집중 완화)")
LIP_T = param("lip_t", 1.0, "겹침 턱 두께")
LIP_H = param("lip_h", 3.5, "겹침 턱 높이")


# ================================================================ 형상 도우미
def box(x0, x1, y0, y1, z0, z1):
    return prim(Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=A0), "box", x=(x0, x1), y=(y0, y1), z=(z0, z1))


def rbox(x0, x1, y0, y1, z0, z1, r):
    """세로 모서리를 둥글린 상자"""
    if r <= 0.05:
        return box(x0, x1, y0, y1, z0, z1)
    sk = RectangleRounded(x1 - x0, y1 - y0, r)
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * extrude(sk, z1 - z0)


def cyl(x, y, z0, z1, d):
    return prim(Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=CCM), "ext", axis="z", a=(z0, z1), prof=("circle", x, y, d))


def cone(x, y, z0, z1, d0, d1):
    return prim(Pos(x, y, z0) * Cone(d0 / 2, d1 / 2, z1 - z0, align=CCM), "ext", axis="z", a=(z0, z1), prof=("circle", x, y, d0), d1=d1)


def cyl_y(x, z, y0, y1, d):
    return prim(Pos(x, y0, z) * Rot(-90, 0, 0) * Cylinder(d / 2, y1 - y0, align=CCM), "ext", axis="y", a=(y0, y1), prof=("circle", x, z, d))


def cyl_x(y, z, x0, x1, d):
    return prim(Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=CCM), "ext", axis="x", a=(x0, x1), prof=("circle", y, z, d))


def _ccw(pts):
    """다각형 꼭짓점을 반시계 방향으로 정렬 (돌출 방향이 뒤집히지 않도록)"""
    pts = list(pts)
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if a > 0 else pts[::-1]


def prism_xy(pts, z0, z1):
    return prim(Pos(0, 0, z0) * extrude(Polygon(*_ccw(pts), align=None), z1 - z0), "ext", axis="z", a=(z0, z1), prof=("poly", tuple(pts)))


def prism_xz(pts, y0, y1):
    """(x, z) 다각형을 y0-y1 로 돌출"""
    return prim(Pos(0, y0, 0) * extrude(Plane.XZ * Polygon(*_ccw(pts), align=None), -(y1 - y0)), "ext", axis="y", a=(y0, y1), prof=("poly", tuple(pts)))


def prism_yz(pts, x0, x1):
    """(y, z) 다각형을 x0-x1 로 돌출"""
    return prim(Pos(x0, 0, 0) * extrude(Plane.YZ * Polygon(*_ccw(pts), align=None), x1 - x0), "ext", axis="x", a=(x0, x1), prof=("poly", tuple(pts)))


def fuse(parts):
    """순차 합집합. 목록을 한 번에 합치면 겹친 조각이 합쳐지지 않고 남는 경우가 있어 하나씩 합침"""
    parts = [p for p in parts if p is not None]
    r = parts[0]
    for p in parts[1:]:
        r = r + p
    return op(r, "fuse", parts)


def cut(body, tools):
    """순차 차집합"""
    tools = list(tools)
    r = body
    for t in tools:
        r = r - t
    return op(r, "cut", [body] + tools)


def place(obj, x, y, normal):
    """국소 좌표 (X=벽 방향, +Y=벽 바깥) 형상을 벽 위치로 배치"""
    ang = {"+y": 0, "-y": 180, "+x": -90, "-x": 90}[normal]
    r = Pos(x, y, 0) * Rot(0, 0, ang) * obj
    if node_of(obj) is not None:
        r._rec = placed(node_of(obj), x, y, normal)
    return r


def hex_x(y, z, x0, x1, flat):
    """x 방향 육각 구멍 (윗변과 아랫변이 수평. 세워서 출력할 때 윗변은 짧은 브리지, 옆변은 30도 오버행)"""
    sk = RegularPolygon(flat / math.sqrt(3), 6, rotation=30)
    return prim(Pos(x0, y, z) * Rot(0, 90, 0) * extrude(sk, x1 - x0), "ext", axis="x", a=(x0, x1), prof=("hex", y, z, flat, 0.0))


def hex_z(x, y, z0, z1, flat):
    sk = RegularPolygon(flat / math.sqrt(3), 6)
    return prim(Pos(x, y, z0) * extrude(sk, z1 - z0), "ext", axis="z", a=(z0, z1), prof=("hex", x, y, flat, 0.0))


# ================================================================ 스냅 탭
def snap_local(zs, pad="chamfer", pad_floor=0.0, relief_top=None, seat_pre=SEAT_PRE, arm_t=ARM_T, tab_l=TAB_L, slit_end=SLIT_END, lid_wall=WALL, arm_top=None):
    """스냅 탭 한 개의 추가, 제거 형상 (국소 좌표: X=벽 방향, Y=0 벽 외면, +Y 바깥)

    zs: 분할선 높이. 탭은 뚜껑 스커트에서 zs 아래로 TAB_EXT 만큼 내려와
    베이스 벽 외면 포켓에 들어가고, 걸쇠가 포켓 안 홈에 걸림.
    pad: "chamfer" (높은 벽, 밑면 45도) | "floor" (바닥까지) | None (벽이 이미 두꺼움)
    relief_top: 분할선 위로 올라온 안쪽 벽이 있을 때 걸쇠 통과용으로 깎는 높이
    seat_pre, arm_t, tab_l: 뚜껑 쪽 조임 치수 (SEAT_PRE, ARM_T, TAB_L 설명 참고). seat_pre=-0.4, arm_t=TAB_T, tab_l=24, slit_end=SLIT 가 처음 설계(유격 0.4)
    tab_l 이 TAB_EXT 이하이면 슬릿 없이 스커트가 통째로 휘는 방식
    lid_wall: 뚜껑 스커트 두께. arm_t 보다 얇으면 탭 안쪽에 덧살을 붙임 (arm_top: 덧살 위 끝, 기본은 탭 뿌리)
    """
    hw = TAB_W / 2
    zt = zs - TAB_EXT
    rise = HOOK / math.tan(math.radians(LEAD_DEG))
    ret = HOOK / math.tan(math.radians(RET_DEG))
    # 걸림 턱 아랫면(45도)이 포켓 면과 만나는 높이. 베이스 쪽 기준 치수
    zc = zt + 0.6 + rise + 0.4 + ret + 0.15
    # 걸쇠: 윗면(45도)이 걸림 턱 아랫면에 seat_pre 만큼 겹치는 높이에서 아래로 잡음
    h3 = zc + POCKET_CLR + seat_pre
    h2 = h3 - ret
    h1 = h2 - 0.4
    h0 = h1 - rise
    zroot = zs + max(tab_l - TAB_EXT, 0.0)
    slit = zroot - zs > 0.5  # 탭 양옆 슬릿 유무
    out = 3.0
    e = 0.2  # 탭 몸체 안으로 묻는 깊이
    yi = max(WALL, arm_t) + 0.5

    with feat("스냅 탭 슬릿"):
        lid_cut = [box(-hw - SLIT - 1.0, hw + SLIT + 1.0, 0.0, out, zs - 0.05, zroot + 2.0)]
        if slit:
            lid_cut += [
                box(hw, hw + SLIT, -yi, out, zs - 0.05, zroot),
                box(-hw - SLIT, -hw, -yi, out, zs - 0.05, zroot),
                cyl_y(hw + SLIT / 2, zroot, -yi, out, slit_end),
                cyl_y(-hw - SLIT / 2, zroot, -yi, out, slit_end),
                box(-hw - SLIT, hw + SLIT, -yi, -arm_t, zs - 0.05, zroot),
            ]
        if arm_t > TAB_T:  # 분할선 바로 위의 경사 (포켓에 들어가는 구간만 TAB_T)
            lid_cut.append(
                prism_yz([(-TAB_T, zs - 0.05), (-TAB_T, zs), (-yi, zs + (yi - TAB_T) * ARM_TAPER), (-yi, zs - 0.05)], -hw - SLIT, hw + SLIT)
            )
    with feat("스냅 탭"):
        hook = prism_yz(
            [
                (-TAB_T + e, h0 - e * rise / HOOK),
                (-TAB_T - HOOK, h1),
                (-TAB_T - HOOK, h2),
                (-TAB_T + e, h3 + e * ret / HOOK),
            ],
            -hw,
            hw,
        )
        lid_add = [box(-hw, hw, -TAB_T, 0, zt, zs + 0.3), hook]
        if arm_t > lid_wall + 1e-6:  # 얇은 스커트: 탭 안쪽 덧살
            za = zs + (arm_t - TAB_T) * ARM_TAPER
            zu = zroot if arm_top is None else arm_top
            lid_add.append(prism_yz([(-TAB_T + e, zs), (-TAB_T, zs), (-arm_t, za), (-arm_t, zu), (-TAB_T + e, zu)], -hw, hw))

    with feat("스냅 포켓 보강"):
        base_add = []
        if pad == "floor":
            base_add.append(box(-PAD_W / 2, PAD_W / 2, -WALL - PAD, -WALL + 0.1, pad_floor, zs - CATCH_TOP))
        elif pad == "chamfer":
            base_add.append(
                prism_yz(
                    [
                        (-WALL + 0.1, zs - CATCH_TOP),
                        (-WALL - PAD, zs - CATCH_TOP),
                        (-WALL - PAD, zs - PAD_H + PAD),
                        (-WALL + 0.1, zs - PAD_H - 0.1),
                    ],
                    -PAD_W / 2,
                    PAD_W / 2,
                )
            )

    n0 = -(TAB_T + POCKET_CLR)
    zb = zt - 2.5
    pw = hw + 0.35
    with feat("스냅 포켓"):
        base_cut = [
            box(-pw, pw, n0, out, zb, zs + 0.05),
            prism_yz(
                [(n0 + 0.05, zb), (n0 - GROOVE, zb), (n0 - GROOVE, zc - GROOVE), (n0 + 0.05, zc + 0.05)],
                -pw,
                pw,
            ),
            box(-pw, pw, -WALL - 0.1, n0 + 0.05, zs - CATCH_TOP, zs + 0.05),
            prism_yz([(n0 - 0.7, zs - CATCH_TOP + 0.01), (n0 + 0.05, zs - CATCH_TOP + 0.01), (n0 + 0.05, zs - CATCH_TOP - 0.7)], -pw, pw),
        ]
        if relief_top is not None:
            base_cut.append(box(-pw, pw, -(WALL + CLR) - 0.5, -(WALL + CLR) + 0.05, zs - 0.05, relief_top))
    return dict(lid_cut=lid_cut, lid_add=lid_add, base_add=base_add, base_cut=base_cut)


def snap_set(zs, spots, **kw):
    """spots: [(x, y, normal)] 벽 외면 위 탭 중심. 네 가지 형상 목록을 합쳐 반환"""
    out = dict(lid_cut=[], lid_add=[], base_add=[], base_cut=[])
    for x, y, n in spots:
        loc = snap_local(zs, **kw)
        for k in out:
            out[k] += [place(o, x, y, n) for o in loc[k]]
    return out


def lip_x(x0, x1, y_in, s, zs):
    """x 방향 벽의 겹침 턱과 뚜껑 쪽 턱 자리. y_in: 벽 안쪽 면, s: 벽이 +y 쪽이면 +1"""
    with feat("겹침 턱"):
        lip = prism_yz(
            [
                (y_in, zs - 0.2),
                (y_in + s * LIP_T, zs - 0.2),
                (y_in + s * LIP_T, zs + LIP_H - 0.6),
                (y_in + s * (LIP_T - 0.5), zs + LIP_H),
                (y_in, zs + LIP_H),
            ],
            x0,
            x1,
        )
    ya, yb = sorted((y_in - s * 0.1, y_in + s * (LIP_T + CLR)))
    with feat("겹침 턱 자리"):
        rab = box(x0 - 0.3, x1 + 0.3, ya, yb, zs - 0.05, zs + LIP_H + 0.4)
    return lip, rab


def lip_y(y0, y1, x_in, s, zs):
    """y 방향 벽의 겹침 턱. x_in: 벽 안쪽 면, s: 벽이 +x 쪽이면 +1"""
    with feat("겹침 턱"):
        lip = prism_xz(
            [
                (x_in, zs - 0.2),
                (x_in + s * LIP_T, zs - 0.2),
                (x_in + s * LIP_T, zs + LIP_H - 0.6),
                (x_in + s * (LIP_T - 0.5), zs + LIP_H),
                (x_in, zs + LIP_H),
            ],
            y0,
            y1,
        )
    xa, xb = sorted((x_in - s * 0.1, x_in + s * (LIP_T + CLR)))
    with feat("겹침 턱 자리"):
        rab = box(xa, xb, y0 - 0.3, y1 + 0.3, zs - 0.05, zs + LIP_H + 0.4)
    return lip, rab


# ================================================================ Pi 고정
def pi_standoffs(z0, zp, d_base=10.0):
    """PCB 구멍 4곳의 원뿔 받침과 위치 핀. z0: 받침 바닥, zp: PCB 윗면"""
    zb = zp - PI_T
    out = []
    with feat("Pi 받침"):
        for x, y in PI_HOLES:
            out.append(cone(x, y, z0, zb, d_base, 6.2))
            out.append(cyl(x, y, zb - 0.1, zb + 1.8, 2.4))
            out.append(cone(x, y, zb + 1.8, zb + 2.4, 2.4, 1.6))
    return out


def pi_tubes(zp, z_in):
    """뚜껑에서 내려와 PCB 를 눌러 주는 관. 반환 (추가, 제거)"""
    add, cut = [], []
    z_tip = zp + 0.3
    for x, y in PI_HOLES:
        with feat("Pi 누름 관"):
            add.append(cone(x, y, z_tip, z_in + 0.1, 5.6, 7.6))
        with feat("Pi 누름 관 구멍"):
            cut.append(cyl(x, y, z_tip - 0.1, z_tip + 2.2, 3.4))
    return add, cut


# ================================================================ 포트 개구
def side_notches(zp, y_out, y_in, z_bot):
    """USB-C, HDMI 2개, 오디오 개구 (뚜껑 스커트 아래쪽이 열린 노치). HDMI 개구는 두 보드의 위치를 모두 덮는 폭"""
    ya, yb = y_out - 2.0, y_in + 0.1
    hx0 = min(b["hdmi0"] for b in BOARDS.values())
    hx1 = max(b["hdmi1"] for b in BOARDS.values())
    with feat("측면 포트 개구"):
        return [
            box(USBC_X - 6.25, USBC_X + 6.25, ya, yb, z_bot, zp + 5.6),
            box(hx0 - 6.1, hx1 + 6.1, ya, yb, z_bot, zp + 6.0),
            box(AUDIO_X - 4.5, AUDIO_X + 4.5, ya, yb, z_bot, zp + 3.2),
            cyl_y(AUDIO_X, zp + 3.2, ya, yb, 9.0),
        ]


# 후면 포트 개구 범위. Pi 4 (USB 2.0, USB 3.0, 이더넷 순) 와 Pi 5 (이더넷, USB 3.0, USB 2.0 순) 의 커넥터를 모두 덮는 폭과 높이
BAY_Y0 = param("bay_y0", 1.3, "후면 포트 개구의 y 시작")
BAY_Y1 = param("bay_y1", 54.75, "후면 포트 개구의 y 끝")
BAY_TOP = param("bay_top", max(b["usb_top"] for b in BOARDS.values()) + 0.45, "후면 포트 개구 위 끝 (PCB 윗면 기준)")  # PCB 윗면 기준 개구 위 끝 (16.9)


def rear_bay(zp, x_in, x_out, z_bot):
    """USB 2.0, USB 3.0, 이더넷을 묶은 후면 개구. 이더넷이 보드에 따라 양 끝 어느 쪽에도 오므로 전체를 USB 높이로 엶"""
    xa, xb = x_in - 1.0, x_out + 2.0  # 안쪽 모서리 라운드에 얇은 조각이 남지 않도록 1 mm 더 깎음
    with feat("후면 포트 개구"):
        return [box(xa, xb, BAY_Y0, BAY_Y1, z_bot, zp + BAY_TOP)]


# U자 젠더 자리 폭. 젠더를 꽂는 USB 3.0 포트의 y 가 Pi 4 는 27.0, Pi 5 는 29.1 이라 두 자리를 모두 덮음
HOL_Y0 = param("hol_y0", min(b["usb3"] for b in BOARDS.values()) - 9.0, "U자 젠더 자리의 y 시작")
HOL_Y1 = param("hol_y1", max(b["usb3"] for b in BOARDS.values()) + 9.0, "U자 젠더 자리의 y 끝")
HOL_DEPTH = derived("hol_depth", UT_GAP + UT_BASE_D + 1.5, "커넥터 면에서 U자 젠더 자리 끝까지")  # 커넥터 면에서 젠더 자리 끝까지


def holster(zp, x_in, x_out, z_bot, z_floor, z_slot):
    """후면 벽 밖으로 나오는 U자 젠더 자리. 반환 (추가, 제거)

    z_bot: 외곽 바닥, z_floor: 안쪽 우물 바닥, z_slot: 벽 관통 슬롯 아래 끝
    """
    x_end = PI_FACE_X + HOL_DEPTH
    z_top = zp - 0.3
    with feat("U자 젠더 자리"):
        add = [box(x_out - 0.2, x_end + 2.0, HOL_Y0 - 2.0, HOL_Y1 + 2.0, z_bot, z_top)]
    with feat("U자 젠더 자리 파냄"):
        cut = [
            box(x_out - 0.01, x_end, HOL_Y0, HOL_Y1, z_floor, z_top + 50),
            box(x_in - 0.1, x_out + 0.1, HOL_Y0, HOL_Y1, z_slot, z_top + 50),
        ]
    return add, cut


# ================================================================ 팬
def fan_features(z_in, z_top, style, xy=FAN_XY, recess=0.0, head_d=7.0):
    """뚜껑 윗판의 팬 나사 구멍과 흡기 그릴. 반환 제거 형상 목록

    recess > 0 이면 윗면에 나사 머리 자리(지름 head_d, 깊이 recess)를 파서 머리가 윗면 밖으로 나오지 않게 함.
    뚜껑은 윗면이 베드에 닿는 자세로 출력하므로, 머리 자리 천장은 0.2 mm 층 두 개
    (긴 구멍, 네모 구멍)를 거쳐 둥근 구멍으로 이어지게 해서 서포트 없이 브리지로 출력.
    """
    cx, cy = xy
    za, zb = z_in - 0.5, z_top + 0.5
    h = FAN_PITCH / 2
    r = FAN_SCREW_D / 2
    cuts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * h, cy + sy * h
            with feat("팬 나사 구멍"):
                cuts.append(cyl(x, y, za, zb, FAN_SCREW_D))
            if recess > 0:
                zc = z_top - recess
                half = math.sqrt((head_d / 2) ** 2 - r**2) - 0.15  # 긴 구멍 모서리가 원에 닿지 않도록 조금 짧게
                with feat("팬 나사 머리 자리"):
                    cuts += [
                        cyl(x, y, zc, zb, head_d),
                        box(x - half, x + half, y - r, y + r, zc - 0.2, zc + 0.05),
                        box(x - r, x + r, y - r, y + r, zc - 0.4, zc - 0.15),
                    ]
    R = 13.6
    if style == "hex":
        flat, pitch = GRILL_FLAT, GRILL_PITCH
        dy = pitch * math.sqrt(3) / 2
        for j in range(-3, 4):
            for i in range(-3, 4):
                x = i * pitch + (pitch / 2 if j % 2 else 0)
                y = j * dy
                if math.hypot(x, y) + flat / 2 <= R + 0.6:
                    with feat("팬 흡기 그릴"):
                        cuts.append(hex_z(cx + x, cy + y, za, zb, flat))
    return cuts


# ================================================================ 부품 더미 (간섭 확인, 렌더링용)
def dummy_pi(zp, board="pi4"):
    """보드와 그 위 부품. board: "pi4" 또는 "pi5" """
    zb = zp - PI_T
    pcb = rbox(0, PI_L, 0, PI_W, zb, zp, 3.0) - [cyl(x, y, zb - 1, zp + 1, 2.7) for x, y in PI_HOLES]
    if board == "pi5":
        return _dummy_pi5(zp, zb, pcb)
    parts = dict(
        pcb=pcb,
        usb2=box(70.5, PI_FACE_X, USB2_Y - 7.35, USB2_Y + 7.35, zp, zp + 16.0),
        usb3=box(70.5, PI_FACE_X, USB3_Y - 7.35, USB3_Y + 7.35, zp, zp + 16.0),
        eth=box(66.9, PI_FACE_X, ETH_Y - 8.0, ETH_Y + 8.0, zp, zp + 13.5),
        usbc=box(USBC_X - 4.5, USBC_X + 4.5, -1.3, 6.1, zp, zp + 3.2),
        hdmi0=box(HDMI0_X - 3.3, HDMI0_X + 3.3, -1.6, 6.0, zp, zp + 3.0),
        hdmi1=box(HDMI1_X - 3.3, HDMI1_X + 3.3, -1.6, 6.0, zp, zp + 3.0),
        audio=box(AUDIO_X - 3.5, AUDIO_X + 3.5, 0, 12.5, zp, zp + 6.0) + cyl_y(AUDIO_X, zp + 3.2, -2.5, 0.1, 6.0),
        gpio=box(7.1, 57.9, 50.0, 55.0, zp, zp + 8.5),
        sink_soc=box(22.25, 36.25, 25.5, 39.5, zp, zp + 9.0),
        sink_ram=box(38.5, 50.5, 26.0, 39.0, zp, zp + 8.0),
        sink_usb=box(54.0, 63.0, 26.0, 35.0, zp, zp + 7.0),
        csi=box(45.25, 47.75, 1.0, 23.0, zp, zp + 5.5),
        dsi=box(2.75, 5.25, 17.0, 39.0, zp, zp + 5.5),
        sd=box(-2.5, 12.0, 22.0, 34.0, zb - 1.6, zb - 0.2),
        pins_below=box(66.0, 86.5, 1.5, 54.0, zb - 2.0, zb),
    )
    return parts


def _dummy_pi5(zp, zb, pcb):
    """Raspberry Pi 5. 커넥터와 칩 자리는 공식 기구 도면의 윗면, 옆면 형상에서 읽은 값 (도면 표기: 참고용 근사 치수).
    방열판은 칩 자리에 붙이는 낱개 방열판을 가정한 값 (SoC 14 x 14, RAM 과 PMIC 는 칩 크기, RP1 9 x 9)"""
    b = BOARDS["pi5"]
    return dict(
        pcb=pcb,
        usb2=box(70.5, PI_FACE_X, b["usb2"] - 7.35, b["usb2"] + 7.35, zp, zp + b["usb_top"]),
        usb3=box(70.5, PI_FACE_X, b["usb3"] - 7.35, b["usb3"] + 7.35, zp, zp + b["usb_top"]),
        eth=box(66.8, PI_FACE_X, b["eth"] - 8.0, b["eth"] + 8.0, zp, zp + b["eth_top"]),
        usbc=box(USBC_X - 4.5, USBC_X + 4.5, -1.3, 6.1, zp, zp + 3.2),
        hdmi0=box(b["hdmi0"] - 3.6, b["hdmi0"] + 3.6, -1.7, 6.9, zp, zp + 3.4),
        hdmi1=box(b["hdmi1"] - 3.6, b["hdmi1"] + 3.6, -1.7, 6.9, zp, zp + 3.4),
        gpio=box(7.1, 57.9, 50.0, 55.0, zp, zp + 8.5),
        mipi0=box(47.3, 50.25, 0.7, 16.2, zp, zp + 4.1),  # 카메라, 디스플레이 겸용 FFC 커넥터 2개
        mipi1=box(53.5, 56.4, 0.7, 16.2, zp, zp + 4.1),
        poe=box(59.0, 64.0, 7.0, 12.0, zp, zp + 8.5),  # PoE 4핀 헤더
        pcie=box(1.25, 4.25, 24.75, 35.3, zp, zp + 4.1) + box(-1.7, 1.3, 22.6, 33.6, zp, zp + 1.5),  # PCIe FFC 커넥터와 잠금 레버
        button=box(-0.45, 3.0, 16.15, 20.7, zp, zp + 3.3),  # 전원 버튼 (기판 가장자리 밖으로 0.45)
        uart=box(29.7, 35.05, 2.3, 5.5, zp, zp + 4.4),
        bat=box(17.0, 21.05, 3.3, 6.2, zp, zp + 4.4),  # RTC 배터리 커넥터
        fan_conn=box(65.25, 68.3, 49.0, 55.0, zp, zp + 4.5),  # 팬 커넥터 (4핀)
        sink_soc=box(26.1, 40.1, 15.8, 29.8, zp, zp + 9.0),  # SoC 중심 (33.1, 22.8)
        sink_ram=box(25.95, 40.45, 34.05, 44.05, zp, zp + 8.0),
        sink_rp1=box(53.9, 62.9, 30.5, 39.5, zp, zp + 7.0),  # RP1 중심 (58.4, 35.0)
        sink_pmic=box(8.2, 14.2, 12.2, 18.2, zp, zp + 7.0),
        sd=box(-2.5, 12.0, 22.0, 34.0, zb - 1.6, zb - 0.2),
        pins_below=box(66.0, 86.5, 1.5, 54.5, zb - 2.0, zb),
    )


def dummy_uturn(zp, board="pi4"):
    """Pi 아래쪽 USB 3.0 포트에 꽂은 U자 젠더와 케이블 플러그"""
    yc = BOARDS[board]["usb3"]
    zm = zp + USB_LOW_PORT_Z
    top = zm + UT_TOP
    bot = top - UT_H
    x0 = PI_FACE_X + UT_GAP
    x1 = x0 + UT_BASE_D
    ya, yb = yc - UT_W / 2, yc + UT_W / 2
    body = box(x0, x1, ya, yb, bot, top) + box(x1 - UT_ARM_L, x1, ya, yb, bot, bot + UT_ARM_T)
    zf = bot + UT_ARM_T / 2
    xo = x1 - UT_ARM_L  # 암 단자 입구
    plug = box(xo - PLUG_L, xo, yc - PLUG_W / 2, yc + PLUG_W / 2, zf - PLUG_T / 2, zf + PLUG_T / 2)
    relief = cyl_x(yc, zf, xo - PLUG_L - RELIEF_L, xo - PLUG_L + 0.1, 6.0)
    return dict(uturn=body, plug=plug + relief)


def dummy_ssd(x0, y0, z0, cable_dir):
    """SSD 와 SATA 어댑터. (x0, y0, z0): SSD 의 어댑터 쪽 모서리 최소 좌표. 어댑터는 -x 쪽.
    cable_dir: 케이블이 나가는 y 방향 (+1 또는 -1)"""
    ssd = box(x0, x0 + SSD_L, y0, y0 + SSD_W, z0, z0 + SSD_T)
    ad = box(x0 - AD_D, x0, y0, y0 + AD_L, z0 - 2.0, z0 - 2.0 + AD_T)
    zc = z0 - 2.0 + AD_T / 2
    if cable_dir > 0:
        relief = cyl_y(x0 - AD_D / 2, zc, y0 + AD_L - 0.1, y0 + AD_L + RELIEF_L, 6.0)
    else:
        relief = cyl_y(x0 - AD_D / 2, zc, y0 - RELIEF_L, y0 + 0.1, 6.0)
    return dict(ssd=ssd, adapter=ad + relief)


def dummy_fan(z_in, t=FAN_T, xy=FAN_XY, drop=0.0, recess=0.0):
    """팬과 고정 나사 4개 (머리는 뚜껑 윗면 또는 머리 자리 안, 너트는 팬 아래)

    drop: 팬 윗면이 뚜껑 안쪽 면보다 내려간 양 (팬 받침 두께), recess: 나사 머리 자리 깊이.
    머리 자리가 있을 때는 큰 머리(지름 6.6, 높이 2.5)를 가정해 자리에 들어가는지 확인."""
    cx, cy = xy
    h = FAN_PITCH / 2
    z_seat = z_in + TOP - recess
    z_fan = z_in - drop
    head_d, head_h = (6.6, 2.5) if recess > 0 else (5.6, 1.8)
    screws = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * h, cy + sy * h
            screws += [
                cyl(x, y, z_seat - SCREW_L, z_seat, 3.0),
                cyl(x, y, z_seat, z_seat + head_h, head_d),
                hex_z(x, y, z_fan - t - 2.4, z_fan - t, 5.0),
            ]
    fan = box(cx - FAN / 2, cx + FAN / 2, cy - FAN / 2, cy + FAN / 2, z_fan - t, z_fan)
    return dict(fan=fan, screws=fuse(screws))


__all__ = [n for n in dir() if not n.startswith("_")]
