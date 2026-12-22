"""Reads text in a picture on this computer, with the PP-OCRv3 models in models/. Pure image code, nothing is sent anywhere."""
import pathlib

import cv2
import numpy as np

MODELS = pathlib.Path(__file__).parent / 'models'
LOOK = 720          # screen height used to find text; the text itself is then read at full size
MEAN, STD = np.array([.485, .456, .406], np.float32), np.array([.229, .224, .225], np.float32)


def net(name):
    # from memory: OpenCV cannot open a path with Thai letters, such as a Windows user name
    return cv2.dnn.readNetFromONNX(np.fromfile(MODELS / name, np.uint8))


class Ocr:
    def __init__(self):
        self.det, self.rec = net('det.onnx'), net('rec.onnx')
        self.keys = ['', *(MODELS / 'keys.txt').read_text(encoding='utf-8').split('\n'), ' ']
        self.seen = {}      # {box: (small copy, text)} of the last picture: text that stands still is read once

    def find(self, img):
        """Boxes (x0, y0, x1, y1) around lines of text."""
        h, w = img.shape[:2]
        k = min(1, LOOK / h)
        sh, sw = (max(32, round(n * k / 32) * 32) for n in (h, w))
        x = (cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 - MEAN) / STD
        self.det.setInput(np.ascontiguousarray(x.transpose(2, 0, 1)[None]))
        found = (self.det.forward().reshape(sh, sw) > .3).astype(np.uint8)
        for c in cv2.findContours(found, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
            x, y, bw, bh = cv2.boundingRect(c)
            if bw < 3 * bh or bh < 4:       # an item name is long; icons and numbers are not
                continue
            g = round(bh * .55)             # the model marks only the middle of the letters
            yield (max(0, int((x - g) * w / sw)), max(0, int((y - g) * h / sh)),
                   min(w, int((x + bw + g) * w / sw)), min(h, int((y + bh + g) * h / sh)))

    def line(self, crop):
        n = round(crop.shape[1] * 48 / crop.shape[0])
        full = np.zeros((48, max(1, -(-n // 64)) * 64, 3), np.float32)      # few different widths: a new one is slow
        full[:, :n] = cv2.resize(crop, (n, 48)).astype(np.float32) / 127.5 - 1
        self.rec.setInput(np.ascontiguousarray(full.transpose(2, 0, 1)[None]))
        q = self.rec.forward()
        best = q.reshape(-1, q.shape[-1]).argmax(1)
        return ''.join(self.keys[k] for i, k in enumerate(best) if k and (not i or best[i - 1] != k)).strip()

    def read(self, img):
        """[((x0, y0, x1, y1), text)]"""
        now = {}
        for box in self.find(img):
            x0, y0, x1, y1 = box
            crop = img[y0:y1, x0:x1]
            small = cv2.resize(crop, (64, 12), interpolation=cv2.INTER_AREA).astype(np.int16)
            old = self.seen.get(box)
            now[box] = old if old and np.abs(old[0] - small).mean() < 3 else (small, self.line(crop))
        self.seen = now
        return [(b, t) for b, (_, t) in now.items() if t]
