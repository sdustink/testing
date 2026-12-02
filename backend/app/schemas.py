"""Request bodies. Pydantic rejects anything outside the ranges the model was trained on."""
import re
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

Binary = Annotated[int, Field(ge=0, le=1)]
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupIn(BaseModel):
    fullName: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("fullName")
    @classmethod
    def clean_name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Name can't be empty.")
        return v

    @field_validator("email")
    @classmethod
    def clean_email(cls, v):
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("That doesn't look like an email address.")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v):
        return v.strip().lower()


class Answers(BaseModel):
    """The 21 model inputs, with the same names the questionnaire form already sends."""
    HighBP: Binary
    HighChol: Binary
    CholCheck: Binary
    BMI: Annotated[float, Field(ge=12, le=98)]
    Smoker: Binary
    Stroke: Binary
    HeartDiseaseorAttack: Binary
    PhysActivity: Binary
    Fruits: Binary
    Veggies: Binary
    HvyAlcoholConsump: Binary
    AnyHealthcare: Binary
    NoDocbcCost: Binary
    GenHlth: Annotated[int, Field(ge=1, le=5)]
    MentHlth: Annotated[int, Field(ge=0, le=30)]
    PhysHlth: Annotated[int, Field(ge=0, le=30)]
    DiffWalk: Binary
    Sex: Binary
    Age: Annotated[int, Field(ge=1, le=13)]
    Education: Annotated[int, Field(ge=1, le=6)]
    Income: Annotated[int, Field(ge=1, le=8)]
