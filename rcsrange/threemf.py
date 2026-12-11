"""3MF files: a zip of XML parts, with objects that may be made of other objects and may lie in parts of their own.

Follows the 3MF Consortium's core specification (units, components, build items, transforms) and its production extension
(p:path names the part that holds an object): https://github.com/3MFConsortium/spec_core and spec_production. Numbers are read in blocks, because one file can hold a gigabyte of text.
Colours, supports, beams and slices are left out.
"""
from __future__ import annotations

import re
import zipfile

import numpy as np

UNIT = {"micron": 1e-6, "millimeter": 1e-3, "centimeter": 1e-2, "inch": .0254, "foot": .3048, "meter": 1.0}
BLOCK = 1 << 25
BLANK = bytes(c if chr(c) in "0123456789.+-eE" else 32 for c in range(256))
TAG = re.compile(rb"<(/?)(?:\w+:)?(model|object|component|item|vertices|triangles|mesh|build)\b([^>]*?)(/?)>")
ATTR = re.compile(rb'([\w:]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')')
CORNERS = [re.compile(rb'\b' + k + rb'\s*=\s*["\']\s*([^"\'\s]+)') for k in (b"x", b"y", b"z", b"v1", b"v2", b"v3")]


def _numbers(text, kind, dtype):
    """The three numbers of every vertex or triangle in a block of whole tags."""
    n = text.count(b"<vertex" if kind == "vertices" else b"<triangle")
    if not n and not text.count(b":vertex") and not text.count(b":triangle"):
        return np.zeros((0, 3), dtype)
    if kind == "vertices":
        plain = text.replace(b"<vertex", b" ")
    else:
        plain = text.replace(b"<triangle", b" ").replace(b"v1=", b" ").replace(b"v2=", b" ").replace(b"v3=", b" ")
    if not re.search(rb"[A-DF-Za-df-wG-Z:!]", plain.translate(None, b"xyz")):            # nothing but the three numbers
        a = np.array(plain.translate(BLANK).split(), dtype)
        if len(a) == 3 * n:
            return a.reshape(-1, 3)
    r = CORNERS[:3] if kind == "vertices" else CORNERS[3:]                                # colours and the like between them
    c = [np.array(x.findall(text), dtype) for x in r]
    if len({len(x) for x in c}) != 1:
        raise ValueError("The 3MF file has a vertex or a triangle that cannot be read")
    return np.stack(c, 1)


def _matrix(text):
    """3 x 4 numbers, row vectors: a point p becomes p @ M[:3] + M[3]."""
    if not text:
        return np.vstack([np.eye(3), np.zeros(3)])
    a = np.array(text.split(), float)
    if len(a) != 12:
        raise ValueError("The 3MF file has a placement that cannot be read")
    return a.reshape(4, 3)


def _attrs(text):
    return {k.decode().split(":")[-1]: (a or b).decode() for k, a, b in ATTR.findall(text)}


def _part(f, total, step):
    """(unit, {object id: dict(V, F, parts)}, [build items]) of one model part, read as a stream."""
    unit, objects, items, cur, inside, buf, blocks, read = "millimeter", {}, [], None, None, b"", [], 0
    while True:
        new = f.read(BLOCK)
        read += len(new)
        step(read, total)
        buf += new
        at = 0
        while True:
            if inside:                                         # in a list of numbers: take whole tags up to its end
                end = re.compile(rb"</(?:\w+:)?" + inside.encode() + rb"\s*>").search(buf, at)
                cut = end.start() if end else buf.rfind(b">", at) + 1
                if cut > at:
                    blocks.append(_numbers(buf[at:cut], inside, np.float64 if inside == "vertices" else np.int64))
                    at = cut
                if not end:
                    break
                if cur is not None:
                    cur["V" if inside == "vertices" else "F"] = np.concatenate(blocks) if blocks else np.zeros((0, 3))
                blocks, inside, at = [], None, end.end()
                continue
            t = TAG.search(buf, at)
            if not t:
                at = max(at, buf.rfind(b"<", at))
                break
            at = t.end()
            shut, name, a = t[1], t[2].decode(), _attrs(t[3])
            if shut:
                cur = None if name == "object" else cur
            elif name == "model":
                unit = a.get("unit", unit)
            elif name == "object":
                cur = objects[a["id"]] = dict(V=np.zeros((0, 3)), F=np.zeros((0, 3), np.int64), parts=[], type=a.get("type", "model"))
            elif name == "component" and cur is not None:
                cur["parts"].append((a.get("path"), a["objectid"], _matrix(a.get("transform"))))
            elif name == "item":
                items.append((a.get("path"), a["objectid"], _matrix(a.get("transform"))))
            elif name in ("vertices", "triangles") and not t[4]:
                inside = name
        buf = buf[at:]
        if not new:
            break
    if unit not in UNIT:
        raise ValueError(f"The 3MF file uses an unknown unit, “{unit}”")
    return unit, objects, items


def read(path, progress=lambda x: None):
    """(V in metres, F) of everything the file would print."""
    with zipfile.ZipFile(path) as z:
        names = {n.lower().lstrip("/"): n for n in z.namelist()}
        root = next((m for m in re.findall(r'Target\s*=\s*"([^"]+)"', z.read(names["_rels/.rels"]).decode("utf-8", "replace")) if m.lower().endswith(".model")),
                    None) if "_rels/.rels" in names else None
        root = names.get((root or "3D/3dmodel.model").lower().lstrip("/")) or next((n for n in z.namelist() if n.lower().endswith(".model")), None)
        if root is None:
            raise ValueError("The 3MF file holds no model")
        size, done, parts = max(1, sum(i.file_size for i in z.infolist() if i.filename.lower().endswith(".model"))), [0], {}

        def part(p):
            n = names.get(p.lower().lstrip("/"))
            if n is None:
                raise ValueError(f"The 3MF file refers to a part that is not there: {p}")
            if n not in parts:
                with z.open(n) as f:
                    parts[n] = _part(f, z.getinfo(n).file_size, lambda r, t: progress(.95 * min(1, (done[0] + r) / size)))
                done[0] += z.getinfo(n).file_size
            return n, parts[n]

        Vs, Fs, count = [], [], 0

        def place(where, oid, M, depth):
            nonlocal count
            n, (_, objects, _) = part(where)
            if oid not in objects or depth > 20:
                raise ValueError("The 3MF file refers to an object that is not there")
            o = objects[oid]
            if o["type"] in ("support", "other"):              # not part of the thing itself
                return
            if len(o["F"]):
                if o["F"].min() < 0 or o["F"].max() >= len(o["V"]):
                    raise ValueError("The 3MF file has a triangle without all its corners")
                Vs.append(o["V"] @ M[:3] + M[3])
                Fs.append((o["F"][:, ::-1] if np.linalg.det(M[:3]) < 0 else o["F"]) + count)
                count += len(o["V"])
            for p, i, T in o["parts"]:
                place(p or n, i, np.vstack([T[:3] @ M[:3], T[3] @ M[:3] + M[3]]), depth + 1)
        n, (unit, objects, items) = part(root)
        one = _matrix(None)
        if items:
            for p, i, M in items:
                place(p or n, i, M, 0)
        else:                                                  # nothing is set to print: take what no other object uses
            used = {i for o in objects.values() for _, i, _ in o["parts"]}
            for i in objects:
                if i not in used:
                    place(n, i, one, 0)
    if not Fs:
        raise ValueError("The 3MF file holds no surface")
    progress(1.0)
    return np.vstack(Vs) * UNIT[unit], np.vstack(Fs)
