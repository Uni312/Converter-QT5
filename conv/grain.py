# grain.py
import numpy as np
from PIL import Image


# ---------- 内部工具 ----------
def _to_float(img):
    return np.asarray(img.convert("RGB"), dtype=np.float32)

def _to_image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

def _blur_1d(a, radius, axis):
    if radius <= 0:
        return a
    sigma = max(0.5, radius * 0.7)
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    k = np.exp(-(x ** 2) / (2 * sigma ** 2)); k /= k.sum()
    pad = [(0, 0)] * a.ndim; pad[axis] = (radius, radius)
    p = np.pad(a, pad, mode="edge")
    out = np.zeros_like(a, dtype=np.float32)
    for i, kv in enumerate(k):
        sl = [slice(None)] * a.ndim
        sl[axis] = slice(i, i + a.shape[axis])
        out += kv * p[tuple(sl)]
    return out

def _blur(a, radius):
    return a if radius <= 0 else _blur_1d(_blur_1d(a, radius, 1), radius, 0)


# ---------- 核心函数 ----------
def add_fine_grain(img, sigma=6.0, scale=1.0, blur=1,
                   luminance_aware=True, seed=None):
    rng = np.random.default_rng(seed)
    arr = _to_float(img)
    h, w = arr.shape[:2]

    if scale <= 1.0:
        noise = rng.normal(0, 1, (h, w)).astype(np.float32)
    else:
        sh, sw = max(1, int(h / scale)), max(1, int(w / scale))
        small = rng.normal(0, 1, (sh, sw)).astype(np.float32)
        noise = np.asarray(
            Image.fromarray(small, mode="F").resize((w, h), Image.BICUBIC))

    if blur > 0:
        noise = _blur(noise, blur)
        std = noise.std()
        if std > 1e-6:
            noise /= std

    if luminance_aware:
        lum = (arr[..., 0] * 0.299 + arr[..., 1] * 0.587
               + arr[..., 2] * 0.114) / 255.0
        noise *= 0.35 + 0.65 * (4.0 * lum * (1.0 - lum))

    return _to_image(arr + noise[..., None] * sigma)


# ---------- 便捷封装 ----------
def grain_photo(path, out_path, sigma=6.0, scale=1.0, blur=1, seed=None):
    """给照片加细腻颗粒并保存为 PNG"""
    img = Image.open(path)
    add_fine_grain(img, sigma=sigma, scale=scale, blur=blur, seed=seed) \
        .save(out_path, format="PNG")

def make_grain_background(size, color=(245, 242, 235),
                          sigma=5.0, seed=None):
    """生成带颗粒的海报背景"""
    bg = Image.new("RGB", size, color)
    return add_fine_grain(bg, sigma=sigma, seed=seed)


# ---------- 命令行入口 ----------
if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="加细腻颗粒")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--sigma", type=float, default=6.0)
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--blur",  type=int,   default=1)
    p.add_argument("--seed",  type=int,   default=None)
    a = p.parse_args()
    grain_photo(a.input, a.output, a.sigma, a.scale, a.blur, a.seed)
    print(f"done -> {a.output}")
