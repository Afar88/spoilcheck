"""Official food-safety limits used by the rules engine.

Every number in this module comes from a page that was fetched and read on
2026-12-14. Nothing here is invented: if a source does not state a limit, the
engine does not use one. Design choices that are *ours* (not a source's) are
marked "DESIGN CHOICE" so a reviewer can tell them apart.

Sources
-------
[USDA-DZ]  USDA FSIS, "Danger Zone (40 F - 140 F)"
           https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/danger-zone-40f-140f
           - "Never leave food out of refrigeration over 2 hours. If the
             temperature is above 90 F, food should not be left out more than
             1 hour."
           - "Keep hot food hot - at or above 140 F."
           - "Foods should be reheated thoroughly to an internal temperature of
             165 F or until hot and steaming."
[USDA-EM]  USDA FSIS, "Keeping Food Safe During an Emergency"
           https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/keeping-food-safe-during
           - "The refrigerator will keep food safely cold for about 4 hours if
             it is unopened. A full freezer will hold the temperature for
             approximately 48 hours (24 hours if it is half full) if the door
             remains closed."
           - Save/discard table for food "held above 40 F for over 2 hours":
             meat, poultry, seafood, soups, stews, casseroles, cooked rice,
             pasta, potatoes, cooked vegetables, milk, yoghurt, eggs, cut fruit,
             opened baby formula -> Discard. Bread, tortillas, raw vegetables,
             whole fresh fruit -> Safe.
           - Thawed freezer food: "Still contains ice crystals and feels as cold
             as if refrigerated" -> Refreeze; "Thawed. Held above 40 F for over
             2 hours" -> Discard (meat, poultry, fish, stews, soups).
[WHO-5K]   WHO, "Five keys to safer food" poster (WHO/SDE/PHE/FOS/01.1)
           https://www.who.int/publications/i/item/WHO-SDE-PHE-FOS-01.1
           - "Do not leave cooked food at room temperature for more than 2 hours"
           - "Keep cooked food piping hot (more than 60 C) prior to serving"
           - "Bring foods like soups and stews to boiling to make sure that they
             have reached 70 C" ; "Reheat cooked food thoroughly"
           - Danger zone 5 C - 60 C.
           Manual: https://www.who.int/publications/i/item/9789241594639
[WHO-PIF]  WHO/FAO, "Safe preparation, storage and handling of powdered infant
           formula: guidelines" (2007)
           https://www.who.int/publications/i/item/9789241595414
           - "Discard any feed that has not been consumed within two hours."
           - Prepare with water at no less than 70 C.
[CDC-PIF]  CDC, "Prepare and Store Powdered Infant Formula in an Emergency"
           https://www.cdc.gov/infant-feeding-emergencies-toolkit/php/powdered-infant-formula.html
           - "Use prepared infant formula within 1 hour from start of feeding and
             within 2 hours of preparation."
           - "During power outages ... prepare fresh formula for every feeding."
           - "Throw out any formula that's left over after feeding your baby."
[FSA-CHILL] UK FSA, "How to chill, freeze and defrost food safely"
           https://www.gov.uk/government/publications/how-to-chill-freeze-and-defrost-food-safely/how-to-chill-freeze-and-defrost-food-safely
           - cool cooked food and "place in the fridge within one to two hours"
           - Danger Zone 8 - 63 C.
[FSA-COOK] UK FSA, "Cooking your food"
           https://www.gov.uk/government/publications/cooking-your-food/cooking-your-food
           - reheat until "steaming hot throughout"; "you should only ever
             reheat once"; core 70 C for 2 minutes (or 75 C for 30 s).
[FSA-FACT] UK FSA, "Home food fact checker" (rice section)
           https://www.gov.uk/government/publications/home-food-fact-checker/home-food-fact-checker
           - leftover rice: "chill it as quickly as possible, ideally within one
             hour"; spores of Bacillus cereus "can survive being cooked"; "never
             reheat rice more than once".
[CFS-HK]   Centre for Food Safety Hong Kong, "Heat-stable Toxins from Bacillus
           cereus and Staphylococcus aureus" (Food Safety Focus 193, 2022)
           https://www.cfs.gov.hk/english/multimedia/multimedia_pub/multimedia_pub_fsf_193_01.html
           - toxins formed while these bacteria multiply "cannot be eliminated
             by reheating".
[CDC-STAPH] CDC, "About Staph Food Poisoning"
           https://www.cdc.gov/staph-food-poisoning/about/index.html
           - "Even though cooking can kill Staph, it does not destroy the toxin
             in the food."
"""

from __future__ import annotations

# --- Time out of refrigeration -------------------------------------------------

#: [USDA-DZ] [WHO-5K] Perishable / cooked food at room temperature.
ROOM_TEMP_LIMIT_H: float = 2.0

#: [USDA-DZ] Limit when the air is above 90 F.
HOT_ROOM_LIMIT_H: float = 1.0

#: [USDA-DZ] 90 F expressed in Celsius (32.2 C).
HOT_THRESHOLD_C: float = 32.2

#: [FSA-FACT] Cooked rice should be chilled "ideally within one hour".
RICE_LIMIT_H: float = 1.0

#: [FSA-CHILL] "Eat leftovers within 48 hours" (fridge working).
LEFTOVER_FRIDGE_MAX_H: float = 48.0

#: [FSA-FACT] Cooked rice in the fridge: "consume within 24 hours".
RICE_FRIDGE_MAX_H: float = 24.0

# --- Appliances without power ------------------------------------------------

#: [USDA-EM] Unopened refrigerator keeps food cold for about 4 hours.
FRIDGE_CLOSED_H: float = 4.0

#: [USDA-EM] Full freezer, door closed.
FREEZER_FULL_H: float = 48.0

#: [USDA-EM] Half-full freezer, door closed.
FREEZER_HALF_H: float = 24.0

# --- Infant formula ----------------------------------------------------------

#: [WHO-PIF] [CDC-PIF] Prepared formula: discard if not consumed within 2 h.
FORMULA_PREPARED_LIMIT_H: float = 2.0

#: [CDC-PIF] Use within 1 h from the start of a feed.
FORMULA_FEEDING_LIMIT_H: float = 1.0

#: [WHO-PIF] "Feeds can be stored in the refrigerator for up to 24 hours."
FORMULA_FRIDGE_MAX_H: float = 24.0

# --- Temperatures (for user-facing advice only) -----------------------------

#: [USDA-DZ] Reheat to 165 F.
REHEAT_F: int = 165
#: 165 F in Celsius as stated by USDA FSIS (74 C).
REHEAT_C: int = 74
#: [WHO-5K] Hot holding: above 60 C.
HOT_HOLD_C: int = 60

# --- DESIGN CHOICES (ours, not a source's) ----------------------------------

#: DESIGN CHOICE: for vulnerable eaters (baby, pregnant, elderly, sick) we do
#: not invent a new number. We apply the stricter of the two USDA limits
#: (1 hour) at any air temperature, and we never give a "keep" verdict when a
#: key fact is missing.
VULNERABLE_LIMIT_H: float = HOT_ROOM_LIMIT_H

#: DESIGN CHOICE: when the freezer fill level is unknown we assume half full
#: (the shorter USDA figure), because uncertainty should lean safe.
FREEZER_UNKNOWN_H: float = FREEZER_HALF_H

#: DESIGN CHOICE: when the weather lookup fails we assume it is hotter than
#: 90 F so the 1-hour limit applies. We tell the user we did this.
FALLBACK_ASSUMED_TEMP_C: float = 33.0

SOURCES: dict[str, str] = {
    "USDA-DZ": "https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/danger-zone-40f-140f",
    "USDA-EM": "https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/keeping-food-safe-during",
    "WHO-5K": "https://www.who.int/publications/i/item/WHO-SDE-PHE-FOS-01.1",
    "WHO-PIF": "https://www.who.int/publications/i/item/9789241595414",
    "CDC-PIF": "https://www.cdc.gov/infant-feeding-emergencies-toolkit/php/powdered-infant-formula.html",
    "FSA-CHILL": "https://www.gov.uk/government/publications/how-to-chill-freeze-and-defrost-food-safely/how-to-chill-freeze-and-defrost-food-safely",
    "FSA-COOK": "https://www.gov.uk/government/publications/cooking-your-food/cooking-your-food",
    "FSA-FACT": "https://www.gov.uk/government/publications/home-food-fact-checker/home-food-fact-checker",
    "CFS-HK": "https://www.cfs.gov.hk/english/multimedia/multimedia_pub/multimedia_pub_fsf_193_01.html",
    "CDC-STAPH": "https://www.cdc.gov/staph-food-poisoning/about/index.html",
}
