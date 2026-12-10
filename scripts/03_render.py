# %% [markdown]
# 렌더링. out/brep 의 형상을 읽어 그림을 out/img 에 저장
# - front, rear: 닫힌 상태
# - open: 뚜껑을 뺀 상태 (내부 부품 더미 포함)
# - explode: 분해 배치
# - snap: 스냅 탭 단면
# - pi5_open, pi5_rear, ports: Raspberry Pi 5 를 장착한 구성과 후면 포트 비교

# %% 준비
from pathlib import Path

import json

import numpy as np
import pyvista as pv
from build123d import Pos, import_brep
from PIL import Image, ImageDraw, ImageFont, ImageOps

from picase import m1_rack as rack
from picase.common import box
from picase.viz import DUMMY_COLORS, shot, to_mesh

OUT = Path(__file__).resolve().parents[1] / "out"
IMG = OUT / "img"
IMG.mkdir(exist_ok=True)
MODELS = ("m1_rack",)
COLORS = dict(
    m1_rack=dict(base="#4a5160", lid="#cfd4dc", ear_l="#8f98a8", ear_r="#8f98a8"),
)
TAB_X = dict(m1_rack=74.0)  # 단면을 낼 탭 위치

# %% 형상 읽기와 메시 변환
parts, dummies = {}, {}
for m in MODELS:
    d = OUT / "brep" / m
    parts[m] = {p.stem: import_brep(str(p)) for p in sorted(d.glob("*.brep")) if not p.stem.startswith(("dummy_", "alt_", "extra_", "bd_"))}
    dummies[m] = {p.stem[6:]: import_brep(str(p)) for p in sorted(d.glob("dummy_*.brep"))}
mesh = {m: {k: to_mesh(v) for k, v in parts[m].items()} for m in MODELS}
dmesh = {m: {k: to_mesh(v, tol=0.2) for k, v in dummies[m].items()} for m in MODELS}


def moved(msh, dz):
    c = msh.copy()
    c.translate((0, 0, dz), inplace=True)
    return c


# %% 닫힌 상태 (앞, 뒤)
for m in MODELS:
    closed = [(mesh[m][k], COLORS[m][k], 1.0) for k in mesh[m]]
    ut = [(dmesh[m][k], DUMMY_COLORS[k], 1.0) for k in ("uturn", "usb2", "usb3", "eth", "usbc", "hdmi0", "hdmi1", "audio")]
    shot(closed, str(IMG / f"{m}_front.png"), (-1.0, -0.85, 0.65))
    shot(closed + ut, str(IMG / f"{m}_rear.png"), (1.0, -0.75, 0.55))
    shot(closed + ut, str(IMG / f"{m}_rear_left.png"), (0.9, 1.0, 0.6))

# %% 뚜껑을 뺀 상태
for m in MODELS:
    items = [(mesh[m][k], COLORS[m][k], 1.0) for k in mesh[m] if k != "lid"]
    items += [(dmesh[m][k], DUMMY_COLORS[k], 1.0) for k in dmesh[m] if k != "pins_below"]
    shot(items, str(IMG / f"{m}_open.png"), (-0.55, -1.0, 1.15))
    shot(items, str(IMG / f"{m}_open_rear.png"), (1.0, 0.45, 0.9))

# %% 분해 배치
for m in MODELS:
    lift = dict(base=0, lid=85, ear_l=40, ear_r=40)
    items = [(moved(mesh[m][k], lift[k]), COLORS[m][k], 1.0) for k in mesh[m]]
    for k, v in dmesh[m].items():
        if k == "pins_below":
            continue
        dz = 0 if k in ("ssd", "adapter") else lift["lid"] if k in ("fan", "screws") else 34
        items.append((moved(v, dz), DUMMY_COLORS[k], 1.0))
    shot(items, str(IMG / f"{m}_explode.png"), (-0.8, -1.0, 0.45), zoom=1.15, size=(1500, 1500))

# %% 뚜껑 안쪽
for m in MODELS:
    shot([(mesh[m]["lid"], COLORS[m]["lid"], 1.0)], str(IMG / f"{m}_lid_inside.png"), (-0.5, -0.8, -1.0), up=(0, 0, -1))

# %% 스냅 탭 단면 (탭 중심을 지나는 두께 0.8 mm 판으로 잘라 낸 단면, 포트 쪽 벽 부근)
for m in MODELS:
    x = TAB_X[m]
    zs = json.loads((OUT / "brep" / m / "info.json").read_text())["ZS"]
    yb = min(v.bounding_box().min.Y for k, v in parts[m].items() if not k.startswith("ear"))
    slab = box(x - 0.4, x + 0.4, yb - 0.5, yb + 9.0, zs - 11.0, zs + 16.0)
    items = []
    for k in mesh[m]:
        if k.startswith("ear"):
            continue
        sec = parts[m][k] & slab
        if sec is not None and sec.volume > 1e-6:
            items.append((to_mesh(sec), COLORS[m][k], 1.0))
    shot(items, str(IMG / f"{m}_snap.png"), (1.0, 0.0, 0.0), zoom=1.0, parallel=True, size=(900, 1500))

# %% 귀를 뺀 구성 (홈 덮개 장착), 옆으로 세운 모습, 귀를 끼우는 모습
m1 = "m1_rack"
m1_info = json.loads((OUT / "brep" / m1 / "info.json").read_text())
cover = to_mesh(import_brep(str(OUT / "brep" / m1 / "alt_slot_cover.brep")))
covers = []
for dx, dy, ang in m1_info["alt_places"]["slot_cover"]:
    c = cover.copy()
    c.rotate_z(ang, point=(0, 0, 0), inplace=True)
    c.translate((dx, dy, 0), inplace=True)
    covers.append(c)
body = [(mesh[m1][k], COLORS[m1][k], 1.0) for k in ("base", "lid")]
noear = body + [(c, COLORS[m1]["ear_r"], 1.0) for c in covers]
shot(noear, str(IMG / "m1_rack_noear.png"), (-1.0, -0.85, 0.65))
shot(noear, str(IMG / "m1_rack_stand.png"), (-1.0, -0.55, 0.75), up=(0, -1, 0), zoom=1.0)  # 왼쪽 벽을 바닥으로 세움
ear_in = [(mesh[m1]["base"], COLORS[m1]["base"], 1.0)]
ear_in += [(moved(mesh[m1][k], 24), COLORS[m1][k], 1.0) for k in ("ear_l", "ear_r")]
shot(ear_in, str(IMG / "m1_rack_ear_insert.png"), (-0.9, -1.0, 0.55), zoom=1.35)

# %% 팬 나사 머리 자리 (뚜껑 윗면 확대, 나사 포함)
fx, fy = 30.5, 30.0
zt = m1_info["Z_TOP"]
win = (fx - 26, fx + 26, fy - 26, fy + 26, zt - 6, zt + 4)
fan_top = [(mesh[m1]["lid"].clip_box(win, invert=False), COLORS[m1]["lid"], 1.0), (dmesh[m1]["screws"].clip_box(win, invert=False), "#c9a227", 1.0)]
shot(fan_top, str(IMG / "m1_rack_fan_top.png"), (-0.5, -0.8, 0.9), zoom=1.3, size=(1300, 1000))
# 나사 두 개의 축을 지나는 단면 (뚜껑 윗판, 팬 받침, 나사, 팬)
slab = box(fx - 22, fx + 22, fy - 12.0, fy + 12.0, zt - 12.0, zt + 2.0)
fan_sec = [
    (to_mesh(parts[m1]["lid"] & slab), COLORS[m1]["lid"], 1.0),
    (to_mesh(dummies[m1]["screws"] & slab), "#c9a227", 1.0),
    (to_mesh(dummies[m1]["fan"] & slab), "#3a3f4a", 1.0),
]
shot(fan_sec, str(IMG / "m1_rack_fan_section.png"), (0.0, -1.0, 0.0), zoom=1.5, size=(1400, 620), parallel=True)

# %% 투명 PETG 전용 얇은 뚜껑 (안쪽 리브 배치, 조립 상태에서 내부가 비쳐 보이는 모습)
clear = to_mesh(import_brep(str(OUT / "brep" / m1 / "alt_lid_clear.brep")))
shot([(clear, "#bcd9e6", 1.0)], str(IMG / "m1_rack_lid_clear_inside.png"), (-0.5, -0.8, -1.0), up=(0, 0, -1))
# 윤곽선: 면마다 따로 나뉜 꼭짓점을 합친 뒤 꺾인 모서리만 추출
clear_edges = clear.clean(tolerance=1e-5).extract_feature_edges(feature_angle=35, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
see = [(mesh[m1][k], COLORS[m1][k], 1.0) for k in ("base", "ear_l", "ear_r")]
see += [(dmesh[m1][k], DUMMY_COLORS[k], 1.0) for k in dmesh[m1] if k != "pins_below"]
see += [(clear, "#9fd3e8", 0.25)] + ([(clear_edges, "#3b6d80", 1.0)] if clear_edges.n_points else [])
shot(see, str(IMG / "m1_rack_clear.png"), (-0.75, -0.8, 1.1), peel=True)
shot(see, str(IMG / "m1_rack_clear_top.png"), (0.0, 0.0, 1.0), up=(1, 0, 0), peel=True, parallel=True, zoom=1.5, size=(1400, 1300))

# %% 뚜껑 앞 가장자리 받침 턱 (베젤 안쪽에서 본 모습, 구멍 사이를 지나는 세로 단면)
ledge_win = (rack.X_F - 4.0, rack.X_F + 34.0, rack.YO_R - 1.0, 70.0, 14.0, rack.Z_TOP + 1.0)
shot([(mesh[m1]["base"].clip_box(ledge_win, invert=False), COLORS[m1]["base"], 1.0)], str(IMG / "m1_rack_ledge.png"), (1.0, 0.55, 0.8), zoom=1.35, size=(1400, 1000))
y_sec = 4.5 + 2 * 6.6 * np.sqrt(3) / 2  # 짝수 열 구멍 중심 (받침 턱이 끊기지 않는 자리)
sec = box(rack.X_F - 4.0, rack.X_F + 18.0, y_sec - 0.4, y_sec + 0.4, 22.0, rack.Z_TOP + 1.0)
ledge_sec = [(to_mesh(parts[m1][k] & sec), COLORS[m1][k], 1.0) for k in ("base", "lid")]
shot(ledge_sec, str(IMG / "m1_rack_ledge_section.png"), (0.0, -1.0, 0.0), zoom=1.5, size=(1100, 1200), parallel=True)

# %% 끼움 시험 조각 (베이스에 끼운 모습)
fit = to_mesh(import_brep(str(OUT / "brep" / m1 / "extra_fit_test.brep")))
shot([(mesh[m1]["base"], COLORS[m1]["base"], 1.0), (fit, "#e5a23c", 1.0)], str(IMG / "m1_rack_fit_test.png"), (-0.55, -1.0, 1.0))

# %% Raspberry Pi 5 장착 구성 (뚜껑을 뺀 모습, 뒤에서 본 모습, 두 보드의 후면 포트 비교)
pi5 = {p.stem[len("bd_pi5_") :]: to_mesh(import_brep(str(p)), tol=0.2) for p in sorted((OUT / "brep" / m1).glob("bd_pi5_*.brep"))}
d5 = {**pi5, **{k: v for k, v in dmesh[m1].items() if k not in m1_info["board_keys"]}}
items = [(mesh[m1][k], COLORS[m1][k], 1.0) for k in mesh[m1] if k != "lid"]
items += [(v, DUMMY_COLORS[k], 1.0) for k, v in d5.items() if k != "pins_below"]
shot(items, str(IMG / "m1_rack_pi5_open.png"), (-0.55, -1.0, 1.15))
closed = [(mesh[m1][k], COLORS[m1][k], 1.0) for k in mesh[m1]]
PORTS = ("uturn", "usb2", "usb3", "eth", "usbc", "hdmi0", "hdmi1")
shot(closed + [(d5[k], DUMMY_COLORS[k], 1.0) for k in PORTS], str(IMG / "m1_rack_pi5_rear.png"), (1.0, -0.75, 0.55))
port_win = (60.0, 110.0, -6.0, 64.0, m1_info["Z_BOT"] - 1.0, m1_info["Z_TOP"] + 1.0)
port_ims = []
for label, dset in (("Raspberry Pi 4", dmesh[m1]), ("Raspberry Pi 5", d5)):
    view = [(mesh[m1][k].clip_box(port_win, invert=False), COLORS[m1][k], 1.0) for k in ("base", "lid")]
    view += [(dset[k], "#3f6fb5" if k == "usb3" else DUMMY_COLORS[k], 1.0) for k in PORTS + (("audio",) if "audio" in dset else ())]
    tmp = IMG / "_port_tmp.png"
    shot(view, str(tmp), (1.0, -0.18, 0.2), zoom=1.45, size=(1100, 800))
    im = Image.open(tmp).convert("RGB")
    ImageDraw.Draw(im).text((30, 24), label, fill="#222222", font=ImageFont.load_default(size=40))
    port_ims.append(im)
    tmp.unlink()
ports_sheet = Image.new("RGB", (2200, 800), "white")
for i, im in enumerate(port_ims):
    ports_sheet.paste(im, (i * 1100, 0))
ports_sheet.save(IMG / "m1_rack_ports.png")

# %% 모아 보기 (앞, 뒤, 뚜껑을 뺀 상태, 분해 배치)
for m in MODELS:
    names = ("front", "rear", "open", "explode")
    ims = [ImageOps.pad(Image.open(IMG / f"{m}_{n}.png").convert("RGB"), (750, 525), color="white") for n in names]
    sheet = Image.new("RGB", (1500, 1050), "white")
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 2) * 750, (i // 2) * 525))
    sheet.save(IMG / f"{m}_sheet.png")
print("저장:", sorted(p.name for p in IMG.glob("*.png")))
