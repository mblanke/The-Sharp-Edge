from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.amount import Amount
from app.schemas.diner import ConstraintIssueOut
from app.schemas.equipment import CeilingOut, EquipmentNeed

ALLOWED_UNITS = {"g", "ml", "cup", "tbsp", "tsp", "lb", "oz", ""}


class Ingredient(BaseModel):
    model_config = ConfigDict(extra="allow")  # section, note ride along

    amount: Amount = 0  # 0 = to taste → em dash, never scales
    unit: str = ""
    name: str
    note: str | None = None
    section: str | None = None


class Step(BaseModel):
    model_config = ConfigDict(extra="allow")

    text: str
    timer_seconds: int | None = None


class PageRef(BaseModel):
    """Notebook page mapping — feeds the cards.pdf glue-in index (§10)."""

    model_config = ConfigDict(from_attributes=True)

    page_number: int = Field(ge=1)
    section: str | None = None


class RecipeCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    category: str
    meta: str | None = None
    base_yield: int
    yield_word: str
    gf: bool
    noscale: bool
    #: Drafted from the copyrighted corpus — excluded from public-tier exports.
    private: bool = False
    status: str
    tags: list[str] = []
    #: Cover photo on the uploads volume; null until one is set.
    cover_url: str | None = None
    #: How many measured ingredients the pantry lacks, and which — only on a
    #: `?rank=pantry` list (services/pantry.py); null otherwise.
    missing: int | None = None
    missing_names: list[str] | None = None
    #: How many of this recipe's equipment needs the kitchen lacks — only on a
    #: `?rank=pantry` list (services/equipment.py); null otherwise.
    missing_equipment: int | None = None
    #: Whether the diners named by `?diners=` can eat this, and why not
    #: (services/constraints.py); null when no diners were named, and on a
    #: reference card, which is not a meal.
    verdict: Literal["ok", "warn", "swap", "fail"] | None = None
    issues: list[ConstraintIssueOut] | None = None
    #: Hidden-gluten lines the audit flags in the current version — only on a
    #: `?status=draft` list, so the review queue shows them before a draft is opened.
    gf_risks: int | None = None


class StepPhotoOut(BaseModel):
    """A photo on one step of a version; `step_index` is 0-based into `steps`."""

    model_config = ConfigDict(from_attributes=True)

    step_index: int
    url: str
    thumb_url: str


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: int
    label: str | None = None
    ingredients: list[Ingredient]
    steps: list[Step]
    notes: list[str]
    is_current: bool
    created_at: datetime
    #: What this version needs from the batterie (services/equipment.py).
    equipment: list[EquipmentNeed] = []
    #: Step photos belong to the version they were taken on (a new version starts
    #: with none), so they travel on the version payload, not the recipe.
    step_photos: list[StepPhotoOut] = []


class RecipeFull(RecipeCard):
    source: str | None = None
    cover_thumb_url: str | None = None
    pages: list[PageRef] = []
    current_version: VersionOut


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: int
    label: str | None = None
    is_current: bool
    created_at: datetime


class RecipeCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    title: str
    category: str
    meta: str | None = None
    base_yield: int = Field(ge=1)
    yield_word: str = "servings"
    gf: bool = False
    noscale: bool = False
    source: str | None = None
    private: bool = False
    status: str = "active"
    label: str | None = None
    ingredients: list[Ingredient] = []
    steps: list[Step] = []
    notes: list[str] = []
    equipment: list[EquipmentNeed] = []
    tags: list[str] = []
    pages: list[PageRef] = []


class RecipeUpdate(BaseModel):
    """PUT — appends a new version; recipe fields update in place. Slug never changes."""

    title: str | None = None
    category: str | None = None
    meta: str | None = None
    base_yield: int | None = Field(default=None, ge=1)
    yield_word: str | None = None
    gf: bool | None = None
    noscale: bool | None = None
    source: str | None = None
    status: str | None = None
    label: str | None = None
    ingredients: list[Ingredient]
    steps: list[Step]
    notes: list[str] = []
    #: None = leave unchanged, like `gf` and `tags` above. It defaulted to `[]`, which
    #: meant a client that has never heard of the field — and neither client decodes it
    #: today — replaced the needs with nothing on every edit. Those needs are the only
    #: input `cross_contamination` has, so the data behind the celiac shared-gear
    #: warning quietly erased itself the first time anyone corrected a typo (§1).
    #: An explicit `[]` still clears it: omitting is "leave it alone", sending is
    #: "this is the list now".
    equipment: list[EquipmentNeed] | None = None
    tags: list[str] | None = None  # None = leave unchanged
    pages: list[PageRef] | None = None  # None = leave unchanged


class CookSessionCreate(BaseModel):
    started_at: datetime | None = None  # None = finished_at (untimed log)
    scaled_yield: int = Field(ge=1)
    notes: str | None = Field(default=None, max_length=500)


class CookSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    started_at: datetime
    finished_at: datetime
    scaled_yield: int
    notes: str | None = None
    #: A photo of the finished dish; null until one is attached.
    photo_url: str | None = None
    photo_thumb_url: str | None = None
    #: The version number that was cooked; null for sessions logged before the
    #: stamp existed, or whose version is gone.
    version: int | None = None
    #: The version this cook's notes became, once promoted; null until then.
    promoted_version: int | None = None


class ScaleRequest(BaseModel):
    target_yield: int = Field(ge=1)


class ScaledIngredient(Ingredient):
    scaled_amount: float
    display: str
    #: The scaled amount as a weight (services/density.py) — "everything in grams".
    #: Null when the table knows neither a density nor a piece weight for the name.
    grams: float | None = None
    grams_display: str | None = None


class ScaleResponse(BaseModel):
    slug: str
    base_yield: int
    target_yield: int
    yield_word: str
    ingredients: list[ScaledIngredient]
    #: How far this recipe scales before it outgrows the largest vessel in the
    #: batterie; null when the kitchen has no equipment with a capacity. Advisory:
    #: the server does not clamp — the clients clamp their steppers.
    ceiling: CeilingOut | None = None


class FormulaRow(BaseModel):
    name: str
    grams: float | None = None
    #: Of the flour weight; null when this row's weight cannot be known.
    percent: float | None = None


class Formula(BaseModel):
    flour_g: float
    hydration: float
    rows: list[FormulaRow]


class FormulaOut(BaseModel):
    """`formula` is null when the recipe is not one — no flour, or a flour whose
    weight cannot be known — so a client hides the view rather than explains it."""

    formula: Formula | None = None


class Pan(BaseModel):
    """A tin: round (`diameter_cm`), square (`side_cm`) or rectangle (`width_cm`,
    `length_cm`). The shape is checked by services/density.pan_area_cm2."""

    shape: str = Field(max_length=20)
    diameter_cm: float | None = Field(default=None, gt=0, le=500)
    side_cm: float | None = Field(default=None, gt=0, le=500)
    width_cm: float | None = Field(default=None, gt=0, le=500)
    length_cm: float | None = Field(default=None, gt=0, le=500)


class PanScaleRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_pan: Pan = Field(alias="from")
    to_pan: Pan = Field(alias="to")


class PanScaledIngredient(Ingredient):
    """`amount` is already the base amount × the pan factor."""

    display: str


class PanScaleResponse(BaseModel):
    factor: float
    ingredients: list[PanScaledIngredient]
