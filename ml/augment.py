import numpy as np


def augment_landmarks(
    features,
    labels,
    *,
    copies=1,
    rotation_degrees=8.0,
    scale_jitter=0.05,
    noise_std=0.005,
    mirror_probability=0.5,
    seed=42,
):
    features = np.asarray(features, dtype=np.float32)
    labels = np.asarray(labels)
    if features.ndim != 2 or features.shape[1] != 63:
        raise ValueError("features must have shape [samples, 63].")
    if labels.ndim != 1 or len(labels) != len(features):
        raise ValueError("labels must have one entry per feature row.")
    if copies < 0:
        raise ValueError("copies cannot be negative.")
    rng = np.random.default_rng(seed)
    generated = [features]
    generated_labels = [labels.copy()]
    for _ in range(copies):
        points = features.reshape(-1, 21, 3).copy()
        angles = np.deg2rad(
            rng.uniform(-rotation_degrees, rotation_degrees, len(points))
        )
        cosines = np.cos(angles)
        sines = np.sin(angles)
        x = points[:, :, 0].copy()
        y = points[:, :, 1].copy()
        points[:, :, 0] = cosines[:, None] * x - sines[:, None] * y
        points[:, :, 1] = sines[:, None] * x + cosines[:, None] * y
        scales = rng.uniform(1 - scale_jitter, 1 + scale_jitter, (len(points), 1, 1))
        points *= scales
        points += rng.normal(0, noise_std, points.shape).astype(np.float32)
        mirrors = rng.random(len(points)) < mirror_probability
        points[mirrors, :, 0] *= -1
        generated.append(points.reshape(-1, 63).astype(np.float32))
        generated_labels.append(labels.copy())
    return (
        np.concatenate(generated, axis=0),
        np.concatenate(generated_labels, axis=0),
    )
