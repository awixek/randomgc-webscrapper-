import json
import os
import re
import time
import requests
from bs4 import BeautifulSoup
from filters import is_clean_group

OUTPUT_JSON_PATH = "data/international_groups.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
    )
}

SEARCH_QUERIES = [
    "english",
    "hindi",
    "india",
    "indian",
    "international",
    "random",
    "chat",
    "friends",
    "global",
    "spanish",
    "russian",
    "turkish",
    "arabic",
    "indonesia",
]

def load_fallback_seeds(path: str = "data/fallback_seeds.txt") -> set[str]:
    seeds = set()
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                clean = line.strip().lstrip("@").lower()
                if clean:
                    seeds.add(clean)
    return seeds

def extract_usernames_from_html(html: str) -> set[str]:
    found = set()
    for u in re.findall(r"@([a-zA-Z0-9_]{4,32})", html):
        found.add(u.lower())
    for u in re.findall(r"t\.me/([a-zA-Z0-9_]{4,32})", html):
        if u.lower() not in {"joinchat", "s", "share", "proxy", "socks", "addlist"}:
            found.add(u.lower())
    return found

def discover_from_combot(top_pages: int = 15, max_pages_per_query: int = 4) -> set[str]:
    found_usernames = set()

    # 1. Combot Global Top Groups (Pages 1 to 15)
    for page in range(1, top_pages + 1):
        url = f"https://combot.org/telegram/top/groups?page={page}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                print(f"Combot top page {page} status: {resp.status_code}")
                break
            extracted = extract_usernames_from_html(resp.text)
            if not extracted and page > 1:
                break
            found_usernames |= extracted
            time.sleep(1.0)
        except Exception as e:
            print(f"Combot top page {page} error: {e}")
            break

    # 2. Language & Topic Search Queries
    for query in SEARCH_QUERIES:
        for page in range(1, max_pages_per_query + 1):
            url = f"https://combot.org/telegram/top/groups?q={query}&page={page}"
            try:
                resp = requests.get(url, headers=HEADERS, timeout=15)
                if resp.status_code != 200:
                    break
                extracted = extract_usernames_from_html(resp.text)
                if not extracted and page > 1:
                    break
                found_usernames |= extracted
                time.sleep(1.0)
            except Exception as e:
                print(f"Error fetching Combot '{query}' page {page}: {e}")
                break

    print(f"Discovered {len(found_usernames)} raw usernames from Combot.")
    return found_usernames

def parse_member_count(extra_text: str) -> int:
    match = re.search(r"([\d\s,]+)\s+members", extra_text, re.IGNORECASE)
    if not match:
        return 0
    digits = re.sub(r"[^\d]", "", match.group(1))
    return int(digits) if digits else 0

def detect_language(name: str, description: str, username: str) -> str:
    text = f"{name} {description} {username}"
    lower = text.lower()

    # Script-based detection
    if re.search(r"[\u0900-\u097F]", text):
        return "Hindi"
    if re.search(r"[\u0400-\u04FF]", text):
        return "Russian"
    if re.search(r"[\u0600-\u06FF]", text):
        return "Arabic"
    if re.search(r"[\u4E00-\u9FFF]", text):
        return "Chinese"
    if re.search(r"[\uAC00-\uD7AF]", text):
        return "Korean"
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "Tamil"

    # Keyword-based detection
    if any(w in lower for w in ["hindi", "hinglish", "desi", "bharat", "india", "indian", "delhi", "mumbai", "up ", "bihar"]):
        return "Hindi / Indian"
    if any(w in lower for w in ["cari ", "teman", "temen", "pacar", "grup ", "dilarang", "indonesia", "indo"]):
        return "Indonesian"
    if any(w in lower for w in ["español", "espanol", "grupo", "amigos", "únete"]):
        return "Spanish"
    if any(w in lower for w in ["sohbet", "türkiye", "turkiye", "grup", "arkadaş"]):
        return "Turkish"
    if any(w in lower for w in ["english", "international", "worldwide", "global"]):
        return "English"

    return "English / Global"

def detect_category(name: str, description: str) -> str:
    text = f"{name} {description}".lower()
    if "english" in text:
        return "English"
    if any(w in text for w in ["hindi", "india", "indian", "desi"]):
        return "Indian"
    if any(w in text for w in ["international", "global", "worldwide"]):
        return "International"
    if any(w in text for w in ["game", "gaming", "esports", "pubg", "bgmi", "free fire"]):
        return "Gaming"
    if any(w in text for w in ["study", "exam", "coding", "tech", "students"]):
        return "Study & Tech"
    return "Random GC"

def fetch_telegram_group(username: str) -> dict | None:
    url = f"https://t.me/{username}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")
        title_el = soup.select_one(".tgme_page_title span")
        desc_el = soup.select_one(".tgme_page_description")
        extra_el = soup.select_one(".tgme_page_extra")

        if not title_el or not extra_el:
            return None

        extra_text = extra_el.get_text(" ", strip=True)
        if "members" not in extra_text.lower():
            return None

        name = title_el.get_text(" ", strip=True)
        description = desc_el.get_text(" ", strip=True) if desc_el else ""

        if not is_clean_group(name, description, username):
            return None

        return {
            "username": username.lower(),
            "name": name,
            "invite_link": url,
            "description": description,
            "members_count": parse_member_count(extra_text),
            "language": detect_language(name, description, username),
            "category": detect_category(name, description),
            "is_active": True,
        }
    except Exception as e:
        print(f"Error checking @{username}: {e}")
        return None

def load_existing_groups(path: str = OUTPUT_JSON_PATH) -> dict[str, dict]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            items = json.load(f)
            if isinstance(items, list):
                return {
                    item["username"].lower(): item
                    for item in items
                    if isinstance(item, dict) and item.get("username")
                }
    except Exception as e:
        print(f"Warning reading existing {path}: {e}")
    return {}

def save_groups_to_json(new_groups: list[dict], path: str = OUTPUT_JSON_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    merged = load_existing_groups(path)

    for grp in new_groups:
        merged[grp["username"].lower()] = grp

    sorted_groups = sorted(
        merged.values(),
        key=lambda x: x.get("members_count", 0),
        reverse=True,
    )

    with open(path, "w", encoding="utf-8") as f:
        json.dump(sorted_groups, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(sorted_groups)} total groups to {path}.")

def main() -> None:
    candidates = discover_from_combot(top_pages=15, max_pages_per_query=4) | load_fallback_seeds()
    print(f"Total unique candidate usernames: {len(candidates)}")

    valid_groups = []
    for username in sorted(candidates):
        group_data = fetch_telegram_group(username)
        if group_data:
            valid_groups.append(group_data)
            print(
                f"Added [{group_data['language']} | {group_data['category']}]: "
                f"{group_data['name']} (@{group_data['username']}) - {group_data['members_count']}"
            )
        time.sleep(1.0)

    save_groups_to_json(valid_groups)

if __name__ == "__main__":
    main()
        
