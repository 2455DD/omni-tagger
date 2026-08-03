import typing as tp

SUPPORT_RENAME_TEMPLATE_FIELDS: tp.Final[list[str]] = [
    "{title}",
    "{rating}",
    "{char_top1}",
    "{tag_top1}",
    # "{is_ai}",
]

FILE_EXTENSIONS_VIDEO: tp.Final[list[str]] = [
    ".mp4",
    ".mkv",
    ".avi",
    ".mov",
    ".wmv",
    ".flv",
    ".webm",
    ".m4v",
    ".ts",
    ".mts",
    ".m2ts",
    ".mpg",
    ".mpeg",
    ".3gp",
    ".gif",  # 动图
]

FILE_EXTENSIONS_IMAGE: tp.Final[list[str]] = [
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".webp",
    ".avif",
    ".heic",
    ".heif",
    ".tif",
    ".tiff",
]
