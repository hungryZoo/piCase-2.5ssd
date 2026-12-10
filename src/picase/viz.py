"""pyvista 오프스크린 렌더링 도우미"""
import numpy as np
import pyvista as pv

pv.OFF_SCREEN = True

DUMMY_COLORS = dict(
    pcb="#2e8b57", usb2="#b8bcc4", usb3="#b8bcc4", eth="#b8bcc4", usbc="#b8bcc4", hdmi0="#b8bcc4", hdmi1="#b8bcc4",
    audio="#303030", gpio="#202020", sink_soc="#d6dade", sink_ram="#d6dade", sink_usb="#d6dade", sd="#c0392b",
    pins_below="#8a8f98", csi="#e8e4d8", dsi="#e8e4d8", screws="#8f96a0", uturn="#151515", plug="#3a3a3a", ssd="#1c1c1e", adapter="#2a2a2c", fan="#101010",
    # Raspberry Pi 5 에만 있는 부품
    mipi0="#e8e4d8", mipi1="#e8e4d8", pcie="#e8e4d8", poe="#202020", button="#f2f2f2", uart="#e8e4d8", bat="#e8e4d8", fan_conn="#e8e4d8",
    sink_rp1="#d6dade", sink_pmic="#d6dade",
)


def to_mesh(part, tol=0.06, ang=0.25):
    verts, tris = part.tessellate(tol, ang)
    v = np.array([(p.X, p.Y, p.Z) for p in verts], dtype=float)
    f = np.hstack([np.full((len(tris), 1), 3), np.array(tris)]).ravel()
    return pv.PolyData(v, f)


def shot(items, path, direction, up=(0, 0, 1), size=(1500, 1050), zoom=1.25, edges=True, parallel=False, peel=False):
    """items: [(mesh, color, opacity)]. direction: 대상에서 카메라를 향하는 벡터. peel: 반투명 면의 앞뒤 순서를 맞춰 그림"""
    p = pv.Plotter(off_screen=True, window_size=size)
    p.set_background("white")
    if peel:
        p.enable_depth_peeling(number_of_peels=10, occlusion_ratio=0.0)
    for mesh, color, op in items:
        p.add_mesh(mesh, color=color, opacity=op, smooth_shading=False, specular=0.15, ambient=0.25, diffuse=0.8)
        if edges and op >= 0.99 and mesh.n_lines == 0:  # 선으로만 된 메시(윤곽선)는 그대로 그림
            fe = mesh.extract_feature_edges(feature_angle=35, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
            if fe.n_cells and fe.n_points:
                p.add_mesh(fe, color="#222222", line_width=1.2)
    b = np.array(pv.merge([m for m, _, _ in items]).bounds).reshape(3, 2)
    c = b.mean(axis=1)
    d = np.array(direction, dtype=float)
    d /= np.linalg.norm(d)
    r = np.linalg.norm(b[:, 1] - b[:, 0])
    p.camera_position = [tuple(c + d * r * 2.2), tuple(c), up]
    if parallel:
        p.enable_parallel_projection()
    p.camera.zoom(zoom)
    p.enable_anti_aliasing("ssaa")
    p.screenshot(path)
    p.close()
