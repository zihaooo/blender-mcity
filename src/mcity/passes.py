"""Read the ID passes of a scene (material, assembly) on the grid of the photographs."""
import cv2

from mcity.camera import view_camera, warp_grid
from mcity.review import stem


def labels(path, view):
    img = cv2.imread(str(path/(stem(view)+'.png')))
    if img is None or tuple(img.shape[1::-1]) != tuple(view['pinhole'][:2]):
        raise ValueError(stem(view))
    grid = warp_grid(view['cam'], view_camera(view))
    b,g,r = cv2.split(cv2.remap(img, grid, None, cv2.INTER_NEAREST))
    return ((r//17).astype('uint16') + 16*(g//17) + 256*(b.astype('uint16')//17))
