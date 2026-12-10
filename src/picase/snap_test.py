"""스냅 탭 시험편. 본 출력 전에 프린터와 필라멘트 조합에서 끼움 강도를 확인하는 작은 조각 한 쌍

구성: base (벽 조각과 포켓), lid (스커트 조각과 탭)
"""
from .common import *

NAME = "snap_test"
ZS = 14.0
W = 30.0
H_LID = 22.0


def build():
    s = snap_set(ZS, [(0.0, 0.0, "+y")], pad="floor", pad_floor=-0.1)
    lip_a, rab_a = lip_x(-W / 2, -8.3, -WALL, +1, ZS)
    lip_b, rab_b = lip_x(8.3, W / 2, -WALL, +1, ZS)
    base = fuse(
        [
            box(-W / 2, W / 2, -14.0, 0.0, -FLOOR, 0.0),
            box(-W / 2, W / 2, -WALL, 0.0, -0.1, ZS),
            box(-W / 2, -W / 2 + 2.0, -14.0, -WALL + 0.1, -0.1, ZS),
            box(W / 2 - 2.0, W / 2, -14.0, -WALL + 0.1, -0.1, ZS),
            lip_a,
            lip_b,
        ]
        + s["base_add"]
    )
    base = cut(base, s["base_cut"])
    lid = fuse(
        [
            box(-W / 2, W / 2, -14.0, 0.0, ZS + H_LID, ZS + H_LID + TOP),
            box(-W / 2, W / 2, -WALL, 0.0, ZS, ZS + H_LID + 0.1),
            box(-W / 2, -W / 2 + 2.0, -14.0, -WALL - LIP_T - CLR - 0.2, ZS + 0.3, ZS + H_LID + 0.1),
            box(W / 2 - 2.0, W / 2, -14.0, -WALL - LIP_T - CLR - 0.2, ZS + 0.3, ZS + H_LID + 0.1),
        ]
    )
    lid = cut(lid, [rab_a, rab_b] + s["lid_cut"])
    lid = fuse([lid] + s["lid_add"])
    return dict(name=NAME, parts=dict(base=base, lid=lid), dummies={}, info=dict(ZS=ZS))
