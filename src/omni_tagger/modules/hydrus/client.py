from collections import OrderedDict
from io import BytesIO

import hydrus_api

import cv2
from PIL import Image
from loguru import logger
import typer


class HydrusClient:

    def __init__(self,
                 access_token: str,
                 endpoint: str,
                 tag_service: str):
        self.token = access_token
        self.endpoint = endpoint
        self.tag_service = tag_service
        self.client = hydrus_api.Client(access_token, endpoint)

    def pull_medias(self, hashes: list[str]) -> list[tuple[str, bytes]]:
        try:
            metadatas = self.client.get_file_metadata(hashes)["metadata"]
        except hydrus_api.MissingParameter as e:
            logger.exception(e)
            raise

        results = list()
        for i, hash in enumerate(metadatas):
            try:
                metadata = metadatas[i]
            except KeyError:
                logger.error(f"Hashes={hash}")
                logger.error(metadatas.keys())
                raise
            content: bytes = self.client.get_file(hash).content
            if metadata["mime"].startswith("video"):
                results.append(("video", content))
            elif metadata["mime"].startswith("image"):
                results.append(("image", content))
        return results

    def push_tag(self, hash: str, media_tags: list[str]):
        self.client.add_tags(
            [hash],
            service_keys_to_tags={
                self.tag_service: media_tags
            }
        )
