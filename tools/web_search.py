import re
import httpx
import urllib.parse
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from config import MAX_SCRAPED_CHARS
from tools.safety_guard import safety_guard

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

BLOCK_INDICATORS = [
    (r"cloudflare|ray id|cf-chl-bypass|turnstile|challenge-running", "Cloudflare anti-bot / Turnstile protection active"),
    (r"recaptcha|hcaptcha|perimeterx|datadome|incapsula|bot detection", "Anti-bot CAPTCHA verification challenge"),
    (r"access denied|403 forbidden|error 403|forbidden access", "Access Denied (HTTP 403 Forbidden)"),
    (r"please log in|sign in to continue|log in to your account|login required|members only|you must be logged in", "Authentication required to access content"),
    (r"paywall|subscribe to read|exclusive subscriber content|premium article|read remaining free articles", "Subscription paywall active")
]

class WebSearchEngine:
    @staticmethod
    def search(query: str, max_results: int = 5) -> List[Dict[str, str]]:
        """
        Conducts a free web search with multi-tier fallback:
        Tier 1: DuckDuckGo HTML POST (direct, no API key needed, unwraps uddg redirect).
        Tier 2: DDGS library.
        Tier 3: Wikipedia API search.
        """
        results = []

        # Tier 1: DDG HTML POST
        try:
            r = httpx.post(
                "https://html.duckduckgo.com/html/",
                data={"q": query},
                headers=HEADERS,
                timeout=8.0,
                follow_redirects=True
            )
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                for res in soup.find_all("div", class_="result"):
                    t = res.find("a", class_="result__a")
                    s = res.find("a", class_="result__snippet")
                    if t:
                        raw_href = t.get("href", "")
                        actual_url = raw_href
                        if "uddg=" in raw_href:
                            parsed_qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_href).query)
                            if "uddg" in parsed_qs:
                                actual_url = parsed_qs["uddg"][0]

                        snippet_text = s.get_text(strip=True) if s else ""
                        title_text = t.get_text(strip=True)

                        if actual_url and actual_url.startswith("http"):
                            results.append({
                                "title": title_text,
                                "url": actual_url,
                                "snippet": snippet_text
                            })
                            if len(results) >= max_results:
                                return results
        except Exception as e:
            print(f"[WebSearch] DDG HTML search note: {e}")

        # Tier 2: DDGS fallback
        if not results:
            try:
                from duckduckgo_search import DDGS
                with DDGS() as ddgs:
                    # Recent releases require the search phrase by keyword; a
                    # positional call can fail with "keywords is mandatory".
                    ddg_results = list(ddgs.text(keywords=query, max_results=max_results))
                    for r in ddg_results:
                        results.append({
                            "title": r.get("title", "No Title"),
                            "url": r.get("href", ""),
                            "snippet": r.get("body", "")
                        })
            except Exception as e2:
                print(f"[WebSearch] DDGS fallback note: {e2}")

        # Tier 3: Wikipedia search fallback
        if not results:
            try:
                wiki_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={urllib.parse.quote_plus(query)}&limit={max_results}&format=json"
                r = httpx.get(wiki_url, headers=HEADERS, timeout=6.0)
                if r.status_code == 200:
                    data = r.json()
                    titles = data[1] if len(data) > 1 else []
                    snippets = data[2] if len(data) > 2 else []
                    urls = data[3] if len(data) > 3 else []
                    for i in range(len(titles)):
                        results.append({
                            "title": titles[i],
                            "url": urls[i] if i < len(urls) else "",
                            "snippet": snippets[i] if i < len(snippets) else ""
                        })
            except Exception as e3:
                print(f"[WebSearch] Wikipedia fallback note: {e3}")

        return results

    @staticmethod
    def detect_access_blocks(status_code: int, html_or_text: str) -> tuple[bool, str]:
        """Detects if a webpage is blocked by Cloudflare, CAPTCHA, 401/403, or paywall."""
        if status_code == 401:
            return True, "Authentication Required (HTTP 401)"
        if status_code == 403:
            return True, "Access Denied / Forbidden (HTTP 403)"
        if status_code == 429:
            return True, "Rate Limited / Automated Request Blocked (HTTP 429)"

        lower_content = html_or_text[:10000].lower()
        for pattern, reason in BLOCK_INDICATORS:
            if re.search(pattern, lower_content):
                return True, reason

        return False, "Accessible"

    @staticmethod
    def scrape_url(url: str) -> Dict[str, Any]:
        """
        Fetches and cleans webpage text, extracts links, checks for access blocks/auth,
        and applies safety sanitization.
        """
        try:
            with httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True) as client:
                resp = client.get(url)
                raw_text = resp.text

                is_blocked, block_reason = WebSearchEngine.detect_access_blocks(resp.status_code, raw_text)

                if resp.status_code != 200 and is_blocked:
                    return {
                        "url": str(resp.url),
                        "status_code": resp.status_code,
                        "success": False,
                        "is_blocked": True,
                        "block_reason": block_reason,
                        "error": f"Site access restricted: {block_reason} (Status {resp.status_code})",
                        "content": ""
                    }

                soup = BeautifulSoup(raw_text, "html.parser")

                # Remove scripts, styles, navs, footers, svg, iframe
                for tag in soup(["script", "style", "nav", "footer", "svg", "iframe", "noscript"]):
                    tag.decompose()

                title = soup.title.string.strip() if soup.title and soup.title.string else url

                # Extract top hyperlinks
                links = []
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    text = a.get_text(strip=True)
                    if text and href.startswith("http"):
                        links.append({"text": text[:60], "href": href})
                    if len(links) >= 15:
                        break

                text_content = soup.get_text(separator="\n", strip=True)
                # Compress excessive newlines
                text_content = re.sub(r"\n{3,}", "\n\n", text_content)

                # Check if rendered content indicates a block despite 200 OK
                if not is_blocked and len(text_content) < 500:
                    is_block_text, block_text_reason = WebSearchEngine.detect_access_blocks(resp.status_code, text_content)
                    if is_block_text:
                        is_blocked = True
                        block_reason = block_text_reason

                if len(text_content) > MAX_SCRAPED_CHARS:
                    text_content = text_content[:MAX_SCRAPED_CHARS] + "\n... [Content truncated due to length]"

                # Apply security sanitizer
                safe_content = safety_guard.sanitize_untrusted_text(text_content, source="webpage")

                return {
                    "url": str(resp.url),
                    "status_code": resp.status_code,
                    "title": title,
                    "success": True,
                    "is_blocked": is_blocked,
                    "block_reason": block_reason if is_blocked else None,
                    "content": safe_content,
                    "links": links
                }
        except Exception as e:
            return {
                "url": url,
                "success": False,
                "is_blocked": False,
                "error": str(e),
                "content": ""
            }

    @staticmethod
    def research_topic(query: str, max_sources: int = 3) -> Dict[str, Any]:
        """
        Executes a multi-source research workflow:
        1. Searches for the query.
        2. Scrapes the top N accessible sources.
        3. Formats verified findings with structured citations ([1] URL, [2] URL).
        4. Explicitly flags blocked or restricted sources.
        """
        search_hits = WebSearchEngine.search(query, max_results=max_sources * 2)
        if not search_hits:
            return {
                "query": query,
                "success": False,
                "sources": [],
                "citations": [],
                "summary": "No search results returned for query."
            }

        verified_sources = []
        blocked_sources = []
        citations = []

        for idx, hit in enumerate(search_hits[:max_sources], 1):
            url = hit["url"]
            scraped = WebSearchEngine.scrape_url(url)
            citation_tag = f"[{idx}]"
            citations.append({
                "tag": citation_tag,
                "title": hit.get("title", scraped.get("title", "Source")),
                "url": url
            })

            if scraped.get("is_blocked"):
                blocked_sources.append({
                    "citation": citation_tag,
                    "url": url,
                    "reason": scraped.get("block_reason", "Access Blocked")
                })
            elif scraped.get("success"):
                verified_sources.append({
                    "citation": citation_tag,
                    "title": scraped.get("title"),
                    "url": url,
                    "snippet": hit.get("snippet", ""),
                    "content_sample": scraped.get("content", "")[:1200]
                })

        return {
            "query": query,
            "success": len(verified_sources) > 0,
            "verified_sources": verified_sources,
            "blocked_sources": blocked_sources,
            "citations": citations,
            "citation_format": "\n".join([f"{c['tag']} {c['title']} - {c['url']}" for c in citations])
        }

web_searcher = WebSearchEngine()
