from dataclasses import replace

import numpy as np
import pytest

from rcsrange import cad
from rcsrange.model import (SHAPES, Model, areas, both_faces, edge_chain, extrude, face_geometry, find_symmetry, import_model, join_parts, make_shape,
                            merge_close, mirror_half, morph, new_shape, refine, round_edges, round_some, scaled, sharp_edges, tidy)
from rcsrange.rcs import Body, direction, scatter


def box(**k):
    """A box made of triangles, with symmetry off."""
    return solid(**k).edited(mirror=None)


def solid(kind="Box", **k):
    return replace(new_shape(1, kind, **{**(dict(length=.4, width=.3, height=.2) if kind == "Box" else {}), **k}), mirror=None)


def edge_of(m, p, q):
    """The sharp edge of a box running between two corners."""
    f = lambda x: int(np.argmin(np.linalg.norm(m.V - x, axis=1)))
    return np.array([[f(p), f(q)]])


A, B = np.array([.2, .15, -.1]), np.array([.2, .15, .1])


def test_rounding_one_edge_leaves_the_rest():
    m, r = box(), .03
    m.locked[:] = True
    m.locked[edge_of(m, A, B)] = False
    out = round_some(m, edge_of(m, A, B), [], r)
    assert out.mesh().is_watertight
    assert out.mesh().volume == pytest.approx(.4 * .3 * .2 - (1 - np.pi / 4) * r ** 2 * .2, rel=2e-3)
    assert out.locked.sum() == 6
    for v in m.V[m.locked]:
        assert np.linalg.norm(out.V - v, axis=1).min() < 1e-12                     # nothing locked has moved
    c = np.array([.2 - r, .15 - r])                                                # the curve lies on the wanted circle
    near = out.V[(out.V[:, 0] > c[0] + 1e-6) & (out.V[:, 1] > c[1] + 1e-6)]
    assert len(near) > 8 and np.allclose(np.hypot(*(near[:, :2] - c).T), r, atol=r * .012)
    u = direction(np.linspace(20, 70, 20), 0)
    s = [scatter(Body.of(x), 10e9, u).sigma.mean() for x in (m, out)]
    assert s[1] != pytest.approx(s[0], rel=.05)
    m.locked[:] = True
    with pytest.raises(ValueError, match="locked"):
        round_some(m, edge_of(m, A, B), [], r)


def test_rounding_meeting_edges_and_an_inside_edge():
    m, r = box(), .03
    e = sharp_edges(m)
    top = e[(m.V[e][..., 2] > 0).all(1)]
    out = round_some(m, top, [], r)
    k = (1 - np.pi / 4) * r ** 2
    assert out.mesh().is_watertight
    assert out.mesh().volume == pytest.approx(.024 - k * 1.4 + 4 * k * .2234 * r * 1, rel=2e-3)
    every = round_some(m, e, [], r)                    # all edges: the same as a fully rounded box
    a, b, c = .4 - 2 * r, .3 - 2 * r, .2 - 2 * r
    full = a * b * c + 2 * r * (a * b + b * c + c * a) + np.pi * r ** 2 * (a + b + c) + 4 / 3 * np.pi * r ** 3
    assert every.mesh().is_watertight and every.mesh().volume == pytest.approx(full, rel=3e-3)
    import trimesh
    t = trimesh.boolean.difference([m.mesh(), trimesh.creation.box((.2, .4, .1), trimesh.transformations.translation_matrix([.1, 0, .05]))])
    t.merge_vertices()
    step = Model(1, "Step", np.asarray(t.vertices), np.asarray(t.faces))
    out = round_some(step, edge_of(step, [0, -.15, 0], [0, .15, 0]), [], r)
    assert out.mesh().volume - t.volume == pytest.approx(k * .3, rel=.02)


def test_rounding_a_corner_and_a_curved_edge():
    m = box()
    i = int(np.argmin(np.linalg.norm(m.V - B, axis=1)))
    out = round_some(m, [], [i], .02)
    assert out.mesh().is_watertight and np.linalg.norm(out.V - B, axis=1).min() > .005
    assert np.linalg.norm(out.V + B, axis=1).min() < 1e-9
    c = new_shape(1, "Cylinder", radius=.1, height=.2).edited(mirror=None)
    e = sharp_edges(c)
    top = edge_chain(c, e[np.argmax(c.V[e].mean(1)[:, 2])])
    assert abs(len(top) - 96) < 2 and np.ptp(c.V[top][..., 2]) == 0
    out = round_some(c, top, [], .02)
    assert out.mesh().is_watertight
    gone = c.mesh().volume - out.mesh().volume
    assert gone == pytest.approx((1 - np.pi / 4) * .02 ** 2 * 2 * np.pi * (.1 - .02 * .2234), rel=.03)     # Pappus


@pytest.fixture(scope="module")
def step(tmp_path_factory):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.IGESControl import IGESControl_Writer
    from OCP.STEPControl import STEPControl_StepModelType, STEPControl_Writer
    d = tmp_path_factory.mktemp("cad")
    b = BRepPrimAPI_MakeBox(400., 300., 200.).Shape()
    w = STEPControl_Writer()
    w.Transfer(b, STEPControl_StepModelType.STEPControl_AsIs)
    w.Write(str(d / "box.step"))
    (d / "rod.brep").write_bytes(cad.to_bytes(BRepPrimAPI_MakeCylinder(5., 20.).Shape()))
    w = IGESControl_Writer()
    w.AddShape(b)
    w.ComputeModel()
    w.Write(str(d / "box.igs"))
    return d


def test_cad_import_and_exact_rounding(step, tmp_path):
    from rcsrange.project import Project
    m, w = import_model(1, step / "box.step")
    assert not w and np.ptp(m.V, axis=0) == pytest.approx([.4, .3, .2]) and m.mesh().is_watertight
    r = .03
    out = round_some(m, edge_of(m, A, B), [], r)
    assert out.mesh().is_watertight and out.cad
    c = np.array([.2 - r, .15 - r])
    near = out.V[(out.V[:, 0] > c[0] + 1e-6) & (out.V[:, 1] > c[1] + 1e-6)]
    assert len(near) > 8 and np.allclose(np.hypot(*(near[:, :2] - c).T), r, atol=1e-9)
    p = Project(models=[out])
    p.save(tmp_path / "a.rcsproj")
    back = Project.load(tmp_path / "a.rcsproj").models[0]
    again = round_some(back, edge_of(back, A * [-1, 1, 1], B * [-1, 1, 1]), [], .02)      # still a CAD solid after saving
    assert again.mesh().volume == pytest.approx(.024 - (1 - np.pi / 4) * (r ** 2 + .02 ** 2) * .2, rel=1e-3)
    with pytest.raises(ValueError, match="radius"):
        round_some(m, edge_of(m, A, B), [], .5)
    assert morph(m, [0], [0, 0, .01]).cad is None
    rod, _ = import_model(1, step / "rod.brep", "mm")
    assert np.ptp(rod.V, axis=0) == pytest.approx([.01, .01, .02], rel=.01) and rod.mesh().is_watertight
    assert np.ptp(import_model(1, step / "box.igs")[0].V, axis=0) == pytest.approx([.4, .3, .2])
    (tmp_path / "bad.step").write_text("not a step file")
    with pytest.raises(ValueError):
        import_model(1, tmp_path / "bad.step")


def test_rigid_bend_keeps_lengths():
    m = refine(new_shape(1, "Flat plate", length=1.0, width=.2).edited(mirror=None), .04)
    end, hold = np.nonzero(m.V[:, 0] > .49)[0], m.V[:, 0] < -.4
    m.locked = hold
    e = np.unique(np.sort(np.concatenate([m.F[:, [0, 1]], m.F[:, [1, 2]], m.F[:, [2, 0]]]), 1), axis=0)
    L = lambda x: np.linalg.norm(x.V[e[:, 0]] - x.V[e[:, 1]], axis=1)
    soft, hard = [morph(m, end, [-.12, 0, .4], 2.0, rigid=q) for q in (False, True)]
    s1, s2 = [np.abs(L(x) / L(m) - 1).mean() for x in (soft, hard)]
    assert s2 < .5 * s1
    for x in (soft, hard):
        assert np.array_equal(x.V[hold], m.V[hold]) and np.allclose(x.V[end] - m.V[end], [-.12, 0, .4])


def test_merge_by_distance():
    a = box()
    V = np.vstack([a.V, a.V + [.4 + 1e-5, 0, 0]])
    m = Model(1, "two", V, np.vstack([a.F, a.F + len(a.V)]))
    out = merge_close(m, 1e-4)
    assert len(out.V) == 12 and merge_close(m, 1e-7) is m
    m.locked[:] = True
    with pytest.raises(ValueError, match="locked"):
        merge_close(m, 1e-4)


def test_tidy_evens_out_a_stretched_mesh():
    m = refine(box(), .05)
    i = int(np.argmax(m.V @ [1, 1, 1]))
    m.locked[i] = True
    far = m.edited(V=m.V * [3, 1, 1])
    m2 = tidy(far, .05)

    def worst(x):
        t = x.V[x.F]
        s = np.linalg.norm(t - np.roll(t, 1, 1), axis=2)
        return s.max(), s.min(), np.percentile(x.mesh().face_angles.min(1), 5)
    assert m2.mesh().is_watertight and m2.mesh().volume == pytest.approx(far.mesh().volume, rel=1e-9)
    assert worst(m2)[0] <= .05 * 4 / 3 + 1e-9 and worst(m2)[2] > worst(far)[2]
    assert np.linalg.norm(m2.V - far.V[i], axis=1).min() < 1e-12 and m2.locked.sum() == 1
    assert areas(m2).max() == 5
    crowded = refine(box(), .02)
    less = tidy(crowded, .1)
    assert len(less.F) < .5 * len(crowded.F) and less.mesh().is_watertight
    assert less.mesh().volume == pytest.approx(.024, rel=1e-9)


def facing(m, n):
    return np.nonzero(face_geometry(m.V, m.F)[1] @ n > .99999)[0]


def counts(m):
    """Real faces, edges and corners."""
    return len(np.unique(m.part)), len(np.unique(m.wire[:, 2])) if len(m.wire) else 0, len(m.corners)


@pytest.mark.parametrize("kind,want", [("Box", (6, 12, 8)), ("Cylinder", (3, 2, 0)), ("Cone", (2, 1, 1)), ("Sphere", (1, 0, 0)), ("Flat plate", (1, 4, 4)),
                                       ("Regular polygon", (1, 6, 6)), ("Three-sided corner", (3, 9, 7))])
def test_a_basic_shape_has_its_real_faces_and_the_same_echo(kind, want):
    m = new_shape(1, kind)
    assert m.cad and counts(m) == want
    V, F = make_shape(kind, **SHAPES[kind])
    u = direction(np.arange(0, 360, 17.3), 12)
    a, b = [10 * np.log10(scatter(Body.of(x), 10e9, u).sigma.mean()) for x in (m, Model(1, "mesh", V, F))]
    assert a == pytest.approx(b, abs=.1)


def test_edits_keep_a_solid():
    m, k = solid(), (1 - np.pi / 4) * .02 ** 2
    top = facing(m, [0, 0, 1])
    up = morph(m, np.unique(m.F[top]), [.05, 0, .1])
    for out, vol in ((up, .036), (extrude(m, top, .1), .036), (extrude(m, top, -.05), .018), (scaled(m, 2), .192),
                     (morph(m, np.arange(8), [1, 2, 3]), .024)):
        assert out.cad and counts(out) == (6, 12, 8) and out.mesh().volume == pytest.approx(vol)
    assert round_edges(m, .02).mesh().volume < .024 - k * 3.2 and round_edges(m, .02).cad
    both = join_parts(m, [morph(solid(), np.arange(8), [.1, 0, .1])])
    assert both.cad and counts(both)[0] == 10 and both.mesh().volume == pytest.approx(.024 * 2 - .3 * .3 * .1)
    rod = solid("Cylinder")
    long = morph(rod, np.unique(rod.F[facing(rod, [0, 0, 1])]), [0, 0, .1])
    assert long.cad and counts(long) == (3, 2, 0) and long.mesh().volume == pytest.approx(rod.mesh().volume * 1.25, rel=1e-3)
    wall = np.argmax(face_geometry(rod.V, rod.F)[1] @ [1, 0, 0])
    assert morph(m, [0], [0, 0, .01]).cad is None and morph(rod, rod.F[wall], [.01, 0, 0]).cad is None


def test_stacks_and_locks_follow_the_real_faces(tmp_path):
    from rcsrange.project import Project
    from rcsrange.stack import Stack
    m = solid()
    top = facing(m, [0, 0, 1])
    fs = m.face_stack.copy()
    fs[top] = 1
    low = m.V[:, 2] < 0
    m = replace(m, face_stack=fs, stacks=[Stack(), Stack("Top")], locked=low)
    out = round_some(m, edge_of(m, [.2, .15, .1], [-.2, .15, .1]), [], .03)
    lab = facing(out, [0, 0, 1])
    assert (out.face_stack[lab] == 1).all() and (out.face_stack[facing(out, [0, 0, -1])] == 0).all() and out.locked.sum() == 4
    p = Project(models=[out, new_shape(2, "Cone")])
    p.save(tmp_path / "a.rcsproj")
    import zipfile
    names = zipfile.ZipFile(tmp_path / "a.rcsproj").namelist()
    assert not any("model1_V." in n or "model2" in n for n in names)               # the pieces are not saved
    a, b = Project.load(tmp_path / "a.rcsproj").models
    assert np.allclose(a.V, out.V) and (a.face_stack == out.face_stack).all() and (a.locked == out.locked).all() and b.cad and b.mirror
    with pytest.raises(ValueError, match="locked"):
        round_some(m, edge_of(m, A, B), [], .03)


def test_a_project_from_before_solids_still_opens(tmp_path):
    """Version 1 saved a box as a recipe with one stack per triangle."""
    import io
    import json
    import zipfile

    from rcsrange.project import Project
    V, F = make_shape("Box", **SHAPES["Box"])
    fs = (face_geometry(V, F)[1] @ [0, 0, 1] > .9).astype(np.uint16)
    st = [dict(name=n, base="Perfect conductor", tile=None, direction=None, fade=True, layers=[]) for n in "ab"]
    q = Project()._pack()[0] | dict(format=1, models=[dict(id=1, name="Old", recipe=dict(kind="Box", **SHAPES["Box"]), face_stack="fs", stacks=st)])
    b = io.BytesIO()
    np.save(b, fs)
    with zipfile.ZipFile(tmp_path / "a.rcsproj", "w") as z:
        z.writestr("project.json", json.dumps(q))
        z.writestr("arrays/fs.i8.npy", b.getvalue())
    m = Project.load(tmp_path / "a.rcsproj").models[0]
    assert m.cad and m.name == "Old" and m.mirror is None
    assert sorted(np.nonzero(m.face_stack)[0]) == sorted(facing(m, [0, 0, 1]))


def test_an_edit_on_one_side_is_made_on_the_other():
    m = new_shape(1, "Box")
    assert m.mirror == (0, 1, 0, 0)
    same = lambda x: find_symmetry(x)[1] < 1e-6
    i = int(np.argmax(m.V @ [1, 1, 1]))
    up, out = morph(m, [i], [0, 0, .05]), morph(m, [i], [0, .02, .05])
    assert up.cad and same(up) and up.mesh().volume == pytest.approx(.027)
    assert out.cad is None and same(out) and np.ptp(out.V[:, 1]) == pytest.approx(.34)
    side = extrude(m, facing(m, [0, 1, 0]), .05)
    assert side.cad and counts(side) == (6, 12, 8) and np.ptp(side.V[:, 1]) == pytest.approx(.4)
    one = round_some(m, edge_of(m, A, B), [], .03)
    assert one.mesh().volume == pytest.approx(.024 - 2 * (1 - np.pi / 4) * .03 ** 2 * .2, rel=1e-3) and find_symmetry(one)[1] < 1e-3
    t = m.edited()
    for out in (extrude(t, facing(t, [0, 1, 0]), .05), round_some(t, [], [i], .02), morph(refine(t, .1), [i], [0, 0, .05], .1)):
        assert out.cad is None and out.mesh().is_watertight and find_symmetry(out)[1] < .01
    assert len(both_faces(m, facing(m, [0, 1, 0])[:1])) == 4 and len(both_faces(m, facing(m, [0, 0, 1])[:1])) == 2


@pytest.mark.parametrize("uneven,ask", [(.03, True), (.1, False)])
def test_a_nearly_symmetric_import_is_noticed(uneven, ask):
    a = new_shape(1, "Faceted aircraft")
    left = a.V[:, 1] > 1e-6
    for ax in (1, 2):
        V = a.V.copy()
        V[left, ax] += uneven * a.V[left, 1]
        m = a.edited(V=V, mirror=None)
        plane, u = find_symmetry(m)
        assert (u <= .05) == ask and u == pytest.approx(uneven, rel=.1) and np.allclose(plane, (0, 1, 0, 0))
        for side in (1, -1):
            out = mirror_half(replace(m, mirror=plane), side)
            assert out.mesh().is_watertight and find_symmetry(out)[1] < 1e-3


def test_mirroring_a_solid_keeps_it_one():
    m = solid()
    m = replace(morph(m, np.nonzero(m.V[:, 1] > 0)[0], [0, .05, 0]), mirror=(0, 1.0, 0, 0))
    assert counts(mirror_half(m, 1)) == (6, 12, 8) and mirror_half(m, 1).mesh().volume == pytest.approx(.032)
    assert mirror_half(m, -1).mesh().volume == pytest.approx(.024)
    ball = new_shape(1, "Sphere")
    assert mirror_half(ball, 1).mesh().volume == pytest.approx(ball.mesh().volume, rel=1e-3)
