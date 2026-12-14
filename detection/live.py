"""Live camera processor for TRAFFIX (runs YOLO on each webcam frame)."""
import threading
from collections import Counter

import av
from streamlit_webrtc import VideoProcessorBase

from detection.vehicle_detection import _count_classes


class LiveVehicleProcessor(VideoProcessorBase):
    def __init__(self):
        self.detector = None
        self.conf = 0.25
        self._lock = threading.Lock()
        self._counts = Counter()

    def recv(self, frame):
        img = frame.to_ndarray(format="bgr24")
        if self.detector is not None:
            result = self.detector.model.predict(
                img,
                conf=self.conf,
                classes=self.detector.vehicle_ids,
                imgsz=480,          # smaller = faster on a laptop
                verbose=False,
            )[0]
            with self._lock:
                self._counts = _count_classes(result)
            img = result.plot()
        return av.VideoFrame.from_ndarray(img, format="bgr24")

    def get_counts(self):
        with self._lock:
            return Counter(self._counts)
