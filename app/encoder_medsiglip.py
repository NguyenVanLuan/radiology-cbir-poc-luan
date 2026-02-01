from pathlib import Path
import yaml
import torch
from PIL import Image
import numpy as np
from transformers import AutoImageProcessor, AutoModel

# Use Path(__file__).parent to make the config path relative to this file's location
CFG_PATH = Path(__file__).parent.parent / "configs" / "encoder.yaml"

class MedSigLIPEngineHF:
    def __init__(self):
        cfg = yaml.safe_load(CFG_PATH.read_text())
        device_str = cfg.get("device", "cpu")
        # Fallback to CPU if CUDA is not available
        if device_str == "cuda" and not torch.cuda.is_available():
            print(f"Warning: CUDA requested but not available. Using CPU instead.")
            self.device = torch.device("cpu")
        else:
            self.device = torch.device(device_str)
        self.model_id = "google/medsiglip-448"

        self.processor = AutoImageProcessor.from_pretrained(self.model_id)
        self.model = AutoModel.from_pretrained(self.model_id)
        self.model.to(self.device)
        self.model.eval()

    @property
    def model_name(self) -> str:
        return self.model_id

    def encode_image(self, img: Image.Image) -> np.ndarray:
        inputs = self.processor(images=img, return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.get_image_features(**inputs)  # [1, D]
            emb = out / (out.norm(dim=-1, keepdim=True) + 1e-8)
        return emb.squeeze(0).cpu().numpy()

encoder = MedSigLIPEngineHF()
