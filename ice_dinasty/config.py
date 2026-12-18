import os

APP_NAME = "ICE DYNASTY"
DB_PATH = os.getenv("DB_PATH", "ice_dynasty.db")
# Access control is configured here; bot token is intentionally kept outside source code.
OWNER_ID = 7130495304
ADMIN_IDS = {7130495304, 7898795253, 2063143631}
START_BUDGET = 18_500_000
SALARY_CAP = 14_000_000
LEAGUE_NAME = "Ледовая лига Beta"
CLUBS = ["Северные Волки", "Полярные Медведи", "Арктические Лисы", "Горные Орлы",
         "Стальные Титаны", "Белые Штормы", "Ледяные Драконы", "Западный Ветер"]
POSITIONS = ["G", "LD", "RD", "LW", "C", "RW"]
TRAINING = {
    "attack": ("Атакующая", "attack", 2, 4),
    "defense": ("Оборонительная", "defense", 2, 3),
    "physical": ("Физическая", "physical", 4, 6),
    "special": ("Спецбригады", "special", 2, 3),
    "recovery": ("Восстановительная", "recovery", -12, 0),
}
TACTICS = {
    "tempo": {"low": ("Низкий", -2, -2), "normal": ("Средний", 0, 0), "high": ("Высокий", 3, 5)},
    "press": {"safe": ("Сдержанный", -1, -1), "normal": ("Стандартный", 0, 0), "aggressive": ("Агрессивный", 2, 3)},
    "risk": {"safe": ("Осторожный", -2, -2), "balanced": ("Сбалансированный", 0, 0), "risky": ("Рискованный", 3, 4)},
}
