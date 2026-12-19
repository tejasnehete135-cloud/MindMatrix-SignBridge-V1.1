from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
)

Language = Literal["en", "hi", "mr"]
Handedness = Literal["Left", "Right"]
FeatureValue = StrictFloat | StrictInt


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AppInfoResponse(BaseModel):
    name: str
    origin: str
    platform: str


class HealthData(BaseModel):
    status: str
    database: str
    migrationVersion: int


class HealthResponse(BaseModel):
    ok: bool
    data: HealthData


class RegisterRequest(StrictRequest):
    name: Annotated[StrictStr, Field(min_length=1, max_length=60)]
    email: Annotated[StrictStr, Field(min_length=3, max_length=254)]
    password: Annotated[StrictStr, Field(min_length=8, max_length=128)]


class LoginRequest(StrictRequest):
    email: Annotated[StrictStr, Field(min_length=3, max_length=254)]
    password: Annotated[StrictStr, Field(min_length=1, max_length=128)]


class SaveProfileRequest(StrictRequest):
    communicationNeeds: list[Literal["hearing", "speech"]] | None = None
    communicationNotes: Annotated[StrictStr, Field(max_length=500)] | None = None
    preferredLanguages: list[Language] | None = None
    onboardingStep: (
        Literal["disability", "language", "dashboard", "complete"] | None
    ) = None


class DeleteDataRequest(StrictRequest):
    confirm: StrictBool
    password: Annotated[StrictStr, Field(max_length=128)] | None = None


class SettingsRequest(StrictRequest):
    values: dict[str, Any]


class SentenceOptions(StrictRequest):
    language: Language | None = None
    useLlm: StrictBool | None = None


class BuildSentenceRequest(StrictRequest):
    words: list[Annotated[StrictStr, Field(max_length=40)]] = Field(max_length=30)
    options: SentenceOptions | None = None


class PhraseRequest(StrictRequest):
    text: Annotated[StrictStr, Field(min_length=1, max_length=100)]
    language: Language


class SpeakRequest(StrictRequest):
    text: Annotated[StrictStr, Field(min_length=1, max_length=300)]
    language: Language
    rate: Annotated[float, Field(ge=0.5, le=2.0)]


class OpenExternalRequest(StrictRequest):
    url: Annotated[StrictStr, Field(min_length=8, max_length=2048)]


class LandmarkRequest(StrictRequest):
    landmarks: list[FeatureValue] = Field(min_length=63, max_length=63)
    handedness: Handedness


class SpelledWordRequest(StrictRequest):
    word: Annotated[StrictStr, Field(min_length=1, max_length=32, pattern=r"^[A-Za-z]+$")]
    language: Language


class PreferencesRequest(StrictRequest):
    values: dict[str, Any]


class HistoryRequest(StrictRequest):
    recognized_signs: list[Annotated[StrictStr, Field(min_length=1, max_length=40)]] = (
        Field(max_length=100)
    )
    compiled_sentence: Annotated[StrictStr, Field(max_length=1000)]
    started_at: Annotated[StrictStr, Field(min_length=1, max_length=64)]
    ended_at: Annotated[StrictStr, Field(min_length=1, max_length=64)]


class PracticeAttemptRequest(StrictRequest):
    prompt_label: Annotated[StrictStr, Field(min_length=1, max_length=40)]
    recognized_label: Annotated[StrictStr, Field(max_length=40)] | None = None
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None


class FeedbackRequest(StrictRequest):
    note: Annotated[StrictStr, Field(min_length=1, max_length=1000)]


class DatasetCreateRequest(StrictRequest):
    identifier: Annotated[StrictStr, Field(min_length=1, max_length=64)]
    name: Annotated[StrictStr, Field(min_length=1, max_length=120)]
    description: Annotated[StrictStr, Field(max_length=1000)] = ""


class DatasetUpdateRequest(StrictRequest):
    name: Annotated[StrictStr, Field(min_length=1, max_length=120)] | None = None
    description: Annotated[StrictStr, Field(max_length=1000)] | None = None
    status: Literal["draft", "active", "archived"] | None = None


class CategoryCreateRequest(StrictRequest):
    identifier: Annotated[StrictStr, Field(min_length=1, max_length=64)]
    label: Annotated[StrictStr, Field(min_length=1, max_length=40)]
    description: Annotated[StrictStr, Field(max_length=1000)] = ""


class CategoryUpdateRequest(StrictRequest):
    label: Annotated[StrictStr, Field(min_length=1, max_length=40)] | None = None
    description: Annotated[StrictStr, Field(max_length=1000)] | None = None
    status: Literal["active", "archived"] | None = None


class CollectionStartRequest(StrictRequest):
    category_id: StrictInt = Field(ge=1)


class DatasetSampleRequest(StrictRequest):
    category_id: StrictInt = Field(ge=1)
    handedness: Handedness
    features: list[FeatureValue] = Field(min_length=63, max_length=63)


class SampleReviewRequest(StrictRequest):
    action: Literal["approved", "rejected", "reassigned"]
    category_id: StrictInt | None = Field(default=None, ge=1)
    note: Annotated[StrictStr, Field(max_length=500)] = ""


class DatasetExportRequest(StrictRequest):
    train_ratio: StrictInt = Field(ge=0, le=100)
    validation_ratio: StrictInt = Field(ge=0, le=100)
    test_ratio: StrictInt = Field(ge=0, le=100)
    seed: StrictInt = Field(ge=0)


class ActiveModelRequest(StrictRequest):
    model_version_id: StrictInt = Field(ge=1)


class RecorderStartRequest(StrictRequest):
    label: Annotated[StrictStr, Field(min_length=1, max_length=40)]
    person_id: Annotated[StrictStr, Field(max_length=20)] | None = None


class ErrorResponse(BaseModel):
    ok: Literal[False] = False
    error: dict[str, str]


class SuccessResponse(BaseModel):
    ok: Literal[True] = True
    data: dict[str, Any]
