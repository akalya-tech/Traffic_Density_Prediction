"""Vehicle detection helpers for TRAFFIX.

This file contains no Streamlit code, so it can also be tested on its own.
"""
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import cv2

BASE_DIR = Path(__file__).resolve().parent.parent
CUSTOM_MODEL_PATH = BASE_DIR / "models" / "vehicle_model.pt"
DEFAULT_MODEL_NAME = "yolov8n.pt"  # standard COCO model, downloaded automatically on first use

# Class names that count as vehicles. If a custom model uses none of these names,
# every class that model knows is counted instead.
VEHICLE_NAMES = {
    "ambulance",
    "auto",
    "bicycle",
    "bike",
    "bus",
    "car",
    "human_powered",
    "pickup",
    "tempo",
    "tractor",
    "truck",
    "van",
}

@dataclass
class Detector:
    model: object
    label: str
    vehicle_ids: list | None


@dataclass
class VideoResult:
    times: list = field(default_factory=list)          # time (seconds) of each analysed frame
    totals: list = field(default_factory=list)         # vehicles detected in each analysed frame
    class_totals: Counter = field(default_factory=Counter)
    previews: dict = field(default_factory=dict)       # caption -> annotated RGB frame
    fps: float = 0.0
    duration_sec: float = 0.0

    @property
    def frames_analysed(self):
        return len(self.totals)


def load_detector(model_path=None):
    """Load models/vehicle_model.pt if it exists, otherwise the standard YOLOv8 nano model."""
    from ultralytics import YOLO  # imported here so the dashboard still starts without it

    if model_path is None:
        model_path = CUSTOM_MODEL_PATH if CUSTOM_MODEL_PATH.exists() else DEFAULT_MODEL_NAME

    model = YOLO(str(model_path))
    vehicle_ids = [
        class_id
        for class_id, name in model.names.items()
        if str(name).lower() in VEHICLE_NAMES
    ]
    return Detector(
        model=model,
        label=Path(str(model_path)).name,
        vehicle_ids=vehicle_ids or None,
    )


def _count_classes(result):
    if result.boxes is None or len(result.boxes) == 0:
        return Counter()
    return Counter(result.names[int(c)] for c in result.boxes.cls.tolist())


def _shrink(rgb_image, max_width=960):
    height, width = rgb_image.shape[:2]
    if width <= max_width:
        return rgb_image
    return cv2.resize(rgb_image, (max_width, int(height * max_width / width)))


def detect_image(detector, image, conf=0.25):
    """image: a PIL image in RGB. Returns (annotated RGB array, Counter of class names)."""
    result = detector.model.predict(
        image, conf=conf, classes=detector.vehicle_ids, verbose=False
    )[0]
    annotated = cv2.cvtColor(result.plot(), cv2.COLOR_BGR2RGB)
    return annotated, _count_classes(result)


def detect_video(detector, video_path, conf=0.25, sample_every_sec=1.0,
                 max_samples=40, progress=None):
    """Analyse one frame every `sample_every_sec` seconds, up to `max_samples` frames.

    Counts are per analysed frame. There is no tracking, so the same vehicle can be
    counted again in a later frame.
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError("The video file could not be opened.")

    result = VideoResult()
    first = busiest = last = None
    busiest_total = -1

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        if fps <= 0 or math.isnan(fps):
            fps = 25.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        step = max(1, int(round(fps * sample_every_sec)))
        expected = (
            max_samples if total_frames <= 0
            else min(max_samples, math.ceil(total_frames / step))
        )
        result.fps = fps
        result.duration_sec = total_frames / fps if total_frames > 0 else 0.0

        index = 0
        while result.frames_analysed < max_samples:
            if not cap.grab():
                break
            if index % step == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                detections = detector.model.predict(
                    frame, conf=conf, classes=detector.vehicle_ids, verbose=False
                )[0]
                counts = _count_classes(detections)
                total = sum(counts.values())
                annotated = _shrink(cv2.cvtColor(detections.plot(), cv2.COLOR_BGR2RGB))

                result.times.append(index / fps)
                result.totals.append(total)
                result.class_totals.update(counts)

                if first is None:
                    first = annotated
                if total > busiest_total:
                    busiest_total, busiest = total, annotated
                last = annotated

                if progress:
                    progress(result.frames_analysed, expected)
            index += 1
    finally:
        cap.release()

    if result.frames_analysed == 0:
        raise ValueError("No frames could be read from this video.")

    if result.duration_sec <= 0:
        result.duration_sec = result.times[-1]

    result.previews = {
        "First analysed frame": first,
        "Busiest analysed frame": busiest,
        "Last analysed frame": last,
    }
    return result