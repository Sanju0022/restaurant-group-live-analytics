"""
Config for the LEAN 12-month Dubai restaurant dataset.
6 tables, ~85k rows total. Built for a data visualization & analytics course.
"""
from datetime import date, timedelta

SEED = 42

# ---------------------------------------------------------------- window
# Orders are WRITTEN for 12 months. Three further months are generated
# internally but never exported - they are used only to derive the churn
# label. Because the outcome months are absent from the files, look-ahead
# leakage is structurally impossible.
START_DATE   = date(2025, 5, 1)
END_DATE     = date(2026, 4, 30)      # last day exported
OUTCOME_END  = date(2026, 8, 31)      # hidden window ends here (4 months)
N_DAYS       = (END_DATE - START_DATE).days + 1
N_DAYS_FULL  = (OUTCOME_END - START_DATE).days + 1

N_CUSTOMERS     = 2000
ORDERS_PER_REST_DAY = 33
PRICE_SCALE = 0.72          # casual-brand pricing; keeps annual spend realistic
N_SUBSCRIPTIONS = 400

# ---------------------------------------------------------------- events
REST_D_OPENING = date(2025, 8, 1)                      # cloud kitchen launch
B_CRISIS = (date(2026, 1, 12), date(2026, 1, 25))      # courier failure, Downtown

RAMADAN = (date(2026, 2, 18), date(2026, 3, 19))
EID     = (date(2026, 3, 20), date(2026, 3, 22))

TEMP_BY_MONTH = {1: 24, 2: 26, 3: 29, 4: 34, 5: 39, 6: 41,
                 7: 42, 8: 43, 9: 40, 10: 36, 11: 30, 12: 26}
SUMMER_MONTHS = {6, 7, 8, 9}

# ---------------------------------------------------------------- zones
# lat, lon, population weight, affluence
ZONES = {
    "Dubai Silicon Oasis": (25.1279, 55.3862, 0.10, 0.45),
    "Academic City":       (25.1180, 55.4200, 0.05, 0.35),
    "Mirdif":              (25.2170, 55.4200, 0.06, 0.55),
    "International City":  (25.1650, 55.4100, 0.06, 0.20),
    "Downtown Dubai":      (25.1972, 55.2744, 0.07, 0.90),
    "Business Bay":        (25.1850, 55.2650, 0.08, 0.75),
    "Sheikh Zayed Road":   (25.2100, 55.2700, 0.05, 0.70),
    "Bur Dubai":           (25.2540, 55.3025, 0.08, 0.35),
    "Karama":              (25.2480, 55.3050, 0.06, 0.30),
    "Deira":               (25.2700, 55.3200, 0.06, 0.25),
    "JLT":                 (25.0693, 55.1413, 0.09, 0.70),
    "Dubai Marina":        (25.0800, 55.1400, 0.08, 0.80),
    "JVC":                 (25.0550, 55.2100, 0.06, 0.50),
    "Al Barsha":           (25.1100, 55.2000, 0.06, 0.55),
}

RESTAURANTS = [
    dict(restaurant_id="R_A", name="Saffron Junction", zone="Dubai Silicon Oasis",
         lat=25.1279, lon=55.3862, price_tier="$$", price_mult=1.00,
         seating_capacity=90, is_cloud_kitchen=False, base_prep=18,
         opened_date=date(2021, 9, 14), menu_variant="rotating",
         channel_mix=(0.33, 0.17, 0.50), kitchen_capacity=9, share=0.29),
    dict(restaurant_id="R_B", name="Marina Vista Kitchen", zone="Downtown Dubai",
         lat=25.1972, lon=55.2744, price_tier="$$$", price_mult=1.45,
         seating_capacity=120, is_cloud_kitchen=False, base_prep=22,
         opened_date=date(2020, 11, 3), menu_variant="rotating",
         channel_mix=(0.48, 0.12, 0.40), kitchen_capacity=10, share=0.27),
    dict(restaurant_id="R_C", name="Spice Bazaar Express", zone="Bur Dubai",
         lat=25.2540, lon=55.3025, price_tier="$", price_mult=0.78,
         seating_capacity=60, is_cloud_kitchen=False, base_prep=14,
         opened_date=date(2022, 4, 20), menu_variant="fixed",
         channel_mix=(0.30, 0.32, 0.38), kitchen_capacity=8, share=0.26),
    dict(restaurant_id="R_D", name="GreenLeaf Cloud Kitchen", zone="JLT",
         lat=25.0693, lon=55.1413, price_tier="$$", price_mult=0.95,
         seating_capacity=0, is_cloud_kitchen=True, base_prep=12,
         opened_date=REST_D_OPENING, menu_variant="fixed",
         channel_mix=(0.0, 0.0, 1.0), kitchen_capacity=7, share=0.18),
]

DELIVERY_RADIUS = {"R_A": 11.0, "R_B": 8.0, "R_C": 7.5, "R_D": 9.5}

# Hourly demand weights, hours 10..24
HOURLY_BASE = {
    "R_A": {10: .8, 11: 1.2, 12: 4.0, 13: 6.5, 14: 4.2, 15: 1.8, 16: 1.4, 17: 1.8,
            18: 2.6, 19: 5.5, 20: 9.0, 21: 9.5, 22: 6.5, 23: 3.2, 24: 1.2},
    "R_B": {10: .5, 11: 0.9, 12: 3.0, 13: 5.2, 14: 4.0, 15: 1.9, 16: 1.6, 17: 2.2,
            18: 3.2, 19: 6.5, 20: 10.5, 21: 10.0, 22: 7.0, 23: 3.5, 24: 1.1},
    "R_C": {10: 1.5, 11: 2.4, 12: 6.5, 13: 8.5, 14: 5.0, 15: 2.6, 16: 2.2, 17: 2.6,
            18: 3.2, 19: 5.8, 20: 7.5, 21: 6.8, 22: 4.0, 23: 1.6, 24: 0.4},
    "R_D": {10: 1.2, 11: 1.8, 12: 4.5, 13: 6.0, 14: 3.8, 15: 2.0, 16: 1.8, 17: 2.2,
            18: 2.8, 19: 5.5, 20: 8.0, 21: 8.5, 22: 7.0, 23: 5.0, 24: 3.2},
}
# Ramadan: daytime collapses, violent iftar spike, suhoor tail
HOURLY_RAMADAN = {10: .15, 11: .15, 12: .3, 13: .4, 14: .3, 15: .4, 16: .9, 17: 2.5,
                  18: 16.0, 19: 12.0, 20: 6.5, 21: 5.5, 22: 5.0, 23: 4.0, 24: 3.0,
                  25: 3.5, 26: 3.0}

# UAE week: weekend = Sat(5)/Sun(6); Friday(4) is a working day + big night out
DOW_MULT = {0: 0.88, 1: 0.90, 2: 0.95, 3: 1.05, 4: 1.22, 5: 1.30, 6: 1.05}

# ---------------------------------------------------------------- menu (55)
# (name, cuisine, category, base_price, is_veg, prep_min, popularity, tags)
MENU = {
"R_A": [
 ("Hyderabadi Chicken Biryani","Indian","main",46,0,22,11.0,["rice","spicy","anchor"]),
 ("Butter Chicken","Indian","main",48,0,18,9.0,["curry","anchor"]),
 ("Paneer Tikka Masala","Indian","main",42,1,17,5.0,["curry","anchor"]),
 ("Dal Makhani","Indian","main",32,1,15,4.0,["curry"]),
 ("Chicken Tikka","Indian","starter",38,0,14,6.0,["grill","spicy"]),
 ("Garlic Naan","Indian","side",12,1,6,14.0,["bread"]),
 ("Raita","Indian","side",12,1,3,9.0,["yogurt","cooling"]),
 ("Gulab Jamun","Indian","dessert",18,1,4,4.5,["dessert"]),
 ("Mango Lassi","Indian","beverage",16,1,4,8.0,["cold_drink","cooling"]),
 ("Kung Pao Chicken","Chinese","main",44,0,16,5.2,["anchor","spicy"]),
 ("Veg Hakka Noodles","Chinese","main",32,1,13,5.4,["noodles","anchor"]),
 ("Chicken Fried Rice","Chinese","main",34,0,13,6.2,["rice","anchor"]),
 ("Spring Rolls","Chinese","starter",24,1,9,5.0,["fried"]),
 ("Beef Burrito","Mexican","main",48,0,15,4.2,["anchor"]),
 ("Loaded Nachos","Mexican","starter",34,1,10,5.5,["dip","share"]),
 ("Lamb Machboos","Emirati","main",58,0,26,4.8,["rice","anchor"]),
],
"R_B": [
 ("Truffle Mushroom Risotto","Italian","main",78,1,22,6.0,["anchor"]),
 ("Spaghetti Carbonara","Italian","main",68,0,18,7.0,["pasta","anchor"]),
 ("Margherita Pizza","Italian","main",62,1,17,6.6,["anchor","share"]),
 ("Bruschetta","Italian","starter",36,1,8,4.4,["bread"]),
 ("Tiramisu","Italian","dessert",38,1,5,6.2,["dessert"]),
 ("Grilled Salmon","Continental","main",112,0,24,4.4,["anchor","seafood"]),
 ("Ribeye Steak","Continental","main",145,0,26,3.8,["anchor","grill","premium"]),
 ("Caesar Salad","Continental","starter",42,0,7,5.6,["salad"]),
 ("Truffle Fries","Continental","side",32,1,8,12.0,["fried","share"]),
 ("Garlic Bread","Continental","side",24,1,6,11.0,["bread"]),
 ("Mixed Grill Platter","Lebanese","main",128,0,28,5.0,["grill","anchor","share"]),
 ("Shish Taouk","Lebanese","main",68,0,18,6.2,["grill","anchor"]),
 ("Hummus","Lebanese","starter",28,1,5,17.0,["dip"]),
 ("Arabic Bread Basket","Lebanese","side",14,1,4,18.0,["bread"]),
 ("Fresh Orange Juice","Continental","beverage",26,1,3,12.5,["cold_drink"]),
],
"R_C": [
 ("Chicken Biryani","Indian","main",32,0,20,12.0,["rice","spicy","anchor"]),
 ("Mutton Biryani","Indian","main",42,0,24,5.0,["rice","spicy","anchor"]),
 ("Chicken Curry","Indian","main",30,0,15,6.4,["curry","spicy","anchor"]),
 ("Palak Paneer","Indian","main",28,1,14,4.2,["curry","anchor"]),
 ("Tandoori Chicken","Indian","starter",34,0,18,5.6,["grill","spicy"]),
 ("Samosa (2 pcs)","Indian","starter",12,1,6,8.0,["fried"]),
 ("Tandoori Roti","Indian","side",6,1,4,13.0,["bread"]),
 ("Raita","Indian","side",8,1,3,10.0,["yogurt","cooling"]),
 ("Gulab Jamun","Indian","dessert",12,1,3,5.0,["dessert"]),
 ("Karak Chai","Indian","beverage",4,1,3,13.0,["hot_drink"]),
 ("Chicken Machboos","Emirati","main",36,0,22,4.4,["rice","anchor"]),
 ("Luqaimat","Emirati","dessert",14,1,7,5.8,["dessert"]),
],
"R_D": [
 ("Grilled Chicken Quinoa Bowl","Healthy","main",44,0,12,9.5,["bowl","anchor","protein"]),
 ("Falafel Power Bowl","Healthy","main",38,1,11,6.0,["bowl","anchor"]),
 ("Salmon Poke Bowl","Healthy","main",56,0,10,5.2,["bowl","anchor","seafood"]),
 ("Chicken Caesar Wrap","Healthy","main",34,0,9,5.4,["wrap","anchor"]),
 ("Greek Salad","Healthy","starter",32,1,6,4.6,["salad"]),
 ("Sweet Potato Fries","Healthy","side",22,1,9,11.5,["fried","side"]),
 ("Green Detox Smoothie","Healthy","beverage",26,1,5,15.0,["cold_drink","smoothie"]),
 ("Berry Protein Shake","Healthy","beverage",28,1,5,6.4,["cold_drink","smoothie","protein"]),
 ("Chicken Biryani (Light)","Indian","main",38,0,18,7.0,["rice","anchor"]),
 ("Dal Tadka","Indian","main",26,1,12,3.8,["curry","anchor"]),
 ("Multigrain Roti","Indian","side",8,1,4,13.0,["bread"]),
 ("Cucumber Raita","Indian","side",10,1,3,11.0,["yogurt","cooling"]),
],
}

COST_RATIO = {"starter": 0.30, "main": 0.38, "side": 0.25,
              "dessert": 0.28, "beverage": 0.15}
COST_RATIO_SEAFOOD = 0.50
COST_RATIO_PREMIUM = 0.46

# basket co-occurrence: anchor tag -> {companion tag: multiplier}
AFFINITY = {
    "spicy":   {"yogurt": 6.0, "cold_drink": 4.0, "bread": 2.0},
    "rice":    {"yogurt": 5.0, "curry": 1.8},
    "curry":   {"bread": 6.5, "rice": 3.0, "yogurt": 2.2},
    "grill":   {"dip": 7.5, "bread": 7.0, "salad": 2.6},
    "pasta":   {"salad": 3.4, "bread": 5.5, "dessert": 2.2},
    "share":   {"dip": 2.5, "cold_drink": 2.0},
    "bowl":    {"smoothie": 6.0, "side": 3.2},
    "protein": {"smoothie": 4.5},
    "premium": {"dessert": 2.2, "salad": 1.8},
    "seafood": {"salad": 2.4, "cold_drink": 1.6},
    "wrap":    {"fried": 2.6, "cold_drink": 2.2},
    "noodles": {"cold_drink": 2.0},
}

PLAN_TYPES = {"Lite": (3, 34), "Standard": (5, 31), "Pro": (7, 29)}

ACQ_CHANNELS = ["Organic Search", "Instagram Ads", "Google Ads",
                "Referral", "Food Aggregator", "Walk-in"]
ACQ_WEIGHTS  = [0.20, 0.22, 0.15, 0.14, 0.18, 0.11]
AGE_BANDS    = ["18-24", "25-34", "35-44", "45-54", "55+"]
AGE_WEIGHTS  = [0.16, 0.38, 0.26, 0.14, 0.06]
PLATFORMS    = ["iOS App", "Android App", "Web", "Aggregator App"]
PROMO_CODES  = ["WELCOME25", "FLAT20", "WEEKEND15", "RAMADAN30", "LOYAL10", "APPONLY15"]
PAYMENTS     = ["Card", "Apple Pay", "Cash", "Wallet Credit"]
PAY_WEIGHTS  = [0.46, 0.18, 0.22, 0.14]
