from pathlib import Path
from PIL import Image
from loguru import logger
import onnxruntime as ort
import pandas as pd


class OnnxModel:
    """A provider class for handling ONNX model loading and inference."""

    def __init__(self, model_path: Path, tags: pd.DataFrame, use_gpu: bool = False):
        self.model_path = model_path
        self.providers = ["CPUExecutionProvider"]
        if use_gpu:
            self.providers.insert(0, "CUDAExecutionProvider")
        self.model: ort.InferenceSession = ort.InferenceSession(
            self.model_path, providers=self.providers)
        self.tags = tags
        logger.info(
            f"Loaded ONNX model from {self.model_path} with providers:\n\t {self.providers}")
        # Initialize the ONNX Runtime session

    def __call__(self, image: Image) -> dict:
        """Run inference on the input data and return the output."""
        # Prepare the input data for ONNX Runtime
        input_name = self.model.get_inputs()[0].name
        label_name = self.model.get_outputs()[0].name
        logger.debug(f"Input name: {input_name}, Output name: {label_name}")
        confidents = self.model.run([label_name], {input_name: image})[0]

        tags = self.tags[:][['name']]
        tags['confidents'] = confidents[0]
        return tags

    @property
    def height(self) -> int:
        _, height, _, _ = self.model.get_inputs()[0].shape
        return height
