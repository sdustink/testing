"""
Rule-based follow-up advice.

Each rule fires from the user's own answers. Its priority combines a fixed base
(how actionable/important the topic is) with how much that answer actually pushed
this person's score up, so advice stays personal instead of generic.
General guidance only; nothing here is a prescription.
"""


def _rule(rid, base, title, reason, feature=None):
    return {"id": rid, "base": base, "title": title, "reason": reason, "feature": feature}


def build_recommendations(a, impacts, level, limit=4):
    """a: answers dict. impacts: feature -> impact as a fraction (0.03 = +3 points)."""
    rules = []

    if a["PhysActivity"] == 0:
        rules.append(_rule(
            "activity", 5, "Move a little most days",
            "You reported no exercise in the past 30 days. Aiming for about 150 minutes of "
            "moderate activity a week, such as brisk walking, is a well-established way to lower risk.",
            "PhysActivity"))

    if a["BMI"] >= 25:
        rules.append(_rule(
            "weight", 5, "Work toward a gradual weight loss",
            f"Your BMI is {a['BMI']:.1f}. Losing even 5 to 7% of body weight lowers diabetes risk, "
            "and small steady changes work better than crash diets.",
            "BMI"))

    if a["Veggies"] == 0:
        rules.append(_rule(
            "veggies", 3, "Add vegetables to at least one meal a day",
            "You said you don't eat vegetables daily. Start with one extra portion at lunch or dinner.",
            "Veggies"))

    if a["Fruits"] == 0:
        rules.append(_rule(
            "fruits", 2, "Add whole fruit to your day",
            "You said you don't eat fruit daily. Whole fruit is a better swap for sugary snacks and drinks than juice.",
            "Fruits"))

    if a["HighBP"] == 1:
        rules.append(_rule(
            "bp", 4, "Keep your blood pressure under control",
            "High blood pressure often goes together with diabetes risk. Take any prescribed medicine, "
            "cut back on salt, and have it rechecked regularly.",
            "HighBP"))

    if a["HighChol"] == 1:
        rules.append(_rule(
            "chol", 4, "Follow up on your cholesterol",
            "High cholesterol is linked with higher diabetes risk. Ask a doctor whether diet changes or medicine are right for you.",
            "HighChol"))

    if a["CholCheck"] == 0:
        rules.append(_rule(
            "cholcheck", 3, "Get a basic health check-up",
            "You haven't had your cholesterol checked in 5 years. A check-up can include blood pressure, cholesterol and blood sugar in one visit.",
            "CholCheck"))

    if a["Smoker"] == 1:
        rules.append(_rule(
            "smoke", 3, "If you still smoke, plan to quit",
            "Smoking raises diabetes and heart risk. Your answer covers lifetime smoking, so ignore this if you have already quit, which is great.",
            "Smoker"))

    if a["HvyAlcoholConsump"] == 1:
        rules.append(_rule(
            "alcohol", 3, "Cut back on alcohol",
            "Heavy drinking is linked with weight gain and higher blood sugar. Fewer drinks per week helps.",
            "HvyAlcoholConsump"))

    if a["MentHlth"] >= 14:
        rules.append(_rule(
            "mental", 3, "Look after your mental health",
            f"You reported {a['MentHlth']} days of poor mental health in the past month. Stress and low mood affect sleep, eating and activity. "
            "Talking to someone you trust or a counsellor is a good first step.",
            "MentHlth"))

    if a["GenHlth"] >= 4 or a["PhysHlth"] >= 14 or a["DiffWalk"] == 1:
        rules.append(_rule(
            "doctor_health", 4, "Talk to a doctor about your overall health",
            "You described your health as fair or poor, or reported many unwell days or trouble walking. "
            "These deserve a proper check-up, whatever your diabetes risk.",
            "GenHlth"))

    if a["NoDocbcCost"] == 1 or a["AnyHealthcare"] == 0:
        rules.append(_rule(
            "access", 3, "Use low-cost screening near you",
            "Cost seems to be a barrier. Puskesmas and Posbindu PTM offer low-cost health and blood sugar checks, "
            "and BPJS Kesehatan may cover a visit.",
            "NoDocbcCost"))

    if a["Stroke"] == 1 or a["HeartDiseaseorAttack"] == 1:
        rules.append(_rule(
            "cardio", 4, "Keep up your heart follow-ups",
            "With a history of stroke or heart disease, regular check-ups matter. Ask your doctor to include blood sugar.",
            "Stroke" if a["Stroke"] == 1 else "HeartDiseaseorAttack"))

    for r in rules:
        feat = r["feature"]
        r["priority"] = r["base"] + 100 * max(impacts.get(feat, 0.0), 0.0)
    rules.sort(key=lambda r: -r["priority"])
    picked = rules[:limit]

    # A blood test is the one step that actually settles the question.
    if level in ("High", "Very high"):
        picked = [_rule(
            "test", 99, "Get a blood sugar test",
            "Your answers resemble a group where many people had prediabetes or diabetes. "
            "A fasting glucose or HbA1c test at a clinic or Puskesmas is quick and gives a real answer.")] + picked[: limit - 1]
    elif level == "Moderate":
        picked = picked[: limit - 1] + [_rule(
            "test", 0, "Consider a blood sugar test at your next check-up",
            "Your result is in the middle range. A routine blood sugar test would show where you stand.")]

    if not picked:
        picked = [_rule(
            "keep_going", 1, "Keep doing what you're doing",
            "Nothing in your answers stands out. Stay active, eat plenty of vegetables, and retake the questionnaire in a few months.")]

    return [{"id": r["id"], "title": r["title"], "reason": r["reason"]} for r in picked]
