import os
import json
import subprocess
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
from PIL import Image

PS_OCR_SCRIPT = Path(__file__).resolve().parent / "win_ocr.ps1"

class OCREngine:
    def __init__(self):
        self._has_rapidocr = False
        try:
            from rapidocr_onnxruntime import RapidOCR
            self._rapid = RapidOCR()
            self._has_rapidocr = True
        except Exception:
            self._rapid = None

    def extract_text_and_boxes(self, image_path_or_obj) -> List[Dict[str, Any]]:
        """
        Runs OCR on an image file path or PIL Image object.
        Uses native Windows.Media.Ocr with sub-second accuracy, or RapidOCR if available.
        Returns list of dicts:
        [{"text": str, "box": [[x1, y1], [x2, y2], [x3, y3], [x4, y4]], "confidence": float, "center": [cx, cy]}]
        """
        # Save temporary file if PIL image was passed
        temp_path = None
        if isinstance(image_path_or_obj, (str, Path)):
            img_path = str(image_path_or_obj)
        else:
            temp_path = Path(__file__).resolve().parent.parent / "data" / f"temp_ocr_{uuid.uuid4().hex}.png"
            image_path_or_obj.save(str(temp_path))
            img_path = str(temp_path)

        native_results = []
        # Windows OCR handles ordinary desktop text well. Keep its results and
        # also run RapidOCR: small, low-contrast controls are often missed by one engine.
        if PS_OCR_SCRIPT.exists() and os.name == "nt":
            try:
                cmd = [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy", "Bypass",
                    "-File", str(PS_OCR_SCRIPT),
                    "-ImagePath", img_path
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="replace")
                if proc.returncode == 0 and proc.stdout.strip():
                    # Parse JSON tolerating control chars
                    raw = proc.stdout.strip()
                    data = json.loads(raw, strict=False)
                    if data.get("success") and data.get("elements"):
                        native_results = data["elements"]
            except Exception as e:
                print(f"[OCR] Native Windows OCR fallback error: {e}")

        rapid_results = []
        # Run both local engines when available; merge their boxes below.
        if self._has_rapidocr and self._rapid:
            try:
                import numpy as np
                img = Image.open(img_path).convert("RGB")
                img_np = np.array(img)
                ocr_res, elapse = self._rapid(img_np)
                if ocr_res:
                    for line in ocr_res:
                        box, text, score = line
                        xs = [pt[0] for pt in box]
                        ys = [pt[1] for pt in box]
                        cx = int(sum(xs) / len(xs))
                        cy = int(sum(ys) / len(ys))
                        rapid_results.append({
                            "text": text.strip(),
                            "box": box,
                            "confidence": round(float(score), 3),
                            "center": [cx, cy]
                        })
            except Exception as e:
                print(f"[OCR] RapidOCR error: {e}")

        # Merge cross-engine detections. Native OCR remains first, while RapidOCR
        # fills missed labels/options. Suppress overlapping duplicate words.
        merged = list(native_results)
        def box_bounds(item):
            pts=item.get("box") or []
            if pts and isinstance(pts[0],(list,tuple)):
                xs=[float(p[0]) for p in pts];ys=[float(p[1]) for p in pts]
                return min(xs),min(ys),max(xs),max(ys)
            c=item.get("center") or [0,0]
            return float(c[0])-8,float(c[1])-8,float(c[0])+8,float(c[1])+8
        for item in rapid_results:
            text=item.get("text","").strip()
            if not text:continue
            ax1,ay1,ax2,ay2=box_bounds(item)
            duplicate=False
            for old in merged:
                bx1,by1,bx2,by2=box_bounds(old)
                iw=max(0,min(ax2,bx2)-max(ax1,bx1));ih=max(0,min(ay2,by2)-max(ay1,by1))
                inter=iw*ih;area=max(1,(ax2-ax1)*(ay2-ay1))
                norm=lambda s:"".join(c.lower() for c in s if c.isalnum())
                if norm(text)==norm(old.get("text","")) or inter/area>0.55:
                    duplicate=True;break
            if not duplicate:merged.append(item)
        merged.sort(key=lambda item:((item.get("center") or [0,0])[1],(item.get("center") or [0,0])[0]))

        if temp_path and temp_path.exists():
            try: temp_path.unlink()
            except Exception: pass

        return merged

    def extract_full_text(self, image_path_or_obj) -> str:
        items = self.extract_text_and_boxes(image_path_or_obj)
        return " ".join([item["text"] for item in items if item.get("text")])

ocr_engine = OCREngine()
