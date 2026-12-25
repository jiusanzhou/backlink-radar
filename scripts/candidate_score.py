"""Probe-based candidate prioritisation, separate from measured backlink scores.

Candidate priority estimates submission order only. It never includes live
status or rel, and an empty signal is unknown rather than an observed zero.
"""

from __future__ import annotations

import re

from radar_utils import field
from score import AI_POINTS, CATEGORY_POINTS, FEE_POINTS, LOGIN_POINTS, SUBMIT_POINTS

CANDIDATE_SCORE_VERSION = "candidate-priority:v1"
CANDIDATE_DIMENSIONS = 5
CANDIDATE_MAX_SCORE = (
    max(CATEGORY_POINTS.values()) + SUBMIT_POINTS + max(LOGIN_POINTS.values())
    + AI_POINTS + max(FEE_POINTS.values())
)

CATEGORY_HINTS = (
    ("launch", re.compile(r"\b(launch(?:pad|board)?|launch platform|product hunt|startup launch)\b|发布平台|产品榜单", re.I)),
    ("profile", re.compile(r"\b(profile pages?|developer profiles?|portfolios?)\b|资料页", re.I)),
    ("comment", re.compile(r"\b(comment backlinks?|blog comments?)\b|评论外链", re.I)),
    ("directory", re.compile(r"\b(director(?:y|ies)|catalog(?:ue)?|tools? list|startup list)\b|目录|导航", re.I)),
)


def infer_category(*values: str) -> str:
    """Return only an explicit category hint; generic site copy stays unknown."""
    text = " ".join(str(value or "").strip() for value in values)
    for category, pattern in CATEGORY_HINTS:
        if pattern.search(text):
            return category
    return ""


def assess_candidate(row: dict) -> dict:
    """Derive public probe signals and a deterministic submission-priority value."""
    category = field(row, "probe_category").lower() or infer_category(
        field(row, "probe_title"), field(row, "submit_title"),
    )
    fee = field(row, "probe_fee").lower()
    login = field(row, "probe_login").lower()
    ai = field(row, "ai_signal").lower()
    has_entry = bool(field(row, "submit_probe"))

    score = CATEGORY_POINTS.get(category, 0)
    score += SUBMIT_POINTS if has_entry else 0
    score += LOGIN_POINTS.get(login, 0)
    score += AI_POINTS if ai == "yes" else 0
    score += FEE_POINTS.get(fee, 0)
    observed = sum((bool(category), has_entry, bool(login), ai in ("yes", "no"), bool(fee)))

    return {
        "probe_category": category,
        "probe_fee": fee,
        "probe_login": login,
        "submission_priority": {
            "score": score,
            "observed": observed,
            "total": CANDIDATE_DIMENSIONS,
        },
    }
