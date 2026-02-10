import cv2
import numpy as np
from cv2 import dnn_superres
from functools import lru_cache


class ImageUpscaler:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, model_path: str = 'EDSR_x2.pb'):
        if not self._initialized:
            self.scaler = dnn_superres.DnnSuperResImpl_create()
            self.scaler.readModel(model_path)
            self.scaler.setModel("edsr", 2)
            self._initialized = True

    def upscale_image(self, image_data: bytes) -> bytes:
        nparr = np.frombuffer(image_data, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        result = self.scaler.upsample(image)

        _, encoded_image = cv2.imencode('.png', result)
        return encoded_image.tobytes()


upscaler = ImageUpscaler()


def upscale_bytes(image_bytes: bytes) -> bytes:
    return upscaler.upscale_image(image_bytes)