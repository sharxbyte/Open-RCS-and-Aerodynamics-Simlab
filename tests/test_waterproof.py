"""Sonar refuses a body whose outside is not waterproof. Radar does not mind."""
from dataclasses import replace

import pytest

from rcsrange import glow, report, simulate, sphere, sweep
from rcsrange.materials import AIR, Material
from rcsrange.model import new_shape, put_inside
from rcsrange.project import Project, need_waterproof, water_problems
from rcsrange.stack import Layer, Stack

WOOD, OK = Stack("Wood", layers=[Layer("Oak, dry", 5e-3)]), Stack("Painted wood", layers=[Layer("Oak, dry", 5e-3), Layer("Copper", 1e-4)])


def pool(stack, depth=-50.0):
    p = Project()
    p.site.kind = "sea"
    p.models.append(replace(new_shape(p.new_id(), "Box", length=3.0, width=1.0, height=1.0), stacks=[stack]))
    p.add_item("sonar", -500, 0).pos[2] = -50.0
    p.add_item("object", 0, 0, model=p.models[0].id).pos[2] = depth
    p.sim = dict(duration=1.0, samples=2)
    assert p.site.has_water()
    return p


def test_every_sonar_calculation_refuses_to_run():
    p = pool(WOOD)
    m, e = p.models[0].id, p.emitters()[0]
    for go in (lambda: simulate.run(p), lambda: report.make(p, m, e.freq, True), lambda: sphere.all_directions(p, m, e.freq, True),
               lambda: sweep._setup(p, m, True), lambda: glow.make(p, e.id, [0.0])):
        with pytest.raises(ValueError, match="not waterproof.*Oak, dry .must stay dry.*waterproof outer layer"):
            go()
    assert "Sonar will not run" in water_problems(p)[0]
    sweep._setup(p, m, False)                                   # radar does not mind


def test_a_waterproof_outside_is_enough():
    need_waterproof(pool(OK), pool(OK).models[0])
    assert simulate.run(pool(OK))["rows"][0]["sonar"]
    assert simulate.run(pool(WOOD, 50.0))["rows"]               # above the water nothing gets wet
    box = pool(Stack("Bare")).models[0].edited()
    dry = put_inside(box, replace(box, V=box.V * .5, stacks=[WOOD]))
    need_waterproof(pool(OK), dry)                              # wood sealed inside a metal hull


def test_own_materials_need_a_rating():
    p = pool(Stack("Mine", layers=[Layer("Goo", 1e-3)]))
    p.materials["Goo"] = Material("Goo", custom=True)
    with pytest.raises(ValueError, match="Goo .not rated.*In water"):
        simulate.run(p)
    p.materials["Goo"] = Material("Goo", custom=True, water="waterproof")
    need_waterproof(p, p.models[0])
    need_waterproof(p, replace(p.models[0], stacks=[Stack("Gap", AIR)]))
