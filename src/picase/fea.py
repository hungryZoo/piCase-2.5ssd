"""선형 탄성 유한요소 해석 도우미 (gmsh 사면체 메시, scikit-fem 2차 사면체 요소)"""
import gmsh
import numpy as np
from scipy.sparse.linalg import splu
from skfem import Basis, ElementTetP2, ElementVector, FacetBasis, LinearForm, MeshTet, asm
from skfem.models.elasticity import lame_parameters, linear_elasticity

ELEM = ElementVector(ElementTetP2())


def tet_mesh(path, h, h_min=0.4, refine=()):
    """BREP 파일을 gmsh 로 읽어 사면체 메시 생성. h: 요소 크기 상한.
    refine: [((x0, x1, y0, y1, z0, z1), 크기)] 상자 안에서만 쓰는 작은 요소 크기"""
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.importShapes(str(path))
    gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h_min)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    if refine:
        ids = []
        for (x0, x1, y0, y1, z0, z1), size in refine:
            f = gmsh.model.mesh.field.add("Box")
            for k, v in dict(VIn=size, VOut=h, XMin=x0, XMax=x1, YMin=y0, YMax=y1, ZMin=z0, ZMax=z1, Thickness=3.0 * size).items():
                gmsh.model.mesh.field.setNumber(f, k, v)
            ids.append(f)
        fm = gmsh.model.mesh.field.add("Min")
        gmsh.model.mesh.field.setNumbers(fm, "FieldsList", ids)
        gmsh.model.mesh.field.setAsBackgroundMesh(fm)
    gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    _, _, conn = gmsh.model.mesh.getElements(3)
    gmsh.finalize()
    lut = np.zeros(int(tags.max()) + 1, dtype=np.int64)
    lut[tags.astype(np.int64)] = np.arange(len(tags))
    t = lut[np.asarray(conn[0], dtype=np.int64)].reshape(-1, 4)
    used = np.unique(t)
    remap = np.full(len(tags), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    return MeshTet(np.ascontiguousarray(xyz.reshape(-1, 3)[used].T), np.ascontiguousarray(remap[t].T))


def pin_321(mesh, basis, z, tol=1e-3):
    """높이 z 인 면 위의 꼭짓점 세 개로 강체 운동 6개만 막는 구속 (형상 변형은 막지 않음). 고정 자유도 배열 반환"""
    idx = np.flatnonzero(np.abs(mesh.p[2] - z) < tol)
    xy = mesh.p[:2, idx]
    a = idx[np.argmin(np.hypot(*(xy - xy.mean(axis=1, keepdims=True))))]
    b = idx[np.argmax(xy[0] - mesh.p[0, a] - 0.2 * np.abs(xy[1] - mesh.p[1, a]))]
    c = idx[np.argmax(np.abs(xy[1] - mesh.p[1, a]) - 0.2 * np.abs(xy[0] - mesh.p[0, a]))]
    nd = basis.nodal_dofs
    return np.array([nd[0, a], nd[1, a], nd[2, a], nd[1, b], nd[2, b], nd[2, c]])


def elastic_model(mesh, E, nu, fixed):
    """강성 행렬 조립과 분해. fixed: 고정 자유도 배열 또는 basis 를 받아 배열을 돌려주는 함수"""
    basis = Basis(mesh, ELEM, intorder=2)
    K = asm(linear_elasticity(*lame_parameters(E, nu)), basis)
    dofs = fixed(basis) if callable(fixed) else fixed
    free = basis.complement_dofs(dofs)
    lu = splu(K[free][:, free].tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options=dict(SymmetricMode=True))
    return dict(mesh=mesh, basis=basis, free=free, lu=lu, ndof=K.shape[0], E=E, nu=nu)


def solve(model, f):
    u = np.zeros(model["ndof"])
    u[model["free"]] = model["lu"].solve(f[model["free"]])
    return u


def facets_in_box(mesh, box):
    """경계 면 가운데 중심이 상자 (x0, x1, y0, y1, z0, z1) 안에 있는 것"""
    x0, x1, y0, y1, z0, z1 = box
    return mesh.facets_satisfying(
        lambda x: (x[0] > x0) & (x[0] < x1) & (x[1] > y0) & (x[1] < y1) & (x[2] > z0) & (x[2] < z1), boundaries_only=True
    )


def unit_force(mesh, facets, direction):
    """면 묶음에 면적 비례로 나눠 준 합계 1 N 의 힘 벡터. direction: 단위 방향 (x, y, z)"""
    d = np.asarray(direction, dtype=float)

    @LinearForm
    def form(v, w):
        return d[0] * v.value[0] + d[1] * v.value[1] + d[2] * v.value[2]

    @LinearForm
    def area(v, w):
        return v.value[0]

    fb = FacetBasis(mesh, ELEM, facets=facets, intorder=2)
    return asm(form, fb) / asm(area, fb).sum()


def von_mises(model, u):
    """요소별 등가 응력 최댓값 (요소 꼭짓점에서 계산) 과 요소 중심 좌표"""
    lam, mu = lame_parameters(model["E"], model["nu"])
    ref = (np.array([[0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]]), np.full(4, 1.0 / 24.0))
    g = Basis(model["mesh"], ELEM, quadrature=ref).interpolate(u).grad
    eps = 0.5 * (g + g.transpose(1, 0, 2, 3))
    tr = eps[0, 0] + eps[1, 1] + eps[2, 2]
    s = 2.0 * mu * eps
    for i in range(3):
        s[i, i] += lam * tr
    vm = np.sqrt(
        0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2)
        + 3.0 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[0, 2] ** 2)
    )
    return vm.max(axis=1), model["mesh"].p[:, model["mesh"].t].mean(axis=1)
