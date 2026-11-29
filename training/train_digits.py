"""Train the digit recogniser used by the screen reader.

Training data:
  * digits rendered from the Windows fonts on this machine, with random
    slant, condensing, stroke weight and size (so unknown game fonts are covered);
  * real digits cut from ROB RUN's own screen (training/game_glyphs.npz).

Run:  python training/train_digits.py            -> evaluates, then writes digits.npz
      python training/train_digits.py --eval     -> evaluation only

Needs scikit-learn (only here, not in the app).
"""
from __future__ import annotations

import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import glyphs as G  # noqa: E402

FONT_DIR = r"C:\Windows\Fonts"
# Plain text faces. Left out on purpose: programming fonts (slashed or dotted
# zero), script/handwriting faces and icon fonts.
FONT_FILES = [
    "arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf", "ariblk.ttf", "bahnschrift.ttf",
    "calibri.ttf", "calibrib.ttf", "calibril.ttf", "segoeui.ttf", "segoeuib.ttf", "segoeuil.ttf",
    "segoeuisl.ttf", "seguisb.ttf", "seguibl.ttf", "segoeuii.ttf", "SegUIVar.ttf", "tahoma.ttf",
    "tahomabd.ttf", "verdana.ttf", "verdanab.ttf", "trebuc.ttf", "trebucbd.ttf", "framd.ttf",
    "framdit.ttf", "impact.ttf", "micross.ttf", "lucon.ttf", "cour.ttf", "courbd.ttf", "times.ttf",
    "timesbd.ttf", "cambriab.ttf", "pala.ttf", "palab.ttf", "sylfaen.ttf", "ebrima.ttf",
    "ebrimabd.ttf", "gadugi.ttf", "gadugib.ttf", "LeelawUI.ttf", "LeelaUIb.ttf", "LeelUIsl.ttf",
    "malgun.ttf", "malgunbd.ttf", "malgunsl.ttf", "ntailu.ttf", "ntailub.ttf", "Nirmala.ttc",
    "YuGothB.ttc", "YuGothM.ttc", "YuGothL.ttc", "msgothic.ttc", "msyh.ttc", "msyhbd.ttc",
    "msyhl.ttc", "msjh.ttc", "msjhbd.ttc", "Noto Sans SC (TrueType).otf",
    "Noto Sans SC Bold (TrueType).otf", "SansSerifCollection.ttf", "mmrtext.ttf", "mmrtextb.ttf",
    "corbel.ttf", "corbelb.ttf", "Candara.ttf", "Candarab.ttf", "constan.ttf", "georgia.ttf",
    "georgiab.ttf",
]
RENDER = 96
AUG_PER_GLYPH = 26
rng = np.random.default_rng(7)


def render_digits(font: ImageFont.FreeTypeFont) -> list[np.ndarray] | None:
    """Ten digit masks on a shared baseline, or None if the face is unsuitable."""
    masks, tops, bottoms = [], [], []
    for d in "0123456789":
        img = Image.new("L", (RENDER * 3, RENDER * 3), 0)
        ImageDraw.Draw(img).text((RENDER, RENDER // 2), d, fill=255, font=font)
        arr = np.array(img)
        ys, xs = np.nonzero(arr > 127)
        if len(xs) < 50:
            return None
        tops.append(ys.min())
        bottoms.append(ys.max())
        masks.append((arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1] > 127).astype(np.uint8) * 255)
    height = np.median(np.array(bottoms) - np.array(tops))
    # Old-style numerals hang above/below the line; they would teach wrong shapes.
    if np.ptp(tops) > 0.12 * height or np.ptp(bottoms) > 0.12 * height:
        return None
    return masks


def font_faces():
    """Yield (family_id, face_name, digit_masks) for every usable face."""
    for fname in FONT_FILES:
        path = os.path.join(FONT_DIR, fname)
        if not os.path.exists(path):
            continue
        for index in range(4 if fname.lower().endswith(".ttc") else 1):
            try:
                font = ImageFont.truetype(path, RENDER, index=index)
            except Exception:
                break
            variations = []
            try:
                variations = font.get_variation_names()
            except Exception:
                pass
            if variations:
                for v in variations:
                    try:
                        font.set_variation_by_name(v)
                    except Exception:
                        continue
                    masks = render_digits(font)
                    if masks:
                        yield fname, f"{fname}#{v.decode(errors='ignore')}", masks
            else:
                masks = render_digits(font)
                if masks:
                    yield fname, f"{fname}#{index}", masks


def holes(mask: np.ndarray) -> int:
    _, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    return 0 if hier is None else int((hier[0][:, 3] >= 0).sum())


def one_piece(mask: np.ndarray) -> bool:
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n < 2:
        return False
    areas = stats[1:, cv2.CC_STAT_AREA]
    return areas.max() >= 0.97 * areas.sum()


def augment(mask: np.ndarray, strong: bool = True) -> np.ndarray | None:
    """Random slant, condensing, stroke weight and raster size."""
    m = cv2.copyMakeBorder(mask, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=0)
    base_holes = holes(m)
    # stroke weight
    step = int(rng.integers(-5, 4)) if strong else int(rng.integers(-2, 3))
    if step:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * abs(step) + 1,) * 2)
        changed = cv2.erode(m, kernel) if step < 0 else cv2.dilate(m, kernel)
        if one_piece(changed) and holes(changed) == base_holes:
            m = changed
    h, w = m.shape
    # condense, then slant
    sx = rng.uniform(0.45, 1.0) if strong else rng.uniform(0.85, 1.0)
    m = cv2.resize(m, (max(8, int(w * sx)), h), interpolation=cv2.INTER_AREA)
    h, w = m.shape
    k = rng.uniform(-0.06, 0.36) if strong else rng.uniform(-0.05, 0.05)
    pad = int(abs(k) * h) + 2
    m = cv2.copyMakeBorder(m, 0, 0, pad, pad, cv2.BORDER_CONSTANT, value=0)
    mat = np.float32([[1, -k, k * h], [0, 1, 0]])
    m = cv2.warpAffine(m, mat, (m.shape[1], h), flags=cv2.INTER_LINEAR)
    # raster at a screen-like size, soften, threshold like the reader does
    ys, xs = np.nonzero(m > 127)
    if len(xs) < 20:
        return None
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    target_h = int(rng.integers(24, 56))
    f = target_h / m.shape[0]
    small = cv2.resize(m, (max(3, int(round(m.shape[1] * f))), target_h), interpolation=cv2.INTER_AREA)
    sigma = rng.uniform(0.0, 0.7)
    if sigma > 0.15:
        small = cv2.GaussianBlur(small, (0, 0), sigma)
    binary = (small > rng.uniform(90, 165)).astype(np.uint8) * 255
    if not one_piece(binary):
        return None
    return binary


def featurize(mask: np.ndarray) -> np.ndarray | None:
    norm = G.normalize_glyph(mask)
    return None if norm is None else G.features(norm)


def build_synthetic():
    feats, labels, families = [], [], []
    faces = list(font_faces())
    for family, _face, masks in faces:
        for digit, mask in enumerate(masks):
            for _ in range(AUG_PER_GLYPH):
                aug = augment(mask)
                f = None if aug is None else featurize(aug)
                if f is not None:
                    feats.append(f)
                    labels.append(digit)
                    families.append(family)
    return np.array(feats), np.array(labels), np.array(families), len(faces)


def load_game():
    path = os.path.join(HERE, "game_glyphs.npz")
    if not os.path.exists(path):
        return [], np.array([], dtype=int), np.array([])
    data = np.load(path, allow_pickle=True)
    return list(data["masks"]), data["labels"].astype(int), data["sources"]


def fit(x, y):
    from sklearn.neural_network import MLPClassifier
    mean, std = x.mean(axis=0), x.std(axis=0) + 1e-6
    clf = MLPClassifier(hidden_layer_sizes=(128,), alpha=1e-3, max_iter=80, random_state=0,
                        early_stopping=True, n_iter_no_change=8)
    clf.fit((x - mean) / std, y)
    return {"mean": mean.astype(np.float32), "std": std.astype(np.float32),
            "w1": clf.coefs_[0].astype(np.float32), "b1": clf.intercepts_[0].astype(np.float32),
            "w2": clf.coefs_[1].astype(np.float32), "b2": clf.intercepts_[1].astype(np.float32)}


def predict(model, x):
    hidden = np.maximum(0.0, ((x - model["mean"]) / model["std"]) @ model["w1"] + model["b1"])
    logits = hidden @ model["w2"] + model["b2"]
    logits -= logits.max(axis=1, keepdims=True)
    p = np.exp(logits)
    return p / p.sum(axis=1, keepdims=True)


def main():
    eval_only = "--eval" in sys.argv
    x, y, fam, n_faces = build_synthetic()
    print(f"synthetic: {len(x)} samples from {n_faces} faces / {len(set(fam))} font files")
    game_masks, game_y, game_src = load_game()
    game_x = np.array([featurize(m) for m in game_masks]) if game_masks else np.zeros((0, x.shape[1]))
    print(f"game glyphs: {len(game_masks)}  per digit: { {d: int((game_y == d).sum()) for d in range(10)} }")

    # A. unseen fonts
    files = sorted(set(fam))
    held = set(files[::5])
    test = np.isin(fam, list(held))
    model = fit(x[~test], y[~test])
    p = predict(model, x[test])
    print(f"[A] unseen font files ({len(held)}): accuracy {np.mean(p.argmax(1) == y[test]):.4f} "
          f"on {test.sum()} samples; mean confidence {p.max(1).mean():.3f}")

    # B. the game's own typeface, never seen in training
    model = fit(x, y)
    if len(game_x):
        p = predict(model, game_x)
        pred = p.argmax(1)
        print(f"[B] real game glyphs with synthetic-only training: {np.mean(pred == game_y):.4f} "
              f"({int((pred == game_y).sum())}/{len(game_y)}); min confidence on correct {p.max(1)[pred == game_y].min():.3f}")
        for i in np.nonzero(pred != game_y)[0]:
            print(f"    miss: true {game_y[i]} -> {pred[i]} (p={p[i].max():.2f}) {game_src[i]}")
    if eval_only:
        return

    # Final model: synthetic + augmented real glyphs
    extra_x, extra_y = [], []
    for mask, label in zip(game_masks, game_y):
        big = cv2.resize(mask, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
        big = (big > 127).astype(np.uint8) * 255
        f0 = featurize(mask)
        if f0 is not None:
            extra_x.append(f0)
            extra_y.append(label)
        for _ in range(40):
            aug = augment(big, strong=False)
            f = None if aug is None else featurize(aug)
            if f is not None:
                extra_x.append(f)
                extra_y.append(label)
    if extra_x:
        x = np.vstack([x, np.array(extra_x)])
        y = np.concatenate([y, np.array(extra_y)])
    model = fit(x, y)
    p = predict(model, x)
    print(f"final model: {len(x)} samples, training accuracy {np.mean(p.argmax(1) == y):.4f}")
    np.savez_compressed(G.MODEL_PATH, **model)
    print("wrote", G.MODEL_PATH, f"({os.path.getsize(G.MODEL_PATH) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
