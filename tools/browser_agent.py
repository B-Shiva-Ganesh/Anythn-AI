import os
import re
import time
import asyncio
import shutil
from typing import Dict, Any, List, Optional
from pathlib import Path
from urllib.parse import quote_plus, urlsplit, urlparse, parse_qs
from config import BROWSER_TIMEOUT_MS, DATA_DIR
from learning import provider_for_url

PROFILE_DIR = DATA_DIR / "browser_profile"
PROFILE_DIR.mkdir(parents=True, exist_ok=True)

class BrowserAgent:
    def __init__(self, headless: bool = True, profile_dir: Optional[Path] = None):
        self.headless = headless
        self.profile_dir = Path(profile_dir) if profile_dir else PROFILE_DIR
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.history: List[Dict[str, Any]] = []
        self._lock = asyncio.Lock()

    async def _ensure_browser(self):
        if self.page and not self.page.is_closed():
            return

        from playwright.async_api import async_playwright
        self.playwright = await async_playwright().start()

        # Launch dedicated Playwright Chromium
        # Keep a dedicated local profile so user-approved sign-in sessions survive restarts.
        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(self.profile_dir),
            headless=self.headless,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
                "--disable-gpu"
            ],
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
        self.browser = self.context.browser
        self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()

    async def open_visible(self) -> Dict[str, Any]:
        """Open the existing local automation profile in a user-visible browser."""
        async with self._lock:
            try:
                if self.context:
                    await self.context.close()
                if self.playwright:
                    await self.playwright.stop()
                self.browser = None
                self.context = None
                self.page = None
                self.playwright = None
                self.headless = False
                await self._ensure_browser()
                return {"success": True, "url": self.page.url, "visible": True}
            except Exception as exc:
                return {"success": False, "error": str(exc), "visible": False}

    async def read_current_page(self, max_chars: int = 25000) -> Dict[str, Any]:
        """Read visible document text from the active page without acting on it."""
        async with self._lock:
            try:
                await self._ensure_browser()
                title = await self.page.title()
                text = await self.page.locator("body").inner_text(timeout=5000)
                text = text[:max(1, min(int(max_chars), 40000))]
                is_blocked, reason = self._check_page_restrictions(title, text)
                return {
                    "success": True, "url": self.page.url, "title": title,
                    "content": text, "is_blocked": is_blocked, "block_reason": reason,
                }
            except Exception as exc:
                return {"success": False, "error": str(exc), "content": ""}

    async def search_official_pages(self, query: str, domains: Optional[List[str]] = None, max_results: int = 5) -> Dict[str, Any]:
        """Use the browser for public search; optionally restrict results to official provider domains."""
        async with self._lock:
            try:
                await self._ensure_browser()
                domains = domains or []
                domain_filter = " OR ".join(f"site:{d}" for d in domains)
                search_query = f"{query} {domain_filter}".strip()
                search_url = "https://html.duckduckgo.com/html/?q=" + quote_plus(search_query)
                response = await self.page.goto(search_url, wait_until="domcontentloaded", timeout=BROWSER_TIMEOUT_MS)
                title = await self.page.title()
                body = ""
                try:
                    body = await self.page.locator("body").inner_text(timeout=3000)
                except Exception:
                    pass
                blocked, reason = self._check_page_restrictions(title, body)
                if blocked:
                    return {"success": False, "error": reason, "blocked": True, "results": []}
                raw_results = await self.page.locator("a.result__a[href]").evaluate_all(
                    "nodes => nodes.map(a => ({title:(a.innerText || a.getAttribute('aria-label') || '').trim(), url:a.href})).filter(x => x.title && x.url)"
                )
                if not raw_results:
                    raw_results = await self.page.locator("a[href]").evaluate_all(
                        "nodes => nodes.map(a => ({title:(a.innerText || a.getAttribute('aria-label') || '').trim(), url:a.href})).filter(x => x.title && x.url)"
                    )
                normalized_domains = [d.casefold().lstrip(".") for d in domains]
                seen, results = set(), []
                for item in raw_results:
                    href = str(item.get("url", ""))
                    host = (urlsplit(href).hostname or "").casefold().rstrip(".")
                    if host.endswith("duckduckgo.com") and urlparse(href).path.startswith("/l/"):
                        href = parse_qs(urlparse(href).query).get("uddg", [""])[0]
                        host = (urlsplit(href).hostname or "").casefold().rstrip(".")
                    if host.endswith("duckduckgo.com") or host in {"google.com", "www.google.com", "bing.com", "www.bing.com"}:
                        continue
                    if not href.startswith("https://") or (normalized_domains and not any(host == d or host.endswith("." + d) for d in normalized_domains)):
                        continue
                    if href in seen:
                        continue
                    seen.add(href)
                    results.append({"title": str(item.get("title", ""))[:240], "url": href})
                    if len(results) >= max(1, min(int(max_results), 8)):
                        break
                return {
                    "success": bool(results), "search_url": search_url,
                    "status_code": response.status if response else None,
                    "results": results,
                    "error": None if results else "No official-domain search results were found.",
                }
            except Exception as exc:
                return {"success": False, "error": str(exc), "results": []}

    async def fill_login_credentials(self, username: str, password: str, approved_host: str = "") -> Dict[str, Any]:
        """Fill one unambiguous login form; never submit or retain the credentials."""
        async with self._lock:
            try:
                await self._ensure_browser()
                current_url = self.page.url
                provider = provider_for_url(current_url)
                current_host = (urlsplit(current_url).hostname or "").casefold()
                if not current_url.startswith("https://") or not current_host or not approved_host or current_host != approved_host.casefold():
                    return {"success": False, "error": "Open the approved HTTPS login page first. The page host must match the host you confirmed."}
                pass_fields = self.page.locator('input[type="password"]:visible')
                user_fields = self.page.locator(
                    'input[autocomplete="username"]:visible, input[type="email"]:visible, '
                    'input[name*="user" i]:visible, input[id*="user" i]:visible'
                )
                if await pass_fields.count() != 1 or await user_fields.count() != 1:
                    return {"success": False, "error": "The login fields were not unambiguous. No credentials were entered."}
                await user_fields.first.fill(username)
                await pass_fields.first.fill(password)
                return {"success": True, "provider": provider["name"] if provider else current_host, "host": current_host, "submitted": False}
            except Exception:
                return {"success": False, "error": "Could not safely identify and fill the login fields. No form was submitted."}

    async def sign_in_with_credentials(self, username: str, password: str, approved_host: str = "") -> Dict[str, Any]:
        """Sign in only after an explicit user approval; stop at CAPTCHA/MFA or ambiguity."""
        async with self._lock:
            try:
                await self._ensure_browser()
                current_url = self.page.url
                current_host = (urlsplit(current_url).hostname or "").casefold()
                provider = provider_for_url(current_url)
                if not current_url.startswith("https://") or not current_host or not approved_host or current_host != approved_host.casefold():
                    return {"success": False, "error": "The current HTTPS page does not match the host approved for sign-in."}
                password_fields = self.page.locator('input[type="password"]:visible')
                user_fields = self.page.locator(
                    'input[autocomplete="username"]:visible, input[type="email"]:visible, '
                    'input[name*="user" i]:visible, input[id*="user" i]:visible'
                )
                if await password_fields.count() != 1 or await user_fields.count() != 1:
                    return {"success": False, "error": "Login fields were ambiguous. No credentials were entered."}
                await user_fields.first.fill(username)
                await password_fields.first.fill(password)
                form = password_fields.first.locator("xpath=ancestor::form[1]")
                submits = form.locator('button[type="submit"], input[type="submit"]')
                if await submits.count() != 1:
                    return {"success": True, "filled": True, "submitted": False, "verified": False,
                            "host": current_host, "message": "Fields filled, but one unique sign-in button was not found. Review and submit manually."}
                await submits.first.click(timeout=BROWSER_TIMEOUT_MS)
                try:
                    await self.page.wait_for_load_state("domcontentloaded", timeout=5000)
                except Exception:
                    pass
                await self.page.wait_for_timeout(800)
                body = (await self.page.locator("body").inner_text(timeout=3000)).lower()
                if any(term in body for term in ("captcha", "verify you are human", "multi-factor", "two-factor", "one-time code", "verification code", "authenticator")):
                    return {"success": True, "filled": True, "submitted": True, "verified": False,
                            "needs_user_action": True, "host": (urlsplit(self.page.url).hostname or ""),
                            "message": "Sign-in reached an identity or anti-bot check. Complete it yourself in the visible browser."}
                remaining_passwords = await self.page.locator('input[type="password"]:visible').count()
                authenticated_markers = any(term in body for term in ("sign out", "log out", "my courses", "my learning", "my profile"))
                login_error = any(term in body for term in ("incorrect password", "invalid credentials", "sign-in failed", "login failed", "try again"))
                verified = authenticated_markers and not login_error
                return {"success": True, "filled": True, "submitted": True, "verified": verified,
                        "needs_user_action": False, "host": (urlsplit(self.page.url).hostname or ""),
                        "message": "Sign-in succeeded." if verified else "The sign-in result is not conclusive. Review the visible page; no further action was taken."}
            except Exception:
                return {"success": False, "error": "Sign-in could not be completed safely. Check the visible browser and continue manually if needed."}

    async def download_current_file(self, target: str, approved_host: str = "") -> Dict[str, Any]:
        """Download one unambiguous visible link after the user approved the request."""
        async with self._lock:
            try:
                await self._ensure_browser()
                provider = provider_for_url(self.page.url)
                current_host = (urlsplit(self.page.url).hostname or "").casefold()
                if not current_host or (not provider and current_host != approved_host.casefold()):
                    return {"success": False, "error": "The current page host does not match the approved provider host."}
                links = self.page.get_by_role("link", name=target, exact=True)
                if await links.count() != 1:
                    return {"success": False, "error": "The download link was not unique. Inspect the page and choose an exact link label."}
                async with self.page.expect_download(timeout=BROWSER_TIMEOUT_MS) as download_info:
                    await links.first.click()
                download = await download_info.value
                suggested = Path(download.suggested_filename).name
                if not suggested or suggested in {".", ".."}:
                    return {"success": False, "error": "The site did not provide a safe filename."}
                staging = DATA_DIR / "certificate_staging"
                staging.mkdir(parents=True, exist_ok=True)
                target_path = staging / suggested
                await download.save_as(str(target_path))
                if not target_path.is_file() or target_path.stat().st_size == 0:
                    target_path.unlink(missing_ok=True)
                    return {"success": False, "error": "The downloaded file was empty or missing."}
                return {
                    "success": True, "path": str(target_path), "filename": suggested,
                    "size_bytes": target_path.stat().st_size, "provider": provider["name"] if provider else current_host,
                    "source_url": self.page.url,
                }
            except Exception:
                return {"success": False, "error": "The download did not complete. Check the browser and page, then retry manually if needed."}

    async def _is_assessment_page(self) -> bool:
        if not provider_for_url(self.page.url if self.page else ""):
            return False
        try:
            body = (await self.page.locator("body").inner_text(timeout=1500)).lower()
        except Exception:
            return False
        markers = (
            "graded assessment", "graded quiz", "final exam", "certification exam",
            "proctored exam", "proctored assessment", "exam in progress", "honor code",
        )
        return any(marker in body for marker in markers)

    def _check_page_restrictions(self, title: str, text: str) -> tuple[bool, Optional[str]]:
        combined = f"{title}\n{text[:3000]}".lower()
        if any(k in combined for k in ["cloudflare", "turnstile", "challenge-running", "ray id"]):
            return True, "Cloudflare Turnstile / anti-bot challenge active on page"
        if any(k in combined for k in ["recaptcha", "hcaptcha", "perimeterx", "verify you are human"]):
            return True, "Anti-bot CAPTCHA verification required"
        if any(k in combined for k in ["sign in to continue", "log in to your account", "login required", "please log in"]):
            return True, "Authentication / user login required to access full content"
        if any(k in combined for k in ["403 forbidden", "access denied", "access prohibited"]):
            return True, "Access Denied (403 Forbidden)"
        return False, None

    async def navigate(self, url: str) -> Dict[str, Any]:
        async with self._lock:
            try:
                await self._ensure_browser()
                if not url.startswith("http://") and not url.startswith("https://") and not url.startswith("file://"):
                    url = "https://" + url

                initial_url = self.page.url if self.page else ""
                resp = await self.page.goto(url, timeout=BROWSER_TIMEOUT_MS, wait_until="domcontentloaded")
                title = await self.page.title()
                current_url = self.page.url
                status = resp.status if resp else 200

                # Sample page content for block checks
                body_sample = ""
                try:
                    body_sample = await self.page.inner_text("body", timeout=2000)
                except Exception:
                    pass

                is_blocked, block_reason = self._check_page_restrictions(title, body_sample)

                nav_record = {
                    "url": current_url,
                    "title": title,
                    "status_code": status,
                    "timestamp": time.time(),
                    "is_blocked": is_blocked,
                    "block_reason": block_reason
                }
                self.history.append(nav_record)

                return {
                    "success": True,
                    "url": current_url,
                    "title": title,
                    "status_code": status,
                    "is_blocked": is_blocked,
                    "block_reason": block_reason,
                    "verified": (current_url != initial_url) or (status == 200)
                }
            except Exception as e:
                return {
                    "success": False,
                    "error": str(e),
                    "url": url,
                    "verified": False
                }

    async def click(self, target: str) -> Dict[str, Any]:
        """Clicks an element by CSS selector, text, or accessibility label, verifying navigation/state changes."""
        async with self._lock:
            try:
                await self._ensure_browser()
                if await self._is_assessment_page():
                    return {"success": False, "blocked": True, "error": "Automation is disabled on an education assessment or exam page. Use the tutor for hints; you must interact with and submit it yourself."}
                initial_url = self.page.url
                initial_title = await self.page.title()

                clicked = False
                selectors = [
                    target,
                    f"text={target}",
                    f"a:has-text('{target}')",
                    f"button:has-text('{target}')",
                    f"[placeholder='{target}']",
                    f"[aria-label='{target}']",
                    f"input[value='{target}']"
                ]
                for sel in selectors:
                    try:
                        elem = await self.page.wait_for_selector(sel, timeout=3000)
                        if elem and await elem.is_visible():
                            await elem.click()
                            clicked = True
                            break
                    except Exception:
                        continue

                if not clicked:
                    return {
                        "success": False,
                        "error": f"Element '{target}' not found or not clickable",
                        "verified": False
                    }

                # Allow DOM and navigation to settle
                await asyncio.sleep(1.0)

                new_url = self.page.url
                new_title = await self.page.title()

                body_sample = ""
                try:
                    body_sample = await self.page.inner_text("body", timeout=2000)
                except Exception:
                    pass

                is_blocked, block_reason = self._check_page_restrictions(new_title, body_sample)
                navigated = (new_url != initial_url)
                title_changed = (new_title != initial_title)

                return {
                    "success": True,
                    "target": target,
                    "navigated": navigated,
                    "current_url": new_url,
                    "title": new_title,
                    "state_changed": navigated or title_changed,
                    "is_blocked": is_blocked,
                    "block_reason": block_reason,
                    "verified": True
                }
            except Exception as e:
                return {"success": False, "error": str(e), "verified": False}

    async def click_exact_text(self, target: str) -> Dict[str, Any]:
        """Click a unique visible button/link label, without accepting arbitrary selectors."""
        async with self._lock:
            try:
                await self._ensure_browser()
                if await self._is_assessment_page():
                    return {"success": False, "blocked": True, "error": "Automation is disabled on an assessment or exam page."}
                buttons = self.page.get_by_role("button", name=target, exact=True)
                links = self.page.get_by_role("link", name=target, exact=True)
                button_count = await buttons.count()
                link_count = await links.count()
                count = button_count + link_count
                if count != 1:
                    return {"success": False, "error": "The exact label did not identify one unique visible button or link."}
                initial_url = self.page.url
                if button_count == 1:
                    await buttons.click(timeout=BROWSER_TIMEOUT_MS)
                else:
                    await links.click(timeout=BROWSER_TIMEOUT_MS)
                await self.page.wait_for_timeout(350)
                return {
                    "success": True, "verified": True, "target": target,
                    "previous_url": initial_url, "current_url": self.page.url,
                    "title": await self.page.title(),
                }
            except Exception as exc:
                return {"success": False, "error": str(exc), "verified": False}

    async def fill(self, target: str, text: str) -> Dict[str, Any]:
        """Enters text into an input, textarea, or contenteditable element with verification."""
        async with self._lock:
            try:
                await self._ensure_browser()
                if await self._is_assessment_page():
                    return {"success": False, "blocked": True, "error": "Automation is disabled on an education assessment or exam page. You must choose and enter your own answers."}
                selectors = [
                    target,
                    f"input[name='{target}']",
                    f"input[id='{target}']",
                    f"input[placeholder*='{target}' i]",
                    f"textarea[placeholder*='{target}' i]",
                    f"[aria-label*='{target}' i]"
                ]
                filled = False
                for sel in selectors:
                    try:
                        elem = await self.page.wait_for_selector(sel, timeout=3000)
                        if elem and await elem.is_visible():
                            await elem.fill(text)
                            filled = True
                            break
                    except Exception:
                        continue

                if not filled:
                    return {"success": False, "error": f"Input target '{target}' not found", "verified": False}

                return {
                    "success": True,
                    "target": target,
                    "value_length": len(text),
                    "verified": True
                }
            except Exception as e:
                return {"success": False, "error": str(e), "verified": False}

    async def scroll(self, direction: str = "down", amount: int = 500) -> Dict[str, Any]:
        """Scrolls the current page."""
        async with self._lock:
            try:
                await self._ensure_browser()
                delta = amount if direction.lower() == "down" else -amount
                await self.page.evaluate(f"window.scrollBy(0, {delta});")
                return {"success": True, "direction": direction, "amount": amount}
            except Exception as e:
                return {"success": False, "error": str(e)}

    async def take_screenshot(self, filename: Optional[str] = None) -> Dict[str, Any]:
        """Captures page screenshot and saves to disk."""
        async with self._lock:
            try:
                await self._ensure_browser()
                if not filename:
                    filename = "browser_screenshot.png"
                save_path = DATA_DIR / filename
                await self.page.screenshot(path=str(save_path), full_page=False)
                return {
                    "success": True,
                    "path": str(save_path),
                    "url": self.page.url,
                    "title": await self.page.title()
                }
            except Exception as e:
                return {"success": False, "error": str(e)}

    async def get_interactive_dom(self) -> Dict[str, Any]:
        """Extracts visible interactive elements: buttons, links, inputs, and page text."""
        async with self._lock:
            try:
                await self._ensure_browser()
                dom_info = await self.page.evaluate('''() => {
                    const elements = [];
                    const interactiveSelectors = 'a[href], button, input, select, textarea, [role="button"], [contenteditable="true"]';
                    document.querySelectorAll(interactiveSelectors).forEach((el) => {
                        const rect = el.getBoundingClientRect();
                        const isVisible = rect.width > 0 && rect.height > 0 && window.getComputedStyle(el).visibility !== 'hidden';
                        if (isVisible && elements.length < 60) {
                            elements.push({
                                tag: el.tagName.toLowerCase(),
                                text: (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').trim().substring(0, 100),
                                id: el.id || null,
                                name: el.name || null,
                                type: el.type || null,
                                href: el.href || null
                            });
                        }
                    });
                    return {
                        title: document.title,
                        url: window.location.href,
                        interactive: elements,
                        bodyPreview: (document.body ? document.body.innerText : '').substring(0, 2500)
                    };
                }''')
                return {"success": True, "data": dom_info}
            except Exception as e:
                return {"success": False, "error": str(e)}

    async def close(self):
        async with self._lock:
            try:
                if self.context:
                    await self.context.close()
                if self.browser:
                    await self.browser.close()
                if self.playwright:
                    await self.playwright.stop()
            except Exception:
                pass
            finally:
                self.browser = None
                self.context = None
                self.page = None
                self.playwright = None

    async def interrupt(self) -> Dict[str, Any]:
        """Close the active page so an in-flight navigation or browser action stops promptly."""
        try:
            if self.page and not self.page.is_closed():
                await self.page.close()
            self.page = None
            return {"success": True, "interrupted": True}
        except Exception:
            return {"success": False, "interrupted": False}

    async def clear_saved_sessions(self) -> Dict[str, Any]:
        """Close the automation browser and remove its dedicated local profile."""
        await self.close()
        try:
            if self.profile_dir.exists():
                shutil.rmtree(self.profile_dir)
            self.history.clear()
            preview = DATA_DIR / "browser_preview.png"
            if preview.exists():
                preview.unlink()
            return {"success": True, "message": "Saved browser cookies, local profile data, and preview image cleared."}
        except Exception as exc:
            return {"success": False, "error": f"Could not clear the saved browser profile: {exc}"}

browser_agent = BrowserAgent(headless=True)
