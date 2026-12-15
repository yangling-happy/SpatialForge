"""Shared PBR Material & Parametric 3D Geometry Primitives.

Reusable watertight mesh builders, triplanar UV assignment, and glTF 2.0 PBR
material helpers shared by both `blueprint_builder` archetype plugins and offline
architectural baking scripts.
"""

from __future__ import annotations

import math

import numpy as np
import trimesh
from PIL import Image


def hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (22, 118, 68)) -> tuple[int, int, int]:
    """Parse a `#RRGGBB` hex string into an `(R, G, B)` 0..255 tuple."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return fallback
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return fallback


def pbr_material(
    name: str,
    rgba: tuple[int, int, int, int],
    *,
    metallic: float = 0.08,
    roughness: float = 0.62,
    emissive: tuple[int, int, int] | None = None,
    texture: Image.Image | None = None,
) -> trimesh.visual.material.PBRMaterial:
    """Create a glTF PBRMaterial from 0..255 RGBA and optional baseColorTexture."""
    kwargs: dict = {
        "name": name,
        "metallicFactor": float(metallic),
        "roughnessFactor": float(roughness),
    }
    if texture is not None:
        kwargs["baseColorTexture"] = texture
        kwargs["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
    else:
        kwargs["baseColorFactor"] = [c / 255.0 for c in rgba]
    if emissive is not None:
        kwargs["emissiveFactor"] = [c / 255.0 for c in emissive]
    if rgba[3] < 252 and texture is None:
        kwargs["alphaMode"] = "BLEND"
        kwargs["doubleSided"] = True
    return trimesh.visual.material.PBRMaterial(**kwargs)


def pbr_srgb_material(
    name: str,
    rgba: list[float],
    metallic: float = 0.05,
    roughness: float = 0.65,
    emissive: list[float] | None = None,
) -> trimesh.visual.material.PBRMaterial:
    """Convert intuitive sRGB [0..1] RGBA to physically accurate glTF linear baseColorFactor."""
    lin = [round(pow(max(0.0, min(1.0, c)), 2.2), 4) for c in rgba[:3]] + [rgba[3]]
    kwargs: dict = dict(name=name, baseColorFactor=lin, metallicFactor=metallic, roughnessFactor=roughness)
    if emissive:
        kwargs["emissiveFactor"] = emissive
    if rgba[3] < 0.99:
        kwargs["alphaMode"] = "BLEND"
        kwargs["doubleSided"] = True
    return trimesh.visual.material.PBRMaterial(**kwargs)


def textured_pbr_material(
    name: str,
    im: Image.Image,
    metallic: float = 0.04,
    roughness: float = 0.62,
    emissive: list[float] | None = None,
    normal_im: Image.Image | None = None,
    orm_im: Image.Image | None = None,
) -> trimesh.visual.material.PBRMaterial:
    """Create a double-sided glTF PBRMaterial backed by albedo, normal, and ORM maps."""
    kwargs: dict = dict(
        name=name,
        baseColorTexture=im,
        metallicFactor=1.0 if orm_im is not None else metallic,
        roughnessFactor=1.0 if orm_im is not None else roughness,
        doubleSided=True,
    )
    if normal_im is not None:
        kwargs["normalTexture"] = normal_im
    if orm_im is not None:
        kwargs["metallicRoughnessTexture"] = orm_im
    if emissive:
        kwargs["emissiveFactor"] = emissive
    return trimesh.visual.material.PBRMaterial(**kwargs)


def pbr_triplet_material(
    name: str, triplet: tuple[Image.Image, Image.Image, Image.Image]
) -> trimesh.visual.material.PBRMaterial:
    """Wrap an `(albedo, normal, orm)` texture triplet into a single PBRMaterial."""
    albedo, normal, orm = triplet
    return textured_pbr_material(name, albedo, normal_im=normal, orm_im=orm)


def assign_triplanar_uv(mesh: trimesh.Trimesh, tile_scale: float = 0.45) -> trimesh.Trimesh:
    """Unmerge shared vertices so every face gets orthogonal planar UVs for crisp PBR tiling."""
    fn = np.repeat(np.asarray(mesh.face_normals, dtype=np.float32), 3, axis=0)
    mesh.unmerge_vertices()
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    norms = fn if len(fn) == len(verts) else np.asarray(mesh.face_normals, dtype=np.float32).repeat(3, axis=0)
    uvs = np.zeros((len(verts), 2), dtype=np.float32)
    ax, ay, az = np.abs(norms[:, 0]), np.abs(norms[:, 1]), np.abs(norms[:, 2])
    top_m = (ay >= ax) & (ay >= az)
    side_m = (ax > ay) & (ax >= az)
    front_m = ~(top_m | side_m)
    uvs[top_m, 0] = verts[top_m, 0] * tile_scale
    uvs[top_m, 1] = verts[top_m, 2] * tile_scale
    uvs[side_m, 0] = verts[side_m, 2] * tile_scale
    uvs[side_m, 1] = verts[side_m, 1] * tile_scale
    uvs[front_m, 0] = verts[front_m, 0] * tile_scale
    uvs[front_m, 1] = verts[front_m, 1] * tile_scale
    return trimesh.Trimesh(
        vertices=verts,
        faces=np.asarray(mesh.faces, dtype=np.int32),
        vertex_normals=norms,
        visual=trimesh.visual.TextureVisuals(uv=uvs),
        process=False,
    )


def box_mesh(
    size: tuple[float, float, float],
    center: tuple[float, float, float],
    material: trimesh.visual.material.PBRMaterial,
    subdivide: int = 1,
) -> trimesh.Trimesh:
    """Create a subdivided box with clean front-facing planar UV projection."""
    mesh = trimesh.creation.box(extents=size)
    for _ in range(subdivide):
        if len(mesh.faces) < 768:
            mesh = mesh.subdivide()
    mesh.apply_translation(center)
    uv = np.zeros((len(mesh.vertices), 2), dtype=np.float32)
    xs = mesh.vertices[:, 0]
    ys = mesh.vertices[:, 1]
    span_x = max(float(xs.max() - xs.min()), 1e-4)
    span_y = max(float(ys.max() - ys.min()), 1e-4)
    uv[:, 0] = (xs - xs.min()) / span_x
    uv[:, 1] = 1.0 - (ys - ys.min()) / span_y
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
    return mesh


def cylinder_mesh(
    radius: float,
    height: float,
    center: tuple[float, float, float],
    material: trimesh.visual.material.PBRMaterial,
    sections: int = 24,
) -> trimesh.Trimesh:
    """Create a vertical cylinder primitive (Y-up aligned via translation)."""
    mesh = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    mesh.apply_translation(center)
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    return mesh


def add_box(
    scene: trimesh.Scene,
    extents: tuple[float, float, float],
    center: tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    name: str,
    rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    uv_scale: float = 0.42,
) -> None:
    """Add a triplanar-UV-mapped oriented box into a trimesh Scene."""
    m = trimesh.creation.box(extents=extents)
    if getattr(mat, "baseColorTexture", None) is not None or getattr(mat, "normalTexture", None) is not None:
        m = assign_triplanar_uv(m, tile_scale=uv_scale)
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    m.apply_translation(center)
    if isinstance(m.visual, trimesh.visual.TextureVisuals) and m.visual.uv is not None:
        m.visual = trimesh.visual.TextureVisuals(uv=m.visual.uv, material=mat)
    else:
        m.visual = trimesh.visual.TextureVisuals(material=mat)
    scene.add_geometry(m, node_name=name, geom_name=name)


def add_cylinder(
    scene: trimesh.Scene,
    radius: float,
    height: float,
    center: tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    name: str,
    sections: int = 24,
    rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    """Add an upright Y-axis cylinder with optional triplanar UV and Euler rotation."""
    m = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    if getattr(mat, "baseColorTexture", None) is not None or getattr(mat, "normalTexture", None) is not None:
        m = assign_triplanar_uv(m, tile_scale=0.6)
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    m.apply_translation(center)
    if isinstance(m.visual, trimesh.visual.TextureVisuals) and m.visual.uv is not None:
        m.visual = trimesh.visual.TextureVisuals(uv=m.visual.uv, material=mat)
    else:
        m.visual = trimesh.visual.TextureVisuals(material=mat)
    scene.add_geometry(m, node_name=name, geom_name=name)


def add_textured_panel(
    scene: trimesh.Scene,
    width: float,
    height: float,
    center: tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    name: str,
    orientation: str = "front",
) -> None:
    """Create a crisp UV-mapped planar quad for undistorted signage or pavement textures."""
    hw, hh = width * 0.5, height * 0.5
    if orientation == "top":
        verts = np.array([[-hw, 0, hh], [hw, 0, hh], [hw, 0, -hh], [-hw, 0, -hh]], dtype=np.float32)
    elif orientation == "right":
        verts = np.array([[0, -hh, hw], [0, -hh, -hw], [0, hh, -hw], [0, hh, hw]], dtype=np.float32)
    elif orientation == "left":
        verts = np.array([[0, -hh, -hw], [0, -hh, hw], [0, hh, hw], [0, hh, -hw]], dtype=np.float32)
    else:
        verts = np.array([[-hw, -hh, 0], [hw, -hh, 0], [hw, hh, 0], [-hw, hh, 0]], dtype=np.float32)
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    uvs = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], dtype=np.float32)
    m = trimesh.Trimesh(
        vertices=verts,
        faces=faces,
        visual=trimesh.visual.TextureVisuals(uv=uvs, material=mat),
        process=False,
    )
    m.apply_translation(center)
    scene.add_geometry(m, node_name=name, geom_name=name)


def normalize_to_origin_ground(scene: trimesh.Scene) -> trimesh.Scene:
    """Translate a trimesh Scene so its XZ centroid is at origin and its lowest point sits at Y=0."""
    bounds = scene.bounds
    if bounds is None:
        return scene
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cz = 0.5 * (bounds[0][2] + bounds[1][2])
    min_y = bounds[0][1]
    scene.apply_translation([-cx, -min_y, -cz])
    return scene
