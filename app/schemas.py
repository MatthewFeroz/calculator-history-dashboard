import re
from datetime import date, datetime
from enum import Enum
import math

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.calculations import MAX_OPERANDS, validate_inputs

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")
SPECIAL_CHARACTERS = set("!@#$%^&*()_+-=[]{}|;:,.<>?")


class UserCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    confirm_password: str = Field(min_length=8, max_length=72)

    model_config = ConfigDict(extra="forbid")

    @field_validator("first_name", "last_name", "username")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank")
        return cleaned

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        if not USERNAME_PATTERN.fullmatch(value):
            raise ValueError(
                "Username may contain only letters, numbers, dots, dashes, and underscores"
            )
        return value.lower()

    @model_validator(mode="after")
    def validate_passwords(self) -> "UserCreate":
        password = self.password
        if len(password.encode("utf-8")) > 72:
            raise ValueError("Password must be no more than 72 bytes")
        if not any(character.isupper() for character in password):
            raise ValueError("Password must contain an uppercase letter")
        if not any(character.islower() for character in password):
            raise ValueError("Password must contain a lowercase letter")
        if not any(character.isdigit() for character in password):
            raise ValueError("Password must contain a number")
        if not any(character in SPECIAL_CHARACTERS for character in password):
            raise ValueError("Password must contain a special character")
        if password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class UserLogin(BaseModel):
    identifier: str = Field(
        min_length=3,
        max_length=254,
        validation_alias=AliasChoices("identifier", "email", "username"),
    )
    password: str = Field(min_length=8, max_length=72)

    model_config = ConfigDict(extra="forbid")

    @field_validator("identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().lower()


class UserRead(BaseModel):
    id: str
    first_name: str
    last_name: str
    username: str
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RegistrationResponse(BaseModel):
    message: str
    user: UserRead


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserRead


class CalculationType(str, Enum):
    ADDITION = "addition"
    SUBTRACTION = "subtraction"
    MULTIPLICATION = "multiplication"
    DIVISION = "division"
    POWER = "power"
    MODULO = "modulo"
    INTEGER_DIVISION = "integer_division"
    SQUARE_ROOT = "square_root"


class OperationInfo(BaseModel):
    """One catalogue entry, shaped for the browser rather than the database."""

    name: CalculationType
    symbol: str
    label: str
    minimum_operands: int
    maximum_operands: int
    notation: str
    shortcut: str

    model_config = ConfigDict(from_attributes=True)


class CalculationCreate(BaseModel):
    type: CalculationType
    # The floor is one because square root is unary. Each operation's real
    # minimum is enforced per type by the domain validator below.
    inputs: list[float] = Field(min_length=1, max_length=MAX_OPERANDS)

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_calculation(self) -> "CalculationCreate":
        """Defer to the domain so the rules are written down exactly once."""
        validate_inputs(self.type.value, self.inputs)
        return self


class CalculationUpdate(BaseModel):
    # The stored record supplies the operation, so the per-type minimum is
    # checked by Calculation.replace_inputs rather than here.
    inputs: list[float] = Field(min_length=1, max_length=MAX_OPERANDS)

    model_config = ConfigDict(extra="forbid")

    @field_validator("inputs")
    @classmethod
    def validate_finite_inputs(cls, values: list[float]) -> list[float]:
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Every input must be a finite number")
        return values


class CalculationRead(BaseModel):
    id: str
    user_id: str
    type: CalculationType
    inputs: list[float]
    result: float
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CalculationInsights(BaseModel):
    total_calculations: int
    average_result: float | None
    highest_result: float | None
    latest_activity: datetime | None
    operation_counts: dict[CalculationType, int]


class HistoryPeriod(str, Enum):
    WEEK = "7d"
    MONTH = "30d"
    QUARTER = "90d"
    ALL = "all"


class HistorySort(str, Enum):
    NEWEST = "newest"
    OLDEST = "oldest"
    RESULT_ASC = "result_asc"
    RESULT_DESC = "result_desc"


class HistorySummary(BaseModel):
    total_calculations: int
    average_operands: float | None
    average_operand_value: float | None
    average_result: float | None
    highest_result: float | None
    lowest_result: float | None
    latest_activity: datetime | None
    most_used_operation: CalculationType | None


class OperationStat(BaseModel):
    operation: CalculationType
    count: int
    percentage: float


class ActivityPoint(BaseModel):
    date: date
    count: int


class HistoryItem(CalculationRead):
    expression: str


class HistoryReport(BaseModel):
    period: HistoryPeriod
    summary: HistorySummary
    operations: list[OperationStat]
    activity: list[ActivityPoint]
    items: list[HistoryItem]
    page: int
    page_size: int
    total_pages: int
    total_items: int
