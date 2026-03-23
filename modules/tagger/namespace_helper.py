from pathlib import Path

import pandas as pd


class NamespaceHelper:
    """Read Namespace from selected_tags type """

    def __init__(self, tag_path: Path):
        if not tag_path.is_file():
            raise FileNotFoundError(tag_path)

        self.tag_path: Path = tag_path
        match tag_path.suffix:
            case ".csv":
                self._read_csv()
            case _:
                raise NotImplementedError(
                    f"{tag_path.suffix} is not supported yet")

    def parse(self, tags: str | list[str]):
        def _parse(tag: str):
            self.tags

        if isinstance(tags, list):
            tags = [_parse(s) for s in tags]
        else:
            tags = _parse(tags)

        return tags
