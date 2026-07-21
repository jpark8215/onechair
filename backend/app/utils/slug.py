"""
Utilities for generating stylist slugs and bot names.
"""
import re
import random
from sqlalchemy.orm import Session

# Adjective + noun pairs for bot names — keep it light/fun
_ADJECTIVES = [
    "Sunny", "Snappy", "Breezy", "Zippy", "Peppy",
    "Glam", "Chic", "Sassy", "Bold", "Fancy",
    "Sparky", "Swift", "Bright", "Cheeky", "Slick",
]

_NOUNS = [
    "Bot", "Pal", "Desk", "Crew", "Squad",
    "Hub", "Pro", "Gem", "Star", "Ace",
    "Rex", "Max", "Jay", "Kai", "Rio",
]


def generate_bot_name(stylist_name: str) -> str:
    """
    Generate a fun bot name from the stylist's first name.
    Example: "Sarah" → "Sarah's Snappy Gem" (first name + random adj + noun)
    """
    first_name = stylist_name.strip().split()[0] if stylist_name.strip() else "Your"
    adj = random.choice(_ADJECTIVES)
    noun = random.choice(_NOUNS)
    return f"{first_name}'s {adj} {noun}"


def _base_slug(name: str) -> str:
    """Convert a name to a URL-safe lowercase slug."""
    slug = name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug or "stylist"


def generate_unique_slug(name: str, db: Session) -> str:
    """
    Generate a unique slug for a stylist.
    Appends a numeric suffix if the base slug is taken.
    """
    from app.models.stylist import Stylist

    base = _base_slug(name)
    slug = base
    counter = 2
    while db.query(Stylist).filter(Stylist.slug == slug).first():
        slug = f"{base}-{counter}"
        counter += 1
    return slug
