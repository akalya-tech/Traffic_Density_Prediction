from pathlib import Path
from ultralytics import YOLO

if __name__ == "__main__":
    data = Path("vehicle_dataset_roboflow_clean")
    images = sorted((data / "test" / "images").glob("*.*"))

    for path in ["models/vehicle_model.pt", "yolov8n.pt"]:
        model = YOLO(path)
        print("\n=====", path, "=====")
        for img in images:
            label = data / "test" / "labels" / (img.stem + ".txt")
            actual = len(label.read_text().split("\n")) if label.exists() else 0
            if label.exists():
                actual = len([l for l in label.read_text().splitlines() if l.strip()])
            for conf in (0.25, 0.05):
                r = model.predict(str(img), conf=conf, verbose=False)[0]
                found = [model.names[int(c)] for c in r.boxes.cls]
                print(f"{img.name[:25]} conf={conf} actual={actual} found={len(found)} {found}")

    model = YOLO("models/vehicle_model.pt")
    m = model.val(data=str(data / "data.yaml"), split="test", imgsz=416, workers=0)
    print("\nCustom model mAP50:", round(float(m.box.map50), 3))