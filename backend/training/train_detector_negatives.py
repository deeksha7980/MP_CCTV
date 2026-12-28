"""Second fine-tuning of the cow detector with pictures WITHOUT cows (COCO val2017), and a fair old/new comparison.

Why: every CBVD-5 picture contains cows, so the first detector also marks clothes, blankets etc. as cows.

Data (every COCO picture is used in exactly one split):
  train  CBVD train keyframes (as before) + 700 COCO pictures without any animal + 60 % of the COCO cow pictures
  val    CBVD val keyframes + 300 COCO pictures without any animal   (early stopping, confidence threshold)
  test   all CBVD test keyframes, 1,000 COCO pictures without any animal, 40 % of the COCO cow pictures (report only)

Acceptance rule, fixed before training and checked on VAL only:
  AP50 on CBVD val may drop by at most 0.01, and pictures without cows that get a false box must at least halve.
The candidate is written to models/detector/candidate_neg.pt; the deployed detector is replaced only with
`compare --deploy` and only if the rule passes (the old weights are kept as cow_yolo11n_cbvd_before_neg.pt).

Usage: python -m backend.training.train_detector_negatives build | train [--epochs 8] [--resume] | compare | deploy
Needs: datasets/coco_val2017/val2017.zip and datasets/coco_annotations/annotations.zip
"""
import argparse
import json
import os
import random
import shutil
import time
import zipfile
from collections import defaultdict
from datetime import datetime

import cv2
import numpy as np
import pandas as pd

from backend import config
from backend.training.eval_detector import evaluate
from backend.training.train_detector import DS as CBVD_DS

DS = config.DATA_DIR / "yolo_cbvd_neg"
OUT = config.MODELS_DIR / "detector"
CANDIDATE = OUT / "candidate_neg.pt"
BACKUP = OUT / "cow_yolo11n_cbvd_before_neg.pt"
COCO = config.PROJECT_ROOT / "datasets"
COCO_COW = 21                       # category id in the annotation file (not the YOLO class index)
COCO_ANIMAL_IDS = set(range(16, 26))
N_NEG = dict(train=700, val=300, test=1000)
MAX_AP_DROP, MAX_FALSE_RATIO = 0.01, 0.5


def build():
    with zipfile.ZipFile(COCO / "coco_annotations" / "annotations.zip") as z:
        ann = json.loads(z.read("annotations/instances_val2017.json"))
    images = {i["id"]: i for i in ann["images"]}
    animals, cows, crowd = set(), defaultdict(list), set()
    for a in ann["annotations"]:
        if a["category_id"] in COCO_ANIMAL_IDS:
            animals.add(a["image_id"])
        if a["category_id"] == COCO_COW:
            cows[a["image_id"]].append(a["bbox"])
            if a["iscrowd"]:
                crowd.add(a["image_id"])
    rng = random.Random(config.SEED)
    neg = sorted(set(images) - animals)
    pos = sorted(set(cows) - crowd)
    rng.shuffle(neg)
    rng.shuffle(pos)
    split, k = {}, 0
    for s, n in N_NEG.items():
        split.update({i: (s, "neg") for i in neg[k:k + n]})
        k += n
    n_train = int(0.6 * len(pos))
    split.update({i: ("train" if j < n_train else "test", "cow") for j, i in enumerate(pos)})

    if DS.exists():
        shutil.rmtree(DS)
    for s in ("train", "val", "test"):
        for kind in ("images", "labels"):
            (DS / kind / s).mkdir(parents=True)
    for s in ("train", "val"):
        for f in (CBVD_DS / "images" / s).glob("*.jpg"):
            os.link(f, DS / "images" / s / f.name)
            shutil.copyfile(CBVD_DS / "labels" / s / f"{f.stem}.txt", DS / "labels" / s / f"{f.stem}.txt")
    rows = []
    with zipfile.ZipFile(COCO / "coco_val2017" / "val2017.zip") as z:
        for i, (s, kind) in split.items():
            im = images[i]
            name = f"coco_{i:012d}"
            path = DS / "images" / s / f"{name}.jpg"
            path.write_bytes(z.read(f"val2017/{i:012d}.jpg"))
            w, h = im["width"], im["height"]
            boxes = cows[i] if kind == "cow" else []
            (DS / "labels" / s / f"{name}.txt").write_text(
                "".join(f"0 {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} {bw / w:.6f} {bh / h:.6f}\n" for x, y, bw, bh in boxes))
            rows.append(dict(image=str(path), split=s, kind=kind,
                             boxes=json.dumps([[x, y, x + bw, y + bh] for x, y, bw, bh in boxes])))
    df = pd.DataFrame(rows)
    df.to_csv(config.MANIFEST_DIR / "coco_detector_extra.csv", index=False)
    (DS / "data.yaml").write_text(f"path: {DS.as_posix()}\ntrain: images/train\nval: images/val\nnames:\n  0: cow\n")
    print(df.groupby(["split", "kind"]).size().to_dict(),
          {s: len(list((DS / "images" / s).glob("*.jpg"))) for s in ("train", "val", "test")})


def train(epochs, batch, resume=False):
    from ultralytics import YOLO
    t0 = time.time()
    last = OUT / "runs" / "cow_yolo11n_neg" / "weights" / "last.pt"  # written after every epoch
    if resume:
        YOLO(str(last)).train(resume=True)
    else:
        YOLO(str(config.FINETUNED_DETECTOR)).train(
            data=str(DS / "data.yaml"), epochs=epochs, imgsz=416, batch=batch, device="cpu", workers=2, cache=False,
            single_cls=True, patience=5, close_mosaic=3, amp=False, plots=False, project=str(OUT / "runs"),
            name="cow_yolo11n_neg", exist_ok=True, seed=config.SEED, deterministic=False, verbose=False)
    shutil.copyfile(OUT / "runs" / "cow_yolo11n_neg" / "weights" / "best.pt", CANDIDATE)
    print("trained in", round(time.time() - t0), "s ->", CANDIDATE)


def predict(weights, images):
    from ultralytics import YOLO
    model = YOLO(str(weights))
    out = {}
    for i in range(0, len(images), config.VIDEO_BATCH):
        part = images[i:i + config.VIDEO_BATCH]
        for p, r in zip(part, model.predict([cv2.imread(p) for p in part], imgsz=416, conf=0.01, verbose=False, device="cpu")):
            b = r.boxes
            out[p] = np.hstack([b.xyxy.numpy(), b.conf.numpy()[:, None]]) if len(b) else np.zeros((0, 5))
    return out


def measure(weights, split):
    boxes = pd.read_csv(config.MANIFEST_DIR / "cbvd_boxes.csv")
    boxes = boxes[(boxes.split == split) & boxes.valid_box]
    if split == "val":  # the val keyframes used for early stopping
        boxes = boxes[boxes.ts.isin([3, 6])]
    extra = pd.read_csv(config.MANIFEST_DIR / "coco_detector_extra.csv")
    extra = extra[extra.split == split]
    barn = {i: g[["px1", "py1", "px2", "py2"]].to_numpy() for i, g in boxes.groupby("image")}
    neg = list(extra[extra.kind == "neg"].image)
    cow = {r.image: np.array(json.loads(r.boxes)) for r in extra[extra.kind == "cow"].itertuples()}
    p = predict(weights, [*barn, *neg, *cow])

    def at(conf):
        r = dict(barn=evaluate({i: p[i] for i in barn}, barn, conf_thr=conf),
                 false_images=round(float(np.mean([(p[i][:, 4] >= conf).any() for i in neg])), 4),
                 false_boxes_per_image=round(float(np.mean([(p[i][:, 4] >= conf).sum() for i in neg])), 4))
        if cow:
            r["coco_cows"] = evaluate({i: p[i] for i in cow}, cow, conf_thr=conf)
        return r
    return at


def best_conf(at):
    """Confidence with the best F1 on barn VAL pictures (same rule as for the first detector)."""
    def f1(c):
        b = at(c)["barn"]
        return 2 * b["precision_at_conf"] * b["recall_at_conf"] / max(b["precision_at_conf"] + b["recall_at_conf"], 1e-9)
    return max((round(c, 2) for c in np.arange(0.15, 0.56, 0.05)), key=f1)


def compare():
    old_w = BACKUP if BACKUP.exists() else config.FINETUNED_DETECTOR
    old_val, new_val = measure(old_w, "val"), measure(CANDIDATE, "val")
    conf = best_conf(new_val)
    ov, nv = old_val(0.30), new_val(conf)
    passed = (nv["barn"]["AP50"] >= ov["barn"]["AP50"] - MAX_AP_DROP
              and nv["false_images"] <= MAX_FALSE_RATIO * ov["false_images"])
    rep = dict(rule=f"VAL: AP50 drop <= {MAX_AP_DROP} and false-picture rate <= {MAX_FALSE_RATIO} x old", passed=passed,
               val=dict(old=dict(conf=0.30, **ov), new=dict(conf=conf, **nv)),
               test=dict(old=dict(conf=0.30, **measure(old_w, "test")(0.30)), new=dict(conf=conf, **measure(CANDIDATE, "test")(conf))))
    (config.REPORTS_DIR / "detector_negatives_report.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=1))


def deploy():
    """Use the candidate if the saved comparison passed the rule; the old weights are kept as a backup."""
    rep = json.loads((config.REPORTS_DIR / "detector_negatives_report.json").read_text())
    if not rep["passed"]:
        raise SystemExit("the candidate did not pass the rule - nothing changed")
    if not BACKUP.exists():
        shutil.copyfile(config.FINETUNED_DETECTOR, BACKUP)
        shutil.copyfile(OUT / "meta.json", OUT / "meta_before_neg.json")
    shutil.copyfile(CANDIDATE, config.FINETUNED_DETECTOR)
    meta = json.loads((OUT / "meta_before_neg.json").read_text())
    meta.update(version=datetime.now().strftime("%Y%m%d-%H%M%S"), init="cow_yolo11n_cbvd_before_neg.pt",
                conf=rep["val"]["new"]["conf"], selected_by=rep["rule"],
                extra_data="COCO val2017: 700 pictures without animals + 60 % of the cow pictures")
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2))
    print("deployed; set DETECT_CONF default to", meta["conf"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["build", "train", "compare", "deploy"])
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--resume", action="store_true", help="train: continue after the last finished epoch")
    a = ap.parse_args()
    if a.step == "build":
        build()
    elif a.step == "train":
        train(a.epochs, a.batch, a.resume)
    elif a.step == "compare":
        compare()
    else:
        deploy()
