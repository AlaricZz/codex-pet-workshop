"""Downsample transparent color in linear light without dark edge fringes."""

import numpy as np
from PIL import Image, ImageFilter

from .layout import CELL


def resize_scalar(values):
    image = Image.fromarray(values.astype(np.float32))
    return np.asarray(image.resize(CELL, Image.Resampling.LANCZOS))


def blur(values, radius):
    image = Image.fromarray(np.rint(np.clip(values, 0, 1) * 255).astype(np.uint8))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255


def reduce_frame(image):
    if image.size == CELL:
        result = image.copy()
        # Clear hidden RGB from native-size input, as in the supersampled path.
        clear = image.getchannel("A").point([255] + [0] * 255)
        result.paste((0, 0, 0, 0), (0, 0), clear)
        return result
    pixels = np.asarray(image, dtype=np.float32) / 255
    alpha = pixels[:, :, 3]
    rgb = pixels[:, :, :3]
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    raw_alpha = resize_scalar(alpha)
    premultiplied = np.stack(
        [resize_scalar(ch * alpha) for ch in linear.transpose(2, 0, 1)], axis=2
    )
    linear = np.maximum(premultiplied / np.maximum(raw_alpha[:, :, None], 1e-5), 0)
    color = np.clip(
        np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055), 0, 1
    )
    a = np.clip(raw_alpha, 0, 1)
    # Restore a little contrast inside the silhouette, without sharpening alpha.
    luma = color @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    near = blur(luma * a, 0.8) / np.maximum(blur(a, 0.8), 1 / 255)
    detail = np.clip(0.40 * (luma - near), -0.045, 0.045) * np.clip((a - 0.88) / 0.115, 0, 1)
    output = np.dstack((np.clip(color + detail[:, :, None], 0, 1), a))
    output[a < 1.5 / 255] = 0
    return Image.fromarray(np.rint(output * 255).astype(np.uint8))
