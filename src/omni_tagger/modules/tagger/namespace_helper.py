from pathlib import Path
import functools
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

    def _read_csv(self):
        """read csv"""
        self.tables = pd.read_csv(self.tag_path)
        if "category" not in self.tables:
            raise ValueError("category key not found")

        self.tables["category"] = self.tables["category"].astype("str")
        self.tables["category"] = self.tables["category"].replace(
            "0", "general")
        self.tables["category"] = self.tables["category"].replace(
            "4", "character")
        self.tables["category"] = self.tables["category"].replace(
            "9", "rating")

    def query(self, tags: str | list[str]):
        """ Get tag(s)' namespace in given selected_tags

        Args:
            tags (str | list[str]): tag(s) to be queried, can be a list or a single tag
        """
        def _parse(tag: str):
            results = self.tables.query(rf'name == "{tag}"')["category"].values
            if len(results) == 0:
                raise KeyError
            return results[0]

        if isinstance(tags, list):
            tags = [_parse(s) for s in tags]
        else:
            tags = _parse(tags)

        return tags

    @functools.cached_property
    def tags(self) -> list[str]:
        """get all tags in given selected_tags"""
        return self.tables["name"].values.tolist()

    def print(self):
        for key in self.tables["category"].unique():
            print("="*10 + key + "="*10)
            print(self.tables[self.tables["category"] == key])
            print("="*30)


if __name__ == "__main__":
    path = r"C:\Users\cannedfish\Projects\image-renamer\models\wd-eva02-large-tagger-v3\selected_tags.csv"
    helper = NamespaceHelper(Path(path))
    helper.print()
    print(helper.query("general"))
    print(helper.query("hatsune_miku"))
    print(helper.query("1girl"))
