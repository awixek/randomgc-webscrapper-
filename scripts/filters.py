BLOCKED_KEYWORDS = [
    "casino",
    "poker",
    "bet",
    "betting",
    "gambling",
    "slot",
    "18+",
    "nsfw",
    "escort",
    "porn",
    "xxx",
    "sex",
]

def starts_with_international(name: str) -> bool:
    if not name:
        return False
    return name.strip().lower().startswith("international")

def is_clean_group(name: str, description: str = "", username: str = "") -> bool:
    combined = f"{name} {description} {username}".lower()
    return not any(word in combined for word in BLOCKED_KEYWORDS)
  
