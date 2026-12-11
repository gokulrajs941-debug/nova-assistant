"""Face finding + cropping (09). MediaPipe's BlazeFace detector, Google's pretrained model.

    finder = FaceFinder()
    faces = finder.find(frame_bgr)          # [{"box": (x, y, w, h), "score": .97, "eyes": ((x, y), (x, y))}]
    crop = finder.crop(frame_bgr, faces[0]) # 112x112, rotated so the eyes are level

Every face that goes into recognition (10) comes through crop(), for both training and live use,
so they always look the same: eyes level, same margin, same size.
"""
import os

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models", "face")
SIZE = 112


class FaceFinder:
    def __init__(self, min_score=0.6, model_dir=MODEL_DIR):
        opts = vision.FaceDetectorOptions(
            base_options=mpt.BaseOptions(model_asset_path=os.path.join(model_dir, "blaze_face_short_range.tflite")),
            min_detection_confidence=min_score)
        self.detector = vision.FaceDetector.create_from_options(opts)

    def find(self, frame_bgr):
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self.detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        faces = []
        for d in result.detections:
            b = d.bounding_box
            kp = d.keypoints          # 0 right eye, 1 left eye, 2 nose, 3 mouth, 4/5 ears (normalised)
            eyes = ((kp[0].x * w, kp[0].y * h), (kp[1].x * w, kp[1].y * h)) if len(kp) >= 2 else None
            faces.append({"box": (b.origin_x, b.origin_y, b.width, b.height),
                          "score": d.categories[0].score, "eyes": eyes})
        faces.sort(key=lambda f: f["box"][2] * f["box"][3], reverse=True)    # biggest first
        return faces

    @staticmethod
    def crop(frame_bgr, face, size=SIZE, margin=0.3):
        """square crop around the face, rotated so the eyes are level"""
        x, y, w, h = face["box"]
        cx, cy = x + w / 2, y + h / 2
        angle = 0.0
        if face.get("eyes"):
            (rx, ry), (lx, ly) = face["eyes"]
            angle = np.degrees(np.arctan2(ly - ry, lx - rx))
            cx, cy = (rx + lx) / 2, (ry + ly) / 2 + 0.15 * h    # centre a bit below the eyes
        side = max(w, h) * (1 + margin)
        M = cv2.getRotationMatrix2D((cx, cy), angle, size / side)
        M[0, 2] += size / 2 - cx
        M[1, 2] += size / 2 - cy
        return cv2.warpAffine(frame_bgr, M, (size, size), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def sharpness(img_bgr):
    """variance of the Laplacian - low = blurry (moving / out of focus)"""
    return cv2.Laplacian(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
