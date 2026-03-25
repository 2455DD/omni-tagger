import os
from pathlib import Path
import sys
from PIL import Image
from loguru import logger
import pandas as pd

import warnings

# 过滤掉 PIL 的 EXIF 相关警告
warnings.filterwarnings("ignore", category=UserWarning,
                        module="PIL.TiffImagePlugin")


class OnnxModel:
    """A provider class for handling ONNX model loading and inference."""

    def __init__(self, model_path: Path, tags: pd.DataFrame, use_gpu: bool = True):
        self.model_path = model_path
        self.providers = ["CPUExecutionProvider"]
        if use_gpu:
            # 获取虚拟环境的 site-packages 路径
            site_packages = os.path.join(sys.prefix, 'Lib', 'site-packages')

            # 添加 CUDA 运行时和 cuDNN 的 bin 目录
            cuda_bin = os.path.join(
                site_packages, 'nvidia', 'cuda_runtime', 'bin')
            cudnn_bin = os.path.join(site_packages, 'nvidia', 'cudnn', 'bin')

            # 注意：os.add_dll_directory 仅在 Python 3.8+ 可用，Windows 专用
            if hasattr(os, 'add_dll_directory'):
                for path in [cuda_bin, cudnn_bin]:
                    if os.path.exists(path):
                        os.add_dll_directory(path)
            else:
                # 对于更老的 Python，可以尝试修改 PATH
                os.environ['PATH'] = cuda_bin + ';' + \
                    cudnn_bin + ';' + os.environ.get('PATH', '')
            import torch    # Force Loading DLL
            import onnxruntime as ort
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
