"""Typed data models shared by the parser, rules engine and agent."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Storage(str, Enum):
    ROOM = "room"  # counter, table, cold stove, cupboard
    FRIDGE = "fridge"
    FREEZER = "freezer"
    HOT = "hot"  # still on the fire / kept bubbling above 60 C
    UNKNOWN = "unknown"


class FoodState(str, Enum):
    COOKED = "cooked"
    RAW = "raw"
    FROZEN = "frozen"
    DRY = "dry"
    PREPARED = "prepared"  # e.g. made-up infant formula
    UNKNOWN = "unknown"


class FreezerFill(str, Enum):
    FULL = "full"
    HALF = "half"
    UNKNOWN = "unknown"


class Verdict(str, Enum):
    EAT_NOW = "EAT NOW"
    RE_BOIL = "RE-BOIL"
    KEEP = "KEEP"
    THROW_AWAY = "THROW AWAY"
    CHECK_FIRST = "CHECK FIRST"  # a key fact is missing; we ask before deciding


class FoodItem(BaseModel):
    name: str
    category: str = "unknown"
    state: FoodState = FoodState.UNKNOWN
    storage: Storage = Storage.UNKNOWN
    since: datetime | None = None  # when it was cooked / prepared / left out
    since_text: str | None = None  # the user's own words for that time
    since_assumed: bool = False  # True when we turned "this morning" into a clock time
    uncertain_category: bool = False
    freezer_fill: FreezerFill = FreezerFill.UNKNOWN
    fridge_opened: bool | None = None
    ice_crystals: bool | None = None
    feeding_started: bool | None = None  # infant formula only
    never_refrigerated: bool | None = None  # e.g. eggs kept on the shelf


class Situation(BaseModel):
    items: list[FoodItem] = Field(default_factory=list)
    location: str | None = None
    outage_start: datetime | None = None
    outage_text: str | None = None
    outage_assumed: bool = False
    has_backup_power: bool | None = None  # generator / inverter / solar running the fridge
    vulnerable: list[str] = Field(default_factory=list)
    power_back: bool = False
    reset: bool = False

    @property
    def is_vulnerable(self) -> bool:
        return bool(self.vulnerable)


class ItemVerdict(BaseModel):
    item: str
    item_index: int | None = None
    category: str
    verdict: Verdict
    deadline: datetime | None = None
    reason: str
    sources: list[str] = Field(default_factory=list)
    uncertain: bool = False
    question: str | None = None
    question_field: str | None = None  # "storage" | "since" | "outage" | "ice_crystals"
    assumptions: list[str] = Field(default_factory=list)


class Assessment(BaseModel):
    verdicts: list[ItemVerdict] = Field(default_factory=list)
    plan: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    now: datetime
    location_label: str | None = None
    temp_c: float | None = None
    temp_assumed: bool = False
