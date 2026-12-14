"""Food catalogue: maps everyday (and West African, South Asian, Latin American)
food names onto the rule classes the engine understands.

Each rule class ("kind") is tied to a line of official guidance in
``guidance.py``. Unknown foods are mapped to the closest kind and flagged
``uncertain`` so the reply says so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Rule classes ---------------------------------------------------------------
RICE = "rice"  # cooked rice dishes: B. cereus risk, 1 h chill target (FSA-FACT)
STEW_SOUP = "stew_soup"  # soups, stews, sauces: USDA-EM "soups, stews" discard >2 h
COOKED_DISH = "cooked_dish"  # beans, pap, moi moi, pasta, potatoes, cooked veg
SWALLOW = "swallow"  # fufu, amala, eba ... cooked starch eaten as-is
COOKED_MEAT_FISH = "cooked_meat_fish"
RAW_MEAT_FISH = "raw_meat_fish"
EGG_COOKED = "egg_cooked"
EGG_RAW = "egg_raw"
DAIRY = "dairy"  # fresh / opened milk, yoghurt, soft cheese
SHELF_MILK = "shelf_milk"  # powdered, unopened tinned / UHT milk
DRINK_PERISHABLE = "drink_perishable"  # zobo, kunu, home-made juice
CUT_FRUIT = "cut_fruit"
WHOLE_PRODUCE = "whole_produce"  # whole fruit, raw veg (USDA-EM: safe)
DRY_SHELF = "dry_shelf"  # bread, tortillas, dry garri, flour (USDA-EM: bread safe)
INFANT_FORMULA = "infant_formula"  # made-up feed
FORMULA_POWDER = "formula_powder"  # dry powder in the tin

#: Kinds that do not need refrigeration at all.
SHELF_STABLE_KINDS = {SHELF_MILK, WHOLE_PRODUCE, DRY_SHELF, FORMULA_POWDER}

#: Kinds where bringing back to a rolling boil is the natural reheat.
REBOIL_KINDS = {STEW_SOUP, COOKED_DISH}


@dataclass(frozen=True)
class FoodSpec:
    key: str
    label: str
    kind: str
    aliases: tuple[str, ...] = field(default_factory=tuple)


_CATALOGUE: list[FoodSpec] = [
    # Rice dishes
    FoodSpec("rice", "Cooked rice", RICE, ("white rice", "boiled rice", "rice", "ofada rice", "ofada")),
    FoodSpec("jollof", "Jollof rice", RICE, ("jollof rice", "jollof")),
    FoodSpec("fried_rice", "Fried rice", RICE, ("fried rice",)),
    FoodSpec("coconut_rice", "Coconut rice", RICE, ("coconut rice",)),
    FoodSpec("biryani", "Biryani", RICE, ("biryani", "biriyani", "pulao", "pilau", "pilaf")),
    FoodSpec("waakye", "Waakye", RICE, ("waakye",)),
    # Stews and soups
    FoodSpec("tomato_stew", "Tomato stew", STEW_SOUP, ("tomato stew", "red stew", "obe ata", "stew")),
    FoodSpec("egusi", "Egusi soup", STEW_SOUP, ("egusi soup", "egusi")),
    FoodSpec("okra", "Okra soup", STEW_SOUP, ("okra soup", "okro soup", "okra", "okro")),
    FoodSpec("ogbono", "Ogbono soup", STEW_SOUP, ("ogbono soup", "ogbono", "draw soup")),
    FoodSpec("pepper_soup", "Pepper soup", STEW_SOUP, ("pepper soup", "peppersoup")),
    FoodSpec("efo", "Efo riro / vegetable soup", STEW_SOUP, ("efo riro", "efo", "vegetable soup", "edikang ikong", "afang", "banga soup", "banga", "oha soup", "bitterleaf soup", "nsala")),
    FoodSpec("soup", "Soup", STEW_SOUP, ("soup", "broth", "light soup", "groundnut soup", "palm nut soup")),
    FoodSpec("curry", "Curry", STEW_SOUP, ("curry", "chicken curry", "goat curry")),
    FoodSpec("dal", "Dal", STEW_SOUP, ("dal", "daal", "dhal", "lentil soup", "lentils")),
    FoodSpec("sauce", "Sauce / gravy", STEW_SOUP, ("gravy", "sauce", "ayamase", "ofada sauce", "shito")),
    # Other cooked dishes
    FoodSpec("beans", "Cooked beans", COOKED_DISH, ("beans porridge", "beans", "ewa agoyin", "red red", "frijoles", "chana", "rajma")),
    FoodSpec("ogi", "Ogi / pap", COOKED_DISH, ("ogi", "pap", "akamu", "koko", "porridge", "oatmeal")),
    FoodSpec("moi_moi", "Moi moi", COOKED_DISH, ("moi moi", "moimoi", "moin moin", "moin-moin")),
    FoodSpec("akara", "Akara", COOKED_DISH, ("akara", "kosai", "bean cakes", "bean fritters")),
    FoodSpec("yam_porridge", "Yam porridge", COOKED_DISH, ("yam porridge", "asaro", "boiled yam", "fried yam", "yam")),
    FoodSpec("plantain_cooked", "Cooked plantain", COOKED_DISH, ("dodo", "fried plantain", "boiled plantain")),
    FoodSpec("pasta", "Pasta / noodles", COOKED_DISH, ("spaghetti", "pasta", "noodles", "indomie", "macaroni")),
    FoodSpec("potatoes", "Cooked potatoes", COOKED_DISH, ("potatoes", "potato", "chips", "fries")),
    FoodSpec("cooked_veg", "Cooked vegetables", COOKED_DISH, ("cooked vegetables", "cooked veg", "sukuma", "sabzi")),
    # Swallows
    FoodSpec("fufu", "Fufu", SWALLOW, ("fufu", "foofoo", "akpu")),
    FoodSpec("amala", "Amala", SWALLOW, ("amala",)),
    FoodSpec("eba", "Eba", SWALLOW, ("eba",)),
    FoodSpec("pounded_yam", "Pounded yam", SWALLOW, ("pounded yam", "iyan", "semo", "semovita", "tuwo", "ugali", "banku", "kenkey", "nshima", "wheat swallow")),
    # Meat, fish, eggs
    FoodSpec("cooked_meat", "Cooked meat", COOKED_MEAT_FISH, ("fried meat", "cooked meat", "boiled meat", "suya", "beef", "goat meat", "meat", "ponmo", "kpomo", "assorted meat", "shaki")),
    FoodSpec("cooked_chicken", "Cooked chicken", COOKED_MEAT_FISH, ("fried chicken", "cooked chicken", "grilled chicken", "roast chicken", "chicken")),
    FoodSpec("cooked_fish", "Cooked fish", COOKED_MEAT_FISH, ("fried fish", "cooked fish", "grilled fish", "fish")),
    FoodSpec("raw_chicken", "Raw chicken", RAW_MEAT_FISH, ("raw chicken", "frozen chicken", "chicken wings", "turkey wings", "raw turkey", "frozen turkey")),
    FoodSpec("raw_meat", "Raw meat", RAW_MEAT_FISH, ("raw meat", "frozen meat", "raw beef", "minced meat", "mince", "raw goat meat")),
    FoodSpec("raw_fish", "Raw fish", RAW_MEAT_FISH, ("raw fish", "frozen fish", "titus", "mackerel", "prawns", "shrimp", "crayfish fresh")),
    FoodSpec("egg_cooked", "Cooked eggs", EGG_COOKED, ("boiled eggs", "boiled egg", "fried egg", "fried eggs", "omelette", "scrambled eggs", "egg sauce")),
    FoodSpec("egg_raw", "Raw eggs", EGG_RAW, ("raw eggs", "raw egg", "eggs", "egg", "crate of eggs")),
    # Dairy and drinks
    FoodSpec("milk", "Fresh / opened milk", DAIRY, ("fresh milk", "milk", "fura", "nono", "soy milk", "cream")),
    FoodSpec("yoghurt", "Yoghurt", DAIRY, ("yoghurt", "yogurt", "lassi", "curd", "soft cheese", "wara", "cheese")),
    FoodSpec("shelf_milk", "Powdered / unopened tinned milk", SHELF_MILK, ("powdered milk", "milk powder", "unopened milk", "tin milk", "evaporated milk unopened", "uht milk")),
    FoodSpec("zobo", "Zobo", DRINK_PERISHABLE, ("zobo", "sobolo", "bissap", "hibiscus drink")),
    FoodSpec("kunu", "Kunu", DRINK_PERISHABLE, ("kunu", "kunun aya", "tiger nut drink", "tigernut milk", "fresh juice", "smoothie", "agua fresca")),
    # Fruit, veg, dry goods
    FoodSpec("cut_fruit", "Cut fruit", CUT_FRUIT, ("cut fruit", "fruit salad", "sliced watermelon", "cut pineapple", "sliced pawpaw", "sliced mango", "cut watermelon", "peeled orange", "sliced fruit")),
    FoodSpec("whole_produce", "Whole fruit / raw vegetables", WHOLE_PRODUCE, ("whole fruit", "fruits", "fruit", "bananas", "banana", "oranges", "mangoes", "tomatoes", "peppers", "onions", "vegetables", "veggies", "raw plantain", "plantain", "yam tuber", "cucumber", "carrots", "pawpaw", "watermelon", "pineapple")),
    FoodSpec("garri_dry", "Garri (dry)", DRY_SHELF, ("garri", "gari", "dry garri", "cassava flakes")),
    FoodSpec("bread", "Bread", DRY_SHELF, ("bread", "agege bread", "loaf", "rolls", "buns")),
    FoodSpec("tortillas", "Tortillas / flatbread", DRY_SHELF, ("tortillas", "tortilla", "chapati", "chapatis", "roti", "naan", "pita")),
    FoodSpec("dry_goods", "Dry goods", DRY_SHELF, ("flour", "uncooked rice", "dry beans", "oats", "cereal", "biscuits", "crackers", "groundnuts", "peanuts", "chin chin", "plantain chips")),
    # Infant formula
    FoodSpec("infant_formula", "Prepared infant formula", INFANT_FORMULA, ("baby formula", "infant formula", "formula", "baby's bottle", "baby bottle", "feeding bottle", "bottle of formula", "baby milk")),
    FoodSpec("formula_powder", "Formula powder (dry)", FORMULA_POWDER, ("formula powder", "powdered formula", "tin of formula", "unopened formula")),
]

CATALOGUE: dict[str, FoodSpec] = {spec.key: spec for spec in _CATALOGUE}

# alias -> key, longest alias first so "fried rice" wins over "rice".
_ALIASES: list[tuple[str, str]] = sorted(
    ((alias, spec.key) for spec in _CATALOGUE for alias in spec.aliases),
    key=lambda pair: len(pair[0]),
    reverse=True,
)

# Keyword hints for foods we have never heard of.
_FALLBACK_HINTS: list[tuple[tuple[str, ...], str]] = [
    (("rice", "risotto", "paella"), "rice"),
    (("soup", "stew", "sauce", "curry", "gravy", "chowder"), "soup"),
    (("chicken", "turkey", "duck"), "cooked_chicken"),
    (("meat", "beef", "pork", "lamb", "goat", "mutton", "sausage"), "cooked_meat"),
    (("fish", "prawn", "shrimp", "crab", "snail", "periwinkle"), "cooked_fish"),
    (("milk", "cream", "cheese", "custard"), "milk"),
    (("juice", "drink", "smoothie"), "kunu"),
    (("salad", "fruit"), "cut_fruit"),
    (("bread", "cake", "biscuit"), "bread"),
    (("beans", "lentil", "pea"), "beans"),
]

#: Default for a food we cannot place at all: treat it like a cooked,
#: perishable dish (the 2 h / 1 h rule applies) and say we are unsure.
UNKNOWN_DEFAULT_KEY = "cooked_dish_unknown"
CATALOGUE[UNKNOWN_DEFAULT_KEY] = FoodSpec(UNKNOWN_DEFAULT_KEY, "Unknown cooked dish", COOKED_DISH, ())


def spec_for(key: str) -> FoodSpec:
    return CATALOGUE.get(key, CATALOGUE[UNKNOWN_DEFAULT_KEY])


def kind_of(key: str) -> str:
    return spec_for(key).kind


def find_foods(text: str) -> list[tuple[int, int, str, str]]:
    """Return non-overlapping (start, end, alias, key) matches in reading order."""
    lowered = text.lower()
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, int, str, str]] = []
    for alias, key in _ALIASES:
        for match in re.finditer(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", lowered):
            start, end = match.span()
            if any(start < e and end > s for s, e in taken):
                continue
            taken.append((start, end))
            found.append((start, end, alias, key))
    found.sort(key=lambda m: m[0])
    return found


def closest_key(name: str) -> tuple[str, bool]:
    """Map a food name to a catalogue key. Returns (key, uncertain)."""
    matches = find_foods(name)
    if matches:
        # English puts the dish last ("chicken stew", "egg fried rice").
        return matches[-1][3], False
    lowered = name.lower()
    for words, key in _FALLBACK_HINTS:
        if any(w in lowered for w in words):
            return key, True
    return UNKNOWN_DEFAULT_KEY, True
