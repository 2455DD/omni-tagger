from collections import defaultdict
from io import BytesIO

import hydrus_api

import cv2
from PIL import Image


class HydrusClient:

    def __init__(self,
                 access_token: str,
                 endpoint: str):
        self.token = access_token
        self.endpoint = endpoint
        self.client = hydrus_api.Client(access_token, endpoint)

    def pull_medias(self, hashes: list[str]) -> dict[str, list[bytes]]:
        metadatas = self.client.get_file_metadata(hashes)
        results = defaultdict(list)
        for i, hash in enumerate(metadatas):
            metadata = metadatas[i]
            content: bytes = self.client.get_file(hash).content
            if metadata["mime"].startswith("video"):
                results["video"].append(content)
            elif metadata["mime"].startswith("image"):
                results["image"].append(content)
        return results

    def push_tags(self, media_tag: dict):
        pass
