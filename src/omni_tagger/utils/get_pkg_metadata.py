from importlib.metadata import metadata


def get_my_pkg_metadata():
    try:
        _metadata = metadata("omni-anime-tagger")
        name = _metadata.get("Name", "unknown")
        version = _metadata.get("Version", "unknown")
        author = _metadata.get("Author", "unknown")
        return {"name": name, "version": version, "author": author}
    except Exception as e:
        print(f"Error retrieving package metadata: {e}")
        return {"name": "unknown", "version": "unknown", "author": "unknown"}
