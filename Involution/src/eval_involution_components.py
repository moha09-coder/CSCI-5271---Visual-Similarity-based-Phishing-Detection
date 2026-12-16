import os
import time
import argparse
from datetime import datetime

import cv2
import numpy as np
import pandas as pd
import paddle
import paddle.nn as nn
import paddle.vision.transforms as T
from sklearn.metrics.pairwise import cosine_similarity

from dataloader import APWGFeature, TargetFeature
from model import RedNet, BottleneckBlock


class FeatureExtractor(nn.Layer):
    def __init__(self, pretrained_model):
        super(FeatureExtractor, self).__init__()
        self.pretrained_model = pretrained_model
        self.pretrained_model.fc = nn.Identity()

    def forward(self, x):
        return self.pretrained_model(x)


def to_gray_3channel(image):
    """Convert BGR image to grayscale, then copy gray values into 3 channels."""
    image_u8 = np.clip(image, 0, 255).astype(np.uint8)
    gray = cv2.cvtColor(image_u8, cv2.COLOR_BGR2GRAY)
    gray3 = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    return gray3.astype("float32")


RGB_TRANSFORM = T.Compose([
    T.Resize((224, 224)),
    T.Normalize(
        mean=[123.675, 116.28, 103.53],
        std=[58.395, 57.12, 57.375],
        to_rgb=True,
        data_format="HWC",
    ),
    T.ToTensor(),
])

GRAY_TRANSFORM = T.Compose([
    to_gray_3channel,
    T.Resize((224, 224)),
    T.Normalize(
        mean=[123.675, 116.28, 103.53],
        std=[58.395, 57.12, 57.375],
        to_rgb=True,
        data_format="HWC",
    ),
    T.ToTensor(),
])


def build_feature_extractor(weights_path):
    model = RedNet(BottleneckBlock, 26)
    params = paddle.load(weights_path)
    model.set_dict(params)

    extractor = FeatureExtractor(model)
    extractor.eval()
    return extractor


def extract_involution_features(dataset, feature_extractor, batch_size=64):
    loader = paddle.io.DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=1,
        drop_last=False,
    )

    feature_batches = []

    for images in loader:
        with paddle.no_grad():
            features = feature_extractor(images)
        feature_batches.append(features.numpy())

    return np.concatenate(feature_batches, axis=0)


def best_cosine_matches(test_features, target_features, index_to_brand):
    similarities = cosine_similarity(test_features, target_features)

    max_values = np.max(similarities, axis=1)
    max_indices = np.argmax(similarities, axis=1)

    brands = np.array([
        index_to_brand.get(int(index), None)
        for index in max_indices
    ])

    return max_indices, max_values, brands


def l2_normalize(vector):
    norm = np.linalg.norm(vector)
    if norm == 0:
        return vector
    return vector / norm


# 224 x 224 HOG descriptor.
# This captures edge direction and local structure and is mostly insensitive to hue.
HOG = cv2.HOGDescriptor(
    _winSize=(224, 224),
    _blockSize=(32, 32),
    _blockStride=(16, 16),
    _cellSize=(16, 16),
    _nbins=9,
)


def hog_feature(image_path):
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (224, 224))

    feature = HOG.compute(gray).reshape(-1).astype(np.float32)
    return l2_normalize(feature)


def hsv_feature(image_path):
    """
    Build an HSV histogram while suppressing plain white background.

    The mask keeps colored pixels as well as dark pixels, so black logo
    variants are still represented instead of being discarded.
    """
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)

    foreground = ((s > 20) | (v < 240)).astype(np.uint8) * 255

    hist = cv2.calcHist(
        [hsv],
        [0, 1, 2],
        foreground,
        [12, 8, 8],
        [0, 180, 0, 256, 0, 256],
    )

    feature = hist.flatten().astype(np.float32)
    return l2_normalize(feature)


def handcrafted_features(image_paths, extractor):
    return np.stack([extractor(path) for path in image_paths], axis=0)


def target_paths_from_csv(df_target, targetlist_path):
    """
    The original expand277 CSV stores paths such as:
        expand277/Brand/10.png

    Therefore paths are resolved relative to the parent targetlist folder.
    This also supports custom CSVs such as chase_single.csv.
    """
    target_root = os.path.dirname(targetlist_path)
    return [
        os.path.join(target_root, filename)
        for filename in df_target["filename"].tolist()
    ]


def get_or_create_target_involution_features(
    args,
    tag,
    transform,
    cache_suffix,
    feature_extractor,
):
    cache_path = f"dataset/targetlist_{tag}_feature{cache_suffix}.npy"

    if os.path.exists(cache_path):
        print(f"Using cached target features: {cache_path}")
        return np.load(cache_path)

    print(f"Cached target features not found. Creating: {cache_path}")

    csv_path = f"dataset/{tag}.csv"

    dataset = TargetFeature(
        csv_path,
        transform,
        os.path.dirname(args.targetlist),
    )

    features = extract_involution_features(dataset, feature_extractor)
    np.save(cache_path, features)

    print(f"Saved target features: {cache_path}")
    return features


def get_or_create_handcrafted_target_features(
    tag,
    target_paths,
    extractor,
    name,
):
    cache_path = f"dataset/targetlist_{tag}_{name}.npy"

    if os.path.exists(cache_path):
        print(f"Using cached target features: {cache_path}")
        return np.load(cache_path)

    print(f"Creating {name} target features...")
    features = handcrafted_features(target_paths, extractor)
    np.save(cache_path, features)

    print(f"Saved target features: {cache_path}")
    return features


if __name__ == "__main__":
    date = datetime.today().strftime("%Y-%m-%d")
    print("Today is:", date)

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "-input_csv",
        default="../../../data/phishing4190/phishing4190_2_logo.csv",
        help="Input CSV path to test",
    )

    parser.add_argument(
        "-input_folder",
        default="../../../data/phishing4190",
        help="Folder containing test logo images",
    )

    parser.add_argument(
        "-weights",
        type=str,
        required=True,
        help="Involution model weights path",
    )

    parser.add_argument(
        "-targetlist",
        type=str,
        required=True,
        help="Targetlist folder path",
    )

    # Keep 0.7 because this is the Involution threshold used in the paper.
    parser.add_argument(
        "--involution_threshold",
        type=float,
        default=0.7,
        help="RGB Involution similarity threshold",
    )

    # Experimental only. We will tune this after collecting results.
    parser.add_argument(
        "--structure_threshold",
        type=float,
        default=0.8,
        help="Experimental threshold for gray/HOG structural evidence",
    )

    args = parser.parse_args()

    start = time.time()
    print(f"Start Eval Time: {start}")

    # Read test CSV.
    df_test = pd.read_csv(args.input_csv)
    df_test["logo_path"] = df_test["logo_path"].apply(
        lambda x: os.path.join(args.input_folder, x)
    )

    tag = args.targetlist.rstrip("/").split("/")[-1]
    target_csv = f"dataset/{tag}.csv"

    if not os.path.exists(target_csv):
        raise FileNotFoundError(
            f"Missing {target_csv}. "
            f"Create the target CSV before running this script."
        )

    df_target = pd.read_csv(target_csv)

    if "filename" not in df_target.columns or "brand" not in df_target.columns:
        raise ValueError(
            f"{target_csv} must contain 'filename' and 'brand' columns."
        )

    df_target["indices"] = range(len(df_target))
    index_to_brand = dict(zip(df_target["indices"], df_target["brand"]))

    target_image_paths = target_paths_from_csv(df_target, args.targetlist)
    test_image_paths = df_test["logo_path"].tolist()

    # ---------------------------------------------------------
    # 1. Existing Involution RGB representation
    # ---------------------------------------------------------
    print("\n[1/4] RGB Involution features")
    feature_extractor = build_feature_extractor(args.weights)

    target_rgb = get_or_create_target_involution_features(
        args,
        tag,
        RGB_TRANSFORM,
        "",
        feature_extractor,
    )

    test_rgb_dataset = APWGFeature(df_test, RGB_TRANSFORM)
    test_rgb = extract_involution_features(
        test_rgb_dataset,
        feature_extractor,
    )

    _, rgb_score, rgb_brand = best_cosine_matches(
        test_rgb,
        target_rgb,
        index_to_brand,
    )

    # ---------------------------------------------------------
    # 2. Grayscale Involution representation
    # ---------------------------------------------------------
    print("\n[2/4] Grayscale Involution features")

    target_gray = get_or_create_target_involution_features(
        args,
        tag,
        GRAY_TRANSFORM,
        "_gray",
        feature_extractor,
    )

    test_gray_dataset = APWGFeature(df_test, GRAY_TRANSFORM)
    test_gray = extract_involution_features(
        test_gray_dataset,
        feature_extractor,
    )

    _, gray_score, gray_brand = best_cosine_matches(
        test_gray,
        target_gray,
        index_to_brand,
    )

    # ---------------------------------------------------------
    # 3. HOG structural representation
    # ---------------------------------------------------------
    print("\n[3/4] HOG structural features")

    target_hog = get_or_create_handcrafted_target_features(
        tag,
        target_image_paths,
        hog_feature,
        "hog",
    )

    test_hog = handcrafted_features(
        test_image_paths,
        hog_feature,
    )

    _, hog_score, hog_brand = best_cosine_matches(
        test_hog,
        target_hog,
        index_to_brand,
    )

    # ---------------------------------------------------------
    # 4. HSV color representation
    # ---------------------------------------------------------
    print("\n[4/4] HSV color features")

    target_hsv = get_or_create_handcrafted_target_features(
        tag,
        target_image_paths,
        hsv_feature,
        "hsv",
    )

    test_hsv = handcrafted_features(
        test_image_paths,
        hsv_feature,
    )

    _, color_score, color_brand = best_cosine_matches(
        test_hsv,
        target_hsv,
        index_to_brand,
    )

    # ---------------------------------------------------------
    # Experimental interpretation
    # ---------------------------------------------------------
    structure_agreement = (
        (gray_brand == hog_brand)
        & (gray_score >= args.structure_threshold)
        & (hog_score >= args.structure_threshold)
    )

    possible_visual_modification = (
        (rgb_score < args.involution_threshold)
        & structure_agreement
    )

    output = pd.DataFrame({
        "logo_path": test_image_paths,
        "true_brand": df_test["brand"].tolist(),

        "involution_rgb_score": rgb_score,
        "involution_rgb_brand": rgb_brand,

        "involution_gray_score": gray_score,
        "involution_gray_brand": gray_brand,

        "hog_structure_score": hog_score,
        "hog_structure_brand": hog_brand,

        "hsv_color_score": color_score,
        "hsv_color_brand": color_brand,

        "structure_agreement": structure_agreement,
        "possible_visual_modification": possible_visual_modification,
    })

    output_path = f"eval_{tag}_component_similarity.csv"
    output.to_csv(output_path, index=False)

    print("\nSaved:", output_path)
    print(output.to_string(index=False))
    print(f"\nFinished in {time.time() - start:.2f} seconds")
