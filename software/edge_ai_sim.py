"""
AirNode-S3 Python copy of the AirNode-S3 classifier, with tests. The weights are set by hand.
Mirrors the exact weights in firmware/src/main.cpp for offline verification & CSV telemetry logging.
"""
import math

CLASS_NAMES = ("CLEAN", "VENTILATE", "FLUX_FUME", "STALE_CO2")

W1 = [
    [-1.8, -0.4, -1.9, -0.8, -1.2, -0.2],
    [ 1.2,  0.5,  0.6,  0.2,  0.3,  0.1],
    [ 0.2,  0.1,  2.1,  2.6,  1.4,  0.2],
    [ 2.4,  0.9,  0.3, -0.2,  0.1,  0.3],
    [-0.5,  0.0,  1.8,  1.5,  1.8,  0.0],
    [ 1.6, -0.3, -0.4, -0.5, -0.2,  0.4],
    [-1.1, -0.2, -1.2, -0.5, -0.8,  0.0],
    [ 0.4,  0.3,  1.1,  1.9,  0.6,  0.2],
]
B1 = [1.4, -0.6, -1.2, -1.4, -1.1, -0.7, 1.0, -0.9]
W2 = [
    [ 1.8, -0.9, -1.6, -1.7, -1.4, -0.8,  1.3, -1.1],
    [-0.8,  1.5, -0.3,  0.4,  0.2,  0.9, -0.5,  0.3],
    [-1.5, -0.2,  2.2, -0.4,  1.6, -0.5, -1.0,  1.7],
    [-1.4,  0.8, -0.5,  2.3, -0.2,  1.4, -0.9, -0.3],
]
B2 = [0.2, -0.1, -0.3, -0.3]


def classify(co2: float, prev_co2: float, voc: float, prev_voc: float, nox: float, temp_c: float):
    x = [
        (co2 - 400.0) / 1000.0,
        (co2 - prev_co2) / 100.0,
        (voc - 100.0) / 200.0,
        (voc - prev_voc) / 50.0,
        nox / 100.0,
        (temp_c - 24.0) / 10.0,
    ]
    h = [max(0.0, B1[i] + sum(W1[i][j] * x[j] for j in range(6))) for i in range(8)]
    logits = [B2[k] + sum(W2[k][i] * h[i] for i in range(8)) for k in range(4)]
    m = max(logits)
    exps = [math.exp(v - m) for v in logits]
    s = sum(exps)
    probs = [e / s for e in exps]
    best = max(range(4), key=lambda k: probs[k])
    return CLASS_NAMES[best], round(probs[best], 4), probs


def run_tests():
    # 1. Clean lab air
    c1, p1, _ = classify(450, 445, 95, 95, 1, 23.8)
    assert c1 == "CLEAN", f"Expected CLEAN, got {c1}"
    # 2. Solder-flux fume spike (rapid VOC + NOx rise while CO2 normal)
    c2, p2, _ = classify(540, 530, 360, 120, 45, 25.0)
    assert c2 == "FLUX_FUME", f"Expected FLUX_FUME, got {c2}"
    # 3. Stale crowded room CO2 buildup (high CO2, normal VOC)
    c3, p3, _ = classify(1850, 1780, 110, 108, 2, 26.5)
    assert c3 == "STALE_CO2", f"Expected STALE_CO2, got {c3}"
    # 4. Mild ventilation recommended
    c4, p4, _ = classify(1050, 1020, 150, 145, 4, 24.5)
    assert c4 in ("VENTILATE", "STALE_CO2"), f"Expected VENTILATE/STALE_CO2, got {c4}"
    print(f"CLASSIFIER_TESTS_PASS: clean=({c1},{p1}) flux=({c2},{p2}) stale=({c3},{p3}) mild=({c4},{p4})")


if __name__ == "__main__":
    run_tests()
