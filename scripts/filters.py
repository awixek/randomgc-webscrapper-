import re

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
    "crypto pump",
    "forex signal",
    "binary option",
]

TARGET_KEYWORDS = [
    "international",
    "english",
    "random",
    "gc",
    "group chat",
    "chat",
    "friends",
    "global",
    "worldwide",
    "talk",
    "hangout",
    "chill",
    "community",
    "meet",
]

def matches_target_vibe(name: str, description: str = "", username: str = "") -> bool:
    combined = f"{name} {description} {username}".lower()
    return any(kw in combined for kw in TARGET_KEYWORDS)

def is_mostly_english_script(name: str) -> bool:
    # Name mein kam se kam kuch English/Latin letters hone chahiye (pure Russian/Arabic/Turkish spam avoid karne ke liye)
    latin_chars = re.findall(r"[a-zA-Z]", name or "")
    return len(latin_chars) >= 3

def is_clean_group(name: str, description: str = "", username: str = "") -> bool:
    combined = f"{name} {description} {username}".lower()
    if any(word in combined for word in BLOCKED_KEYWORDS):
        return False
    if not is_mostly_english_script(name):
        return False
    return matches_target_vibe(name, description, username)
    
