import numpy as np
import trimesh
import io

def load_mesh(data, extension, size):
    mesh = trimesh.load(io.BytesIO(data), file_type=extension, force='mesh')
    if mesh.is_empty or not np.isfinite(mesh.vertices).all():
        raise ValueError('المجسم غير صالح')
    extent = max(mesh.extents)
    if extent <= 0: raise ValueError('أبعاد غير صالحة')
    mesh.apply_translation(-mesh.bounds[0])
    mesh.apply_scale(size / extent)
    return mesh

def surface_points(mesh, pitch):
    if np.prod(np.ceil(mesh.extents/pitch)+3) > 8_000_000:
        raise ValueError('زد المسافة بين النقاط لتقليل حجم الحساب')
    if len(mesh.faces) > 200000:
        raise ValueError('قلل عدد أوجه المجسم قبل الاستيراد')
    # Voxelize the mesh surface only; never fill its interior.
    points = mesh.voxelized(pitch, method='subdivide').points
    return points
