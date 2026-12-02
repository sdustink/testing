"""
Human-readable metadata for the 21 model features.

Used to turn raw answers like {"HighBP": 1} into text the user understands,
and to decide which factors can be shown as "what you can change".
"""

YES_NO = {0: "No", 1: "Yes"}

AGE_BANDS = {
    1: "18 to 24", 2: "25 to 29", 3: "30 to 34", 4: "35 to 39", 5: "40 to 44",
    6: "45 to 49", 7: "50 to 54", 8: "55 to 59", 9: "60 to 64", 10: "65 to 69",
    11: "70 to 74", 12: "75 to 79", 13: "80 or older",
}
GEN_HEALTH = {1: "Excellent", 2: "Very good", 3: "Good", 4: "Fair", 5: "Poor"}
EDUCATION = {
    1: "Never attended school, or only kindergarten", 2: "Grades 1 to 8",
    3: "Grades 9 to 11", 4: "Grade 12 or GED", 5: "College 1 to 3 years",
    6: "College 4 or more years",
}
INCOME = {
    1: "Less than $10,000", 2: "$10,000 to $14,999", 3: "$15,000 to $19,999",
    4: "$20,000 to $24,999", 5: "$25,000 to $34,999", 6: "$35,000 to $49,999",
    7: "$50,000 to $74,999", 8: "$75,000 or more",
}

# kind: health | lifestyle | access | demographic
# modifiable: can the person realistically change it?
# showFactor: False = used by the model but never shown as an explanation to the user.
#   - CholCheck, HvyAlcoholConsump: the EDA flags them as artifacts (a check-up finds
#     disease; people quit drinking after being diagnosed), so "heavy drinking lowers
#     your risk" would be a harmful message.
#   - Education, Income: socioeconomic proxies, not actionable and easy to misread.
#   - Sex, AnyHealthcare: weak signal, and AnyHealthcare wording is US-specific.
FEATURES = {
    "HighBP": dict(label="High blood pressure", kind="health", modifiable=True, values=YES_NO),
    "HighChol": dict(label="High cholesterol", kind="health", modifiable=True, values=YES_NO),
    "CholCheck": dict(label="Cholesterol checked in the past 5 years", kind="access", modifiable=True, values=YES_NO, showFactor=False),
    "BMI": dict(label="Body mass index (BMI)", kind="health", modifiable=True, values=None),
    "Smoker": dict(label="Smoked 100+ cigarettes in your life", kind="lifestyle", modifiable=True, values=YES_NO),
    "Stroke": dict(label="History of stroke", kind="health", modifiable=False, values=YES_NO),
    "HeartDiseaseorAttack": dict(label="Heart disease or heart attack", kind="health", modifiable=False, values=YES_NO),
    "PhysActivity": dict(label="Physical activity in the past 30 days", kind="lifestyle", modifiable=True, values=YES_NO),
    "Fruits": dict(label="Eats fruit every day", kind="lifestyle", modifiable=True, values=YES_NO),
    "Veggies": dict(label="Eats vegetables every day", kind="lifestyle", modifiable=True, values=YES_NO),
    "HvyAlcoholConsump": dict(label="Heavy alcohol use", kind="lifestyle", modifiable=True, values=YES_NO, showFactor=False),
    "AnyHealthcare": dict(label="Has health coverage", kind="access", modifiable=True, values=YES_NO, showFactor=False),
    "NoDocbcCost": dict(label="Skipped a doctor visit because of cost", kind="access", modifiable=True, values=YES_NO),
    "GenHlth": dict(label="General health", kind="health", modifiable=True, values=GEN_HEALTH),
    "MentHlth": dict(label="Days of poor mental health (past 30)", kind="health", modifiable=True, values=None),
    "PhysHlth": dict(label="Days of poor physical health (past 30)", kind="health", modifiable=True, values=None),
    "DiffWalk": dict(label="Serious difficulty walking or climbing stairs", kind="health", modifiable=False, values=YES_NO),
    "Sex": dict(label="Sex", kind="demographic", modifiable=False, values={0: "Female", 1: "Male"}, showFactor=False),
    "Age": dict(label="Age group", kind="demographic", modifiable=False, values=AGE_BANDS),
    "Education": dict(label="Education level", kind="demographic", modifiable=False, values=EDUCATION, showFactor=False),
    "Income": dict(label="Household income", kind="demographic", modifiable=False, values=INCOME, showFactor=False),
}


def value_text(feature, value):
    """Readable text for one answer, e.g. ("Age", 3) -> "30 to 34"."""
    if feature == "BMI":
        return f"{float(value):.1f}"
    if feature in ("MentHlth", "PhysHlth"):
        n = int(value)
        return f"{n} day" + ("" if n == 1 else "s")
    return FEATURES[feature]["values"].get(int(value), str(value))


def known_direction(feature, value):
    """
    +1 if this answer is the adverse one, -1 if protective, 0 if there is no firm direction.
    Based on the relative risks and correlations in the EDA. The model sometimes disagrees
    locally (a random forest is noisy for unusual answer combinations); an explanation
    that contradicts the data is not shown to the user.
    """
    v = float(value)
    if feature in ("HighBP", "HighChol", "Smoker", "Stroke", "HeartDiseaseorAttack", "DiffWalk", "NoDocbcCost"):
        return 1 if v == 1 else -1
    if feature in ("PhysActivity", "Fruits", "Veggies"):
        return -1 if v == 1 else 1
    if feature == "BMI":
        return 1 if v >= 25 else (-1 if 18.5 <= v < 25 else 0)
    if feature == "GenHlth":
        return 1 if v >= 4 else (-1 if v <= 2 else 0)
    if feature in ("PhysHlth", "MentHlth"):
        return 1 if v >= 1 else -1      # any unwell days is the adverse direction
    if feature == "Age":
        return 1 if v >= 8 else (-1 if v <= 4 else 0)
    return 0
