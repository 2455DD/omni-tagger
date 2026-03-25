from PIL import Image, ImageOps
import numpy as np


def default_preprocess(image: Image.Image, size: int) -> np.ndarray:
    """Default Preprocess

    Step 1: Deal with RGBA\n
    Step 2: Squarize\n
    Step 3: Resizing\n
    Step 4: Converstion\n
    """
    return to_opencv(resize(make_square(alpha_to_white(image), size), size))


def alpha_to_white(image: Image.Image) -> Image.Image:
    # alpha to white
    image = image.convert('RGBA')
    new_image = Image.new('RGBA', image.size, 'WHITE')
    new_image.paste(image, mask=image)
    image = new_image.convert('RGB')
    return image


def make_square(img: Image.Image, target_size) -> Image.Image:
    """
    img: PIL Image
    target_size: 最小边长（若原图长边小于此值，则填充到此值）
    """
    old_size = img.size  # (width, height)
    max_side = max(old_size)
    desired_size = max(max_side, target_size)

    # 计算需要填充的边框宽度（使图像居中）
    delta_w = desired_size - old_size[0]
    delta_h = desired_size - old_size[1]
    padding = (delta_w // 2, delta_h // 2, delta_w -
               delta_w // 2, delta_h - delta_h // 2)

    # 填充白色边框（RGB 三通道）
    img_square = ImageOps.expand(img, padding, fill=(255, 255, 255))
    return img_square


def resize(img: Image.Image, size: int) -> Image.Image:
    """
    img: 已填充为正方形的 PIL Image
    size: 目标边长（整数）
    """
    if img.width == size and img.height == size:
        return img

    # 选择插值方法：缩小用 LANCZOS，放大用 BICUBIC
    if img.width > size:
        resample = Image.Resampling.LANCZOS   # 高质量缩小
    else:
        resample = Image.Resampling.BICUBIC   # 高质量放大

    return img.resize((size, size), resample)


def to_opencv(image: Image.Image) -> np.ndarray:
    image = np.asarray(image)

    # PIL RGB to OpenCV BGR
    image = image[:, :, ::-1]
    image = image.astype(np.float32)
    image = np.expand_dims(image, 0)
    return image
