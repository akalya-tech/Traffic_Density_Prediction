from ultralytics import YOLO
from pathlib import Path

DATASET = Path("vehicle_dataset_roboflow_clean/data.yaml")

if not DATASET.exists():
    raise FileNotFoundError(f"Dataset not found: {DATASET.resolve()}")

print("Loading pretrained YOLOv8 model...")

model = YOLO("yolov8n.pt")

print("Starting TRAFFIX vehicle detection training...")

model.train(
    data=str(DATASET.resolve()),
    epochs=30,
    imgsz=416,
    batch=4,
    device="cpu",
    workers=0,
    project="runs/vehicle_detection",
    name="traffix_vehicle_model",
    exist_ok=True
)

print("Training completed!")
print("Best model: runs/vehicle_detection/traffix_vehicle_model/weights/best.pt")