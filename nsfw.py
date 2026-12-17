import re

_NSFW_RATINGS = {"NC-17", "X", "XXX", "R18", "18+", "ADULT", "EROTIC"}
_NSFW_KEYWORDS = re.compile(
    r"\b(hentai|erotic|erotica|porn|pornography|xxx|nsfw|18\+|adult\s+only|uncensored\s+18|softcore|hardcore)\b",
    re.IGNORECASE,
)


def is_nsfw_raw(sub: dict) -> bool:
    """Detect whether a raw upstream subject dictionary is NSFW / 18+."""
    rating = str(sub.get("contentRating") or "").strip().upper()
    if rating in _NSFW_RATINGS:
        return True

    restrict_level = str(sub.get("restrictLevel") or "").strip().upper()
    if restrict_level in _NSFW_RATINGS or restrict_level in ("ADULT", "HIGH"):
        return True

    genre = str(sub.get("genre") or "")
    title = str(sub.get("title") or "")
    desc = str(sub.get("description") or "")
    tag = str(sub.get("tag") or "")
    combined = f"{genre} {title} {desc} {tag}"
    return bool(_NSFW_KEYWORDS.search(combined))


def filter_items(items: list[dict], include_nsfw: bool) -> list[dict]:
    """Filter normalized items based on the user's NSFW preference."""
    if include_nsfw:
        return items
    return [item for item in items if not item.get("is_nsfw", False)]


def filter_sections(sections: list[dict], include_nsfw: bool) -> list[dict]:
    """Filter every section's items list based on the user's NSFW preference."""
    if include_nsfw:
        return sections
    cleaned = []
    for sec in sections:
        filtered = filter_items(sec.get("items", []), include_nsfw=False)
        if filtered:
            cleaned.append({**sec, "count": len(filtered), "items": filtered})
    return cleaned
