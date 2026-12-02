"""
Loads models/model.pkl once at startup and turns a dict of answers into a result.

Risk score
    Raw model output is P(prediabetes) + P(diabetes). Because the model was trained
    with class_weight='balanced', raw numbers are inflated, so they are passed through
    an isotonic calibrator (fitted on train out-of-bag predictions). The calibrated
    score reads as: "of people with similar answers in the survey data, about this
    share had prediabetes or diabetes".

Explanation ("what is pushing your number")
    For every feature, the user's value is swapped for values taken from background
    respondents of a similar age (the Age feature itself is compared with everyone),
    one feature at a time. The drop (or rise) in the calibrated score is that feature's
    impact, in percentage points. Positive impact = your answer raises the score
    compared with a typical person your age.
"""
import logging

import joblib
import numpy as np
import pandas as pd

from . import config
from .features import FEATURES, known_direction, value_text
from .recommendations import build_recommendations

log = logging.getLogger("nodiabeto.model")

CLASS_NAMES = ["No diabetes", "Prediabetes", "Diabetes"]
BACKGROUND_SIZE, MIN_MATCHED = 100, 60
MIN_IMPACT_PP = 0.5          # ignore factors that move the score by less than this
MAX_RAISING, MAX_LOWERING = 5, 3

DISCLAIMER = (
    "NoDiabeto is a screening and education tool, not a diagnosis. "
    "Only a blood test (fasting glucose or HbA1c) ordered by a health professional can confirm diabetes."
)

MEANING = {
    "Low": "Your answers look similar to people who mostly did not have prediabetes or diabetes.",
    "Moderate": "Your answers look similar to a group where roughly one in five had prediabetes or diabetes.",
    "High": "Your answers look similar to a group where a large share had prediabetes or diabetes. A blood sugar test is worth doing soon.",
    "Very high": "Your answers look similar to a group where most had prediabetes or diabetes. Please get a blood sugar test from a health professional soon.",
}


def _consistent(feature, value, impact):
    """False when the model's local effect contradicts the direction seen in the survey data."""
    d = known_direction(feature, value)
    return d == 0 or impact == 0 or (impact > 0) == (d > 0)


class ModelService:
    def __init__(self):
        self.pipeline = None
        self.calibrator = None
        self.feature_order = []
        self.background = None
        self.bands = []
        self.meta = {}

    # ------------------------------------------------------------------ loading
    def load(self, path=config.MODEL_PATH):
        # NOTE: pickle files can run code when loaded. Only ever load a model.pkl
        # that your own team produced with ml/train_model.py.
        bundle = joblib.load(path)
        self.pipeline = bundle["pipeline"]
        self.calibrator = bundle["calibrator"]
        self.feature_order = bundle["feature_order"]
        self.background = bundle["background"]
        self.bands = bundle["risk_bands"]
        self.meta = bundle["meta"]
        self.predict({f: 0 for f in self.feature_order} | {"BMI": 25, "GenHlth": 3, "Age": 5,
                                                          "Education": 4, "Income": 5})  # warm-up
        log.info("model loaded: %s v%s", self.meta.get("model_name"), self.meta.get("model_version"))

    @property
    def ready(self):
        return self.pipeline is not None

    # ---------------------------------------------------------------- internals
    def _frame(self, rows):
        return pd.DataFrame(rows, columns=self.feature_order).astype("float32")

    def _calibrated(self, frame):
        proba = self.pipeline.predict_proba(frame)
        return self.calibrator.predict(proba[:, 1] + proba[:, 2]), proba

    def level_for(self, score):
        level = self.bands[0][0]
        for name, lower in self.bands:
            if score >= lower:
                level = name
        return level

    def _background_for(self, age, feature):
        """Background rows to swap in: same age group for most features, everyone for Age."""
        if feature == "Age":
            return self.background.head(BACKGROUND_SIZE)
        width = 1
        while True:
            near = self.background[(self.background["Age"] - age).abs() <= width]
            if len(near) >= MIN_MATCHED or width >= 12:
                return near.head(BACKGROUND_SIZE)
            width += 1

    def _factor_impacts(self, row, user_score):
        """One-at-a-time substitution against the background sample."""
        age = row[self.feature_order.index("Age")]
        blocks, sizes = [], []
        for feat in self.feature_order:
            bg = self._background_for(age, feat)
            block = pd.DataFrame([row] * len(bg), columns=self.feature_order).astype("float32")
            block[feat] = bg[feat].values
            blocks.append(block)
            sizes.append(len(bg))
        scores, _ = self._calibrated(pd.concat(blocks, ignore_index=True))
        impacts, start = {}, 0
        for feat, n in zip(self.feature_order, sizes):
            impacts[feat] = float(user_score - scores[start:start + n].mean())
            start += n
        return impacts

    # ------------------------------------------------------------------- public
    def predict(self, answers):
        row = [float(answers[f]) for f in self.feature_order]
        frame = self._frame([row])
        scores, proba = self._calibrated(frame)
        score = float(scores[0])
        level = self.level_for(score)

        impacts = self._factor_impacts(row, score)
        all_factors = []
        for feat, impact in impacts.items():
            meta = FEATURES[feat]
            all_factors.append({
                "feature": feat,
                "label": meta["label"],
                "value": answers[feat],
                "valueText": value_text(feat, answers[feat]),
                "impact": round(impact * 100, 1),          # percentage points
                "direction": "raises" if impact > 0 else "lowers" if impact < 0 else "neutral",
                "consistentWithData": _consistent(feat, answers[feat], impact),
                "kind": meta["kind"],
                "modifiable": meta["modifiable"],
            })
        all_factors.sort(key=lambda f: -abs(f["impact"]))

        visible = [f for f in all_factors
                   if FEATURES[f["feature"]].get("showFactor", True)
                   and f["consistentWithData"] and abs(f["impact"]) >= MIN_IMPACT_PP]
        raising = [f for f in visible if f["impact"] > 0][:MAX_RAISING]
        lowering = [f for f in visible if f["impact"] < 0][:MAX_LOWERING]

        recs = build_recommendations(answers, {f["feature"]: f["impact"] / 100 for f in all_factors}, level)

        return {
            "riskLevel": level,
            "riskScore": round(score * 100, 1),                  # % of similar people with pre/diabetes
            "confidence": round(max(score, 1 - score) * 100, 1),  # certainty of the at-risk / not-at-risk side
            "meaning": MEANING[level],
            "riskLevels": [{"name": n, "minScore": round(lo * 100)} for n, lo in self.bands],
            "factorsRaising": raising,
            "factorsLowering": lowering,
            "allFactors": all_factors,
            "recommendations": recs,
            "modelDetails": {
                "modelName": self.meta.get("model_name"),
                "modelVersion": self.meta.get("model_version"),
                "predictedClass": CLASS_NAMES[int(np.argmax(proba[0]))],
                "rawClassProbabilities": {n: round(float(p), 4) for n, p in zip(CLASS_NAMES, proba[0])},
                "note": "Raw probabilities come from a class-balanced model and are NOT calibrated; "
                        "use riskScore for display.",
            },
            "disclaimer": DISCLAIMER,
        }

    def info(self):
        """Public model facts for an 'about the model' / visualisation section."""
        imp = self.meta["global_feature_importance"]
        return {
            "modelName": self.meta["model_name"],
            "modelVersion": self.meta["model_version"],
            "trainedOnRows": self.meta["train_rows"],
            "testedOnRows": self.meta["test_rows"],
            "dataSource": "CDC Diabetes Health Indicators (BRFSS 2015, United States adults)",
            "testMetrics": self.meta["test_metrics_3class"],
            "atRiskMetrics": {k: v for k, v in self.meta["test_metrics_at_risk"].items()},
            "classReport": self.meta["test_classification_report"],
            "riskLevels": [{"name": n, "minScore": round(lo * 100)} for n, lo in self.bands],
            "featureImportance": [
                {"feature": f, "label": FEATURES[f]["label"], "importance": round(v, 4)}
                for f, v in imp.items()
            ],
            "limitations": [
                "Trained on US survey data from 2015; risk patterns may differ for young adults in Indonesia.",
                "Answers are self-reported, and BMI from self-reported height and weight is often under-reported.",
                "Prediabetes is only about 2% of the training data and the model cannot reliably tell it apart; "
                "the score therefore combines prediabetes and diabetes.",
                "General health, difficulty walking and poor physical health days may partly reflect an existing diagnosis.",
                "A screening aid, not a diagnosis.",
            ],
        }


model_service = ModelService()
