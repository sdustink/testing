"""
Train the NoDiabeto model and save it as models/model.pkl.

This reproduces the notebook (notebook886ac5bb46.ipynb) exactly:
  - same train.csv / test.csv from the EDA step
  - same dropped columns, same preprocessing ColumnTransformer
  - RandomForest with the best GridSearchCV parameters from the notebook
    (max_depth=20, max_features=0.5, min_samples_leaf=5, n_estimators=200,
     class_weight='balanced', random_state=42)

On top of the notebook model it adds two things the web app needs:
  1. A calibrator. The notebook uses class_weight='balanced', which pushes
     raw probabilities far above real-world rates. An isotonic calibrator,
     fitted on 5-fold out-of-fold predictions of the TRAIN set only, converts
     P(prediabetes)+P(diabetes) into a rate that matches the data.
     The test set is never used for fitting, so test metrics stay honest.
  2. A background sample of 3,000 real respondents, used at request time to
     explain which answers push a person's score up or down.

Usage (from the backend/ folder):
    python ml/train_model.py --train data/train.csv --test data/test.csv
"""
import argparse
import json
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import (
    accuracy_score, average_precision_score, balanced_accuracy_score,
    classification_report, f1_score, roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, RobustScaler, label_binarize

RANDOM_STATE = 42
TARGET = "Diabetes_012"

# Columns removed in the notebook (leakage / duplicates of other columns)
DROP_COLS = ["diabetes_label", "age_group", "bmi_category", "bmi_outlier"]

# Feature groups, copied from the notebook
CONTINUOUS = ["BMI"]
BOUNDED_COUNTS = ["MentHlth", "PhysHlth"]
ORDINAL = ["GenHlth", "Age", "Education", "Income"]

# Best parameters found by GridSearchCV in the notebook
BEST_RF_PARAMS = dict(
    n_estimators=200, max_depth=20, min_samples_leaf=5, max_features=0.5,
)

# Risk bands on the calibrated probability of prediabetes OR diabetes.
# Chosen from the calibrated distribution (see the report printed below).
RISK_BANDS = [
    ("Low", 0.00),
    ("Moderate", 0.12),
    ("High", 0.30),
    ("Very high", 0.50),
]


def split_xy(df):
    X = df.drop(columns=[TARGET] + [c for c in DROP_COLS if c in df.columns]).astype("float32")
    y = df[TARGET].astype(int)
    return X, y


def build_pipeline(feature_cols):
    binary = [c for c in feature_cols if c not in CONTINUOUS + BOUNDED_COUNTS + ORDINAL]
    prep = ColumnTransformer(
        transformers=[
            ("bmi_robust", RobustScaler(), CONTINUOUS),
            ("days_minmax", MinMaxScaler(), BOUNDED_COUNTS),
            ("ordinal_minmax", MinMaxScaler(), ORDINAL),
            ("binary", "passthrough", binary),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    rf = RandomForestClassifier(
        class_weight="balanced", n_jobs=-1, random_state=RANDOM_STATE,
        **BEST_RF_PARAMS,
    )
    return Pipeline([("prep", prep), ("model", rf)])


def band_for(p):
    level = RISK_BANDS[0][0]
    for name, lower in RISK_BANDS:
        if p >= lower:
            level = name
    return level


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default="data/train.csv")
    ap.add_argument("--test", default="data/test.csv")
    ap.add_argument("--out", default="models/model.pkl")
    ap.add_argument("--meta", default="models/model_meta.json")
    args = ap.parse_args()

    train_df, test_df = pd.read_csv(args.train), pd.read_csv(args.test)
    X_train, y_train = split_xy(train_df)
    X_test, y_test = split_xy(test_df)
    feature_cols = list(X_train.columns)
    print(f"train {X_train.shape}  test {X_test.shape}")

    pipe = build_pipeline(feature_cols)
    t0 = time.time()
    pipe.fit(X_train, y_train)
    print(f"fit done in {time.time() - t0:.0f}s")
    rf = pipe.named_steps["model"]

    # ---- calibration on out-of-fold predictions (train only) ----------------
    # Why not the forest's own out-of-bag estimates? With scikit-learn 1.9 and
    # class_weight='balanced', every prediabetes row came back with all-zero OOB
    # probabilities (2.0% of rows, all positives), which wrecked the low end of the
    # calibration curve. 5-fold cross-validation has no such problem.
    t0 = time.time()
    oof = cross_val_predict(
        build_pipeline(feature_cols), X_train, y_train, method="predict_proba",
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE))
    assert np.allclose(oof.sum(axis=1), 1.0), "out-of-fold probabilities must sum to 1"
    oof_score = oof[:, 1] + oof[:, 2]
    oof_target = (y_train.values > 0).astype(int)
    calibrator = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
    calibrator.fit(oof_score, oof_target)
    print(f"calibrator fitted on {len(oof_score)} out-of-fold rows ({time.time() - t0:.0f}s), "
          f"out-of-fold AUC {roc_auc_score(oof_target, oof_score):.4f}")

    # ---- evaluation on the untouched test set -------------------------------
    proba = pipe.predict_proba(X_test)
    pred = pipe.predict(X_test)
    y_bin3 = label_binarize(y_test, classes=[0, 1, 2])
    metrics3 = {
        "f1_macro": f1_score(y_test, pred, average="macro"),
        "balanced_accuracy": balanced_accuracy_score(y_test, pred),
        "accuracy": accuracy_score(y_test, pred),
        "roc_auc_ovr_macro": roc_auc_score(y_test, proba, multi_class="ovr", average="macro"),
        "pr_auc_macro": average_precision_score(y_bin3, proba, average="macro"),
    }
    class_names = ["No diabetes", "Prediabetes", "Diabetes"]
    report = classification_report(y_test, pred, target_names=class_names, digits=3, output_dict=True)
    print(classification_report(y_test, pred, target_names=class_names, digits=3))

    raw_score = proba[:, 1] + proba[:, 2]
    cal_score = calibrator.predict(raw_score)
    y_at_risk = (y_test.values > 0).astype(int)
    levels = np.array([band_for(p) for p in cal_score])
    bands = {}
    for name, _ in RISK_BANDS:
        m = levels == name
        bands[name] = {
            "share_of_test_people": float(m.mean()),
            "actual_prediabetes_or_diabetes_rate": float(y_at_risk[m].mean()) if m.any() else None,
        }
    risk_metrics = {
        "at_risk_roc_auc": float(roc_auc_score(y_at_risk, raw_score)),
        "at_risk_pr_auc": float(average_precision_score(y_at_risk, raw_score)),
        "at_risk_base_rate": float(y_at_risk.mean()),
        "calibrated_mean_score": float(cal_score.mean()),
        "bands": bands,
    }
    print("at-risk (prediabetes or diabetes) ROC-AUC:", round(risk_metrics["at_risk_roc_auc"], 4))
    for k, v in bands.items():
        print(f"  {k:<10} share={v['share_of_test_people']:.3f}  actual rate={v['actual_prediabetes_or_diabetes_rate']}")

    # ---- global importance + background sample ------------------------------
    names = list(pipe.named_steps["prep"].get_feature_names_out())
    importance = dict(sorted(zip(names, map(float, rf.feature_importances_)), key=lambda kv: -kv[1]))
    background = X_train.sample(n=3000, random_state=RANDOM_STATE).reset_index(drop=True)

    # Serve with one thread per request; the web server handles concurrency.
    rf.n_jobs = 1

    meta = {
        "model_name": "RandomForest",
        "model_version": time.strftime("%Y%m%d"),
        "task": "multiclass (0 = no diabetes, 1 = prediabetes, 2 = diabetes)",
        "feature_order": feature_cols,
        "risk_bands": RISK_BANDS,
        "best_params": BEST_RF_PARAMS,
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "test_metrics_3class": {k: float(v) for k, v in metrics3.items()},
        "test_classification_report": report,
        "test_metrics_at_risk": risk_metrics,
        "global_feature_importance": importance,
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
    }

    bundle = {
        "pipeline": pipe,
        "calibrator": calibrator,
        "feature_order": feature_cols,
        "background": background,
        "risk_bands": RISK_BANDS,
        "meta": meta,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    # joblib writes a standard pickle file; compress=3 shrinks it from ~310 MB to ~80 MB
    # (small enough for GitHub) and joblib.load() reads it back transparently.
    joblib.dump(bundle, args.out, compress=3)
    Path(args.meta).write_text(json.dumps(meta, indent=2))
    print(f"saved {args.out} ({Path(args.out).stat().st_size / 1e6:.1f} MB) and {args.meta}")


if __name__ == "__main__":
    main()
