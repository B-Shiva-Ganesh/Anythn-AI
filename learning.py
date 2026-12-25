"""Local course discovery and study helpers for JARVIS."""

from __future__ import annotations

import re
from urllib.parse import urlsplit
from typing import Any, Dict, List


COURSE_CATEGORIES = [
    "Artificial Intelligence", "Generative AI", "Machine Learning", "Cybersecurity",
    "Networking", "Programming", "Cloud Computing", "Data Science", "Other IT subjects",
]

PROVIDERS: List[Dict[str, Any]] = [
    {"name": "IBM SkillsBuild", "url": "https://skillsbuild.org/", "domains": ["skillsbuild.org"]},
    {"name": "Cisco Networking Academy", "url": "https://www.netacad.com/", "domains": ["netacad.com", "skillsforall.com"]},
    {"name": "Infosys Springboard", "url": "https://infyspringboard.onwingspan.com/", "domains": ["onwingspan.com", "infosys.com"]},
    {"name": "Microsoft Learn", "url": "https://learn.microsoft.com/training/", "domains": ["learn.microsoft.com"]},
    {"name": "Google Cloud Skills Boost", "url": "https://www.cloudskillsboost.google/", "domains": ["cloudskillsboost.google"]},
    {"name": "AWS Educate", "url": "https://aws.amazon.com/education/awseducate/", "domains": ["aws.amazon.com"]},
    {"name": "Kaggle Learn", "url": "https://www.kaggle.com/learn", "domains": ["kaggle.com"]},
    {"name": "Elements of AI", "url": "https://www.elementsofai.com/", "domains": ["elementsofai.com"]},
    {"name": "HP LIFE", "url": "https://www.life-global.org/", "domains": ["life-global.org"]},
    {"name": "SWAYAM", "url": "https://swayam.gov.in/", "domains": ["swayam.gov.in"]},
    {"name": "SWAYAM Plus", "url": "https://swayam-plus.swayam2.ac.in/", "domains": ["swayam-plus.swayam2.ac.in", "swayam2.ac.in"]},
]

_FREE_PATTERNS = re.compile(r"\b(free|no cost|at no charge|without charge)\b", re.I)
_PAID_PATTERNS = re.compile(r"\b(paid|fee|fees|purchase|subscription|subscription required|price|costs? \$|certificate costs?)\b", re.I)


def provider_by_name(name: str) -> Dict[str, Any] | None:
    needle = name.casefold().strip()
    return next((p for p in PROVIDERS if p["name"].casefold() == needle), None)


def provider_for_url(url: str) -> Dict[str, Any] | None:
    host = (urlsplit(url).hostname or "").casefold().rstrip(".")
    for provider in PROVIDERS:
        if any(host == domain or host.endswith("." + domain) for domain in provider["domains"]):
            return provider
    return None


def evidence_snippets(text: str, radius: int = 110, limit: int = 8) -> List[str]:
    """Return short page excerpts about price, certificate, duration, and difficulty."""
    terms = re.compile(r"free|price|cost|fee|certificate|badge|duration|hours|beginner|intermediate|advanced|assessment|enroll|enrol|subscription", re.I)
    snippets: List[str] = []
    seen = set()
    for match in terms.finditer(text or ""):
        start = max(0, match.start() - radius)
        end = min(len(text), match.end() + radius)
        excerpt = re.sub(r"\s+", " ", text[start:end]).strip()
        if excerpt and excerpt.casefold() not in seen:
            seen.add(excerpt.casefold())
            snippets.append(excerpt)
        if len(snippets) >= limit:
            break
    return snippets


def classify_free_claims(text: str) -> Dict[str, str]:
    """Conservative keyword signal only; never upgrades pricing to verified."""
    lowered = (text or "").lower()
    free = bool(_FREE_PATTERNS.search(lowered))
    paid = bool(_PAID_PATTERNS.search(lowered))
    if free and paid:
        status = "conflicting_evidence"
    elif paid:
        status = "possible_paid_requirement"
    elif free:
        status = "possible_free_claim"
    else:
        status = "not_verified"
    return {
        "page_signal": status,
        "learning": "not_verified",
        "enrollment": "not_verified",
        "assessment": "not_verified",
        "certificate": "not_verified",
    }


async def discover_course_pages(
    query: str,
    provider_name: str,
    browser_agent: Any,
    stop_event: Any = None,
    max_results: int = 4,
) -> Dict[str, Any]:
    """Search via Playwright and read public candidate pages without asserting price or issuer claims."""
    from tools.safety_guard import safety_guard
    selected = provider_by_name(provider_name) if provider_name not in {
        "All websites (issuer to verify)", "Known providers (official domains)", "All approved providers"
    } else None
    if provider_name not in {"All websites (issuer to verify)", "Known providers (official domains)", "All approved providers"} and not selected:
        return {"success": False, "error": "Unknown education provider", "results": []}

    if selected:
        domains = selected["domains"]
    elif provider_name == "Known providers (official domains)":
        domains = sorted({domain for provider in PROVIDERS for domain in provider["domains"]})
    else:
        domains = []
    expanded_query = f"official course certification certificate free learning assessment requirements {query}".strip()
    if browser_agent.headless:
        visible = await browser_agent.open_visible()
        if not visible.get("success"):
            return {"success": False, "error": visible.get("error", "Visible browser could not be opened"), "results": []}
    search = await browser_agent.search_official_pages(expanded_query, domains or None, max_results=max(5, max_results))
    if not search.get("success"):
        return {"success": False, "error": search.get("error", "Search failed"), "blocked": search.get("blocked", False), "results": []}

    results = []
    search_hits = list(search.get("results", []))
    search_hits.sort(key=lambda hit: 0 if provider_for_url(hit.get("url", "")) else 1)
    for hit in search_hits[:max_results]:
        if stop_event is not None and stop_event.is_set():
            break
        host = (urlsplit(hit.get("url", "")).hostname or "").casefold()
        known = provider_for_url(hit.get("url", ""))
        page = await browser_agent.navigate(hit["url"])
        if not page.get("success") or page.get("is_blocked"):
            results.append({
                "title": hit.get("title", "Course page"), "provider": known["name"] if known else host,
                "issuer_status": "known_provider_official_domain" if known else "unverified_issuer",
                "url": hit["url"], "status": "blocked_or_unavailable",
                "error": page.get("block_reason") or page.get("error") or "Page unavailable",
                "free_check": classify_free_claims(""), "evidence": [],
            })
            continue
        read = await browser_agent.read_current_page(max_chars=12000)
        if not read.get("success") or read.get("is_blocked"):
            results.append({
                "title": hit.get("title", "Course page"), "provider": known["name"] if known else host,
                "issuer_status": "known_provider_official_domain" if known else "unverified_issuer",
                "url": hit["url"], "status": "blocked_or_unavailable",
                "error": read.get("block_reason") or read.get("error") or "Page unavailable",
                "free_check": classify_free_claims(""), "evidence": [],
            })
            continue
        source_text = read.get("content", "")
        final_host = (urlsplit(read.get("url", hit.get("url", ""))).hostname or host).casefold()
        evidence = [safety_guard.sanitize_untrusted_text(s, source="course_price_evidence") for s in evidence_snippets(source_text)]
        results.append({
            "title": read.get("title") or hit.get("title", "Course page"),
            "provider": known["name"] if known else final_host,
            "issuer_status": "known_provider_official_domain" if known else "unverified_issuer",
            "url": read.get("url") or hit["url"], "status": "page_read",
            "excerpt": safety_guard.sanitize_untrusted_text(re.sub(r"\s+", " ", source_text)[:1200], source="course_page"),
            "evidence": evidence, "free_check": classify_free_claims(source_text),
            "learning_free": "not_verified", "enrollment_free": "not_verified",
            "assessment_free": "not_verified", "certificate_cost": "not_verified",
        })
    return {
        "success": bool(results), "query": query, "results": results,
        "pages_read": sum(1 for result in results if result["status"] == "page_read"),
        "search_url": search.get("search_url"),
        "pricing_note": "A page keyword is only a signal. Course access, enrollment, assessment, and certificate prices must each be verified separately.",
    }
