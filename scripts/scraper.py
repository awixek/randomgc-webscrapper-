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
    "international",
    "english",
    "random",
    "chat",
    "friends",
    "global",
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
    # Pattern 1: @username mentions
    for u in re.findall(r"@([a-zA-Z0-9_]{4,32})", html):
        found.add(u.lower())
    # Pattern 2: t.me/username links
    for u in re.findall(r"t\.me/([a-zA-Z0-9_]{4,32})", html):
        if u.lower() not in {"joinchat", "s", "share", "proxy", "socks"}:
            found.add(u.lower())
    return found

def discover_from_combot(max_pages_per_query: int = 3) -> set[str]:
    found_usernames = set()

    # 1. Main top groups pages (bina query ke)
    for page in range(1, 4):
        url = f"https://combot.org/telegram/top/groups?page={page}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code == 200:
                found_usernames |= extract_usernames_from_html(resp.text)
            time.sleep(1.2)
        except Exception as e:
            print(f"Combot top page {page} error: {e}")

    # 2. Targeted search queries
    for query in SEARCH_QUERIES:
        for page in range(1, max_pages_per_query + 1):
            url = f"https://combot.org/telegram/top/groups?q={query}&page={page}"
            try:
                resp = requests.get(url, headers=HEADERS, timeout=15)
                if resp.status_code != 200:
                    print(f"Combot '{query}' page {page} status: {resp.status_code}")
                    break

                extracted = extract_usernames_from_html(resp.text)
                if not extracted and page > 1:
                    break

                found_usernames |= extracted
                time.sleep(1.2)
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

def detect_category(name: str, description: str) -> str:
    text = f"{name} {description}".lower()
    if "english" in text:
        return "English"
    if "international" in text or "global" in text:
        return "International"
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
        # Sirf groups lo, channels ("subscribers") ya bots skip karo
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
    candidates = discover_from_combot(max_pages_per_query=3) | load_fallback_seeds()
    print(f"Total unique candidate usernames: {len(candidates)}")

    valid_groups = []
    for username in sorted(candidates):
        group_data = fetch_telegram_group(username)
        if group_data:
            valid_groups.append(group_data)
            print(
                f"Added [{group_data['category']}]: {group_data['name']} "
                f"(@{group_data['username']}) - {group_data['members_count']} members"
            )
        time.sleep(1.2)

    save_groups_to_json(valid_groups)

if __name__ == "__main__":
    main()
        
