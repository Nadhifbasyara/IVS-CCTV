"""Mengunduh bobot yang sudah dilatih, lalu mengekspornya ke /models sebagai ONNX.

python export.py [yolo11n] [yolo11m] [osnet_x0_25], tanpa nama berarti semuanya.
"""

import hashlib
import pickle
import shutil
import sys
from pathlib import Path

import onnxruntime
import torch
from huggingface_hub import hf_hub_download
from osnet import osnet_x0_25
from ultralytics import YOLO

OUT = Path("/models")
OPSET = 17
OSNET_REPO = "kaiyangzhou/osnet"
OSNET_REVISION = "a5c5cc037c24235cda3b21085b93ad77c9616224"
OSNET_WEIGHTS = (
    "osnet_x0_25_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015"
    "_b64_fb10_softmax_labelsmooth_flip_jitter.pth"
)


class TensorsOnly(pickle.Unpickler):
    """Bobot OSNet memakai format lama yang tidak didukung `weights_only=True`.

    Isi file unduhan tidak boleh menjalankan kode, jadi hanya tipe tensor yang diizinkan."""

    ALLOWED = {("collections", "OrderedDict"), ("torch._utils", "_rebuild_tensor_v2")}

    def find_class(self, module: str, name: str):
        if (module, name) in self.ALLOWED or (module == "torch" and name.endswith("Storage")):
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"tipe tidak diizinkan: {module}.{name}")


class SafePickle:
    """Bentuk modul `pickle` yang diminta `torch.load`."""

    Unpickler = TensorsOnly

    @staticmethod
    def load(file, **options):
        return TensorsOnly(file, **options).load()


def export_yolo(name: str) -> None:
    model = YOLO(f"{name}.pt")
    report(Path(f"{name}.pt"))
    shutil.move(model.export(format="onnx", imgsz=640, opset=OPSET, simplify=False), OUT / f"{name}.onnx")


def export_osnet() -> None:
    weights = Path(hf_hub_download(OSNET_REPO, OSNET_WEIGHTS, revision=OSNET_REVISION))
    report(weights)
    state = torch.load(weights, map_location="cpu", weights_only=False, pickle_module=SafePickle)
    state = {key.removeprefix("module."): value for key, value in state.items()}
    model = osnet_x0_25(num_classes=state["classifier.weight"].shape[0], pretrained=False)
    model.load_state_dict(state)
    model.eval()
    torch.onnx.export(
        model,
        torch.zeros(1, 3, 256, 128),
        OUT / "osnet_x0_25.onnx",
        input_names=["images"],
        output_names=["features"],
        dynamic_axes={"images": {0: "people"}, "features": {0: "people"}},
        opset_version=OPSET,
        dynamo=False,
    )


def report(file: Path) -> None:
    print("SHA-256", hashlib.sha256(file.read_bytes()).hexdigest(), file.name)


if __name__ == "__main__":
    names = sys.argv[1:] or ["yolo11n", "yolo11m", "osnet_x0_25"]
    for name in names:
        export_osnet() if name == "osnet_x0_25" else export_yolo(name)
    for file in sorted(OUT.glob("*.onnx")):
        report(file)
        session = onnxruntime.InferenceSession(file, providers=["CPUExecutionProvider"])
        for value in (*session.get_inputs(), *session.get_outputs()):
            print("  ", value.name, value.shape, value.type)
