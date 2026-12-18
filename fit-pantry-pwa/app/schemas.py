from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

CategoryType = Literal[
    "Warzywa i owoce",
    "Mięso i ryby",
    "Nabiał",
    "Pieczywo",
    "Produkty suche",
    "Tłuszcze i dodatki",
    "Inne",
]

MacroRoleType = Literal[
    "protein",
    "dairy_protein",
    "carb",
    "fat",
    "veggie",
    "fruit",
    "mixed",
    "seasoning",
]

MealSlotType = Literal["Śniadanie", "Obiad", "Kolacja", "Przekąska", "Inne"]


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="Inne")
    kcal_per_100g: float = Field(..., ge=0, le=1000)
    protein_per_100g: float = Field(..., ge=0, le=100)
    fat_per_100g: float = Field(..., ge=0, le=100)
    carbs_per_100g: float = Field(..., ge=0, le=100)
    macro_role: str = Field(default="mixed")
    unit_name: Optional[str] = None
    unit_grams: Optional[float] = Field(default=None, gt=0)
    ean: Optional[str] = None
    source: str = Field(default="custom")


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    category: Optional[str] = None
    kcal_per_100g: Optional[float] = Field(default=None, ge=0, le=1000)
    protein_per_100g: Optional[float] = Field(default=None, ge=0, le=100)
    fat_per_100g: Optional[float] = Field(default=None, ge=0, le=100)
    carbs_per_100g: Optional[float] = Field(default=None, ge=0, le=100)
    macro_role: Optional[str] = None
    unit_name: Optional[str] = None
    unit_grams: Optional[float] = Field(default=None, gt=0)
    ean: Optional[str] = None


class RecipeIngredientIn(BaseModel):
    product_id: int
    grams: float = Field(..., gt=0)


class RecipeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    notes: str = Field(default="")
    base_servings: float = Field(default=1.0, gt=0)
    ingredients: list[RecipeIngredientIn] = Field(..., min_length=1)


class RecipeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    notes: Optional[str] = None
    base_servings: Optional[float] = Field(default=None, gt=0)
    ingredients: Optional[list[RecipeIngredientIn]] = None


class CustomPlateItemIn(BaseModel):
    product_id: Optional[int] = None
    name: str
    grams: float = Field(..., gt=0)
    kcal: Optional[float] = None
    protein: Optional[float] = None
    fat: Optional[float] = None
    carbs: Optional[float] = None


class MealLogCreate(BaseModel):
    log_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    meal_slot: str = Field(default="Obiad")
    entry_type: Literal["product", "recipe", "custom_plate"]
    product_id: Optional[int] = None
    recipe_id: Optional[int] = None
    custom_name: Optional[str] = None
    grams: Optional[float] = Field(default=None, gt=0)
    cook_servings: float = Field(default=1.0, ge=0, le=20)
    eat_servings: float = Field(default=1.0, gt=0, le=20)
    deduct_from_pantry: bool = Field(default=True)
    items: Optional[list[CustomPlateItemIn]] = None


class CopyMealsRequest(BaseModel):
    source_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    target_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    meal_log_id: Optional[int] = None
    deduct_from_pantry: bool = Field(default=False)


class SupplementCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    dose: str = Field(default="")


class SupplementToggle(BaseModel):
    log_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    taken: bool


class PantryUpsert(BaseModel):
    product_id: int
    quantity_grams: float = Field(default=0, ge=0)
    always_in_stock: bool = Field(default=False)
    use_soon: bool = Field(default=False)


class PantryAdjust(BaseModel):
    delta_grams: Optional[float] = None
    quantity_grams: Optional[float] = Field(default=None, ge=0)
    always_in_stock: Optional[bool] = None
    use_soon: Optional[bool] = None


class ShoppingGenerateRequest(BaseModel):
    date_from: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    date_to: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    subtract_pantry: bool = Field(default=True)
    replace_existing: bool = Field(default=False)


class ShoppingItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="Inne")
    product_id: Optional[int] = None
    quantity_grams: Optional[float] = Field(default=None, gt=0)
    quantity_label: Optional[str] = None


class ShoppingItemUpdate(BaseModel):
    is_checked: Optional[bool] = None
    quantity_label: Optional[str] = None
    quantity_grams: Optional[float] = None


class SuggestionsRequest(BaseModel):
    mode: Literal["remaining_today", "single_meal"] = "remaining_today"
    log_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    target_kcal: Optional[float] = Field(default=None, ge=100, le=3000)
    min_protein: Optional[float] = Field(default=None, ge=0, le=250)
    target_protein: Optional[float] = Field(default=None, ge=0, le=250)
    target_fat: Optional[float] = Field(default=None, ge=0, le=180)
    target_carbs: Optional[float] = Field(default=None, ge=0, le=450)


class WorkoutExerciseIn(BaseModel):
    exercise_name: str = Field(..., min_length=1, max_length=120)
    set_number: int = Field(..., ge=1)
    reps: int = Field(..., ge=1)
    weight_kg: float = Field(default=0, ge=0)


class WorkoutCreate(BaseModel):
    workout_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    activity_type: Literal["gym", "swim", "climb", "custom"]
    custom_type_name: str = Field(default="")
    duration_min: Optional[int] = Field(default=None, ge=1)
    distance_m: Optional[int] = Field(default=None, ge=1)
    difficulty: str = Field(default="")
    notes: str = Field(default="")
    exercises: list[WorkoutExerciseIn] = Field(default_factory=list)


class WeightCreate(BaseModel):
    log_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    weight_kg: float = Field(..., ge=20, le=350)
    notes: str = Field(default="")


class SettingsUpdate(BaseModel):
    target_kcal: Optional[float] = Field(default=None, ge=800, le=8000)
    target_protein: Optional[float] = Field(default=None, ge=20, le=500)
    target_fat: Optional[float] = Field(default=None, ge=10, le=300)
    target_carbs: Optional[float] = Field(default=None, ge=0, le=1000)
    weekly_workout_goal: Optional[int] = Field(default=None, ge=1, le=14)
    ai_api_key: Optional[str] = None
    ai_model: Optional[str] = None


class PinSetupRequest(BaseModel):
    enabled: bool
    pin: Optional[str] = Field(default=None, pattern=r"^\d{4}$")


class PinVerifyRequest(BaseModel):
    pin: str = Field(..., pattern=r"^\d{4}$")
