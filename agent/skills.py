"""Load local, inspectable skill packs and route relevant skills into agent runs."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills"
AVAILABLE_TOOLS = frozenset({
    "web_search", "scrape_url", "research_topic",
    "browser_navigate", "browser_click", "browser_fill", "browser_screenshot", "browser_get_dom", "browser_scroll",
    "screen_capture", "screen_ocr", "desktop_click", "desktop_type", "desktop_hotkey", "get_active_window",
    "read_document", "create_document", "generate_spreadsheet", "generate_presentation", "generate_report",
    "execute_sandbox_code", "store_fact", "list_memory",
})


@dataclass(frozen=True)
class Skill:
    name: str
    title: str
    description: str
    triggers: tuple[str, ...]
    tools: tuple[str, ...]
    instructions: str

    def public_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "triggers": list(self.triggers),
            "tools": list(self.tools),
        }


class SkillRegistry:
    """Registry for user-editable `skills/<name>/SKILL.md` packages."""

    def __init__(self, root: Path = SKILLS_DIR):
        self.root = Path(root)
        self.skills: dict[str, Skill] = {}
        self.load_errors: list[str] = []
        self.reload()

    def reload(self) -> None:
        loaded: dict[str, Skill] = {}
        errors: list[str] = []
        if self.root.is_dir():
            for folder in sorted(p for p in self.root.iterdir() if p.is_dir()):
                manifest_path = folder / "manifest.json"
                instructions_path = folder / "SKILL.md"
                try:
                    meta = json.loads(manifest_path.read_text(encoding="utf-8"))
                    name = str(meta["name"]).strip().lower()
                    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
                        raise ValueError("invalid skill name")
                    if name != folder.name:
                        raise ValueError("folder name must match manifest name")
                    tools = tuple(str(t) for t in meta.get("tools", []))
                    unknown = sorted(set(tools) - AVAILABLE_TOOLS)
                    if unknown:
                        raise ValueError(f"unknown tools: {', '.join(unknown)}")
                    body = instructions_path.read_text(encoding="utf-8").strip()
                    if not body:
                        raise ValueError("SKILL.md is empty")
                    loaded[name] = Skill(
                        name=name,
                        title=str(meta.get("title", name.replace("-", " ").title())),
                        description=str(meta.get("description", "")),
                        triggers=tuple(str(x).strip() for x in meta.get("triggers", []) if str(x).strip()),
                        tools=tools,
                        instructions=body[:8000],
                    )
                except Exception as exc:
                    errors.append(f"{folder.name}: {exc}")
        self.skills = loaded
        self.load_errors = errors

    @staticmethod
    def _normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9+#]+", " ", value.lower()).strip()

    @classmethod
    def _trigger_matches(cls, normalized_prompt: str, trigger: str) -> bool:
        normalized = cls._normalize(trigger)
        if not normalized:
            return False
        candidates = {normalized}
        words = normalized.split()
        last = words[-1]
        if last.endswith("ies") and len(last) > 4:
            candidates.add(" ".join(words[:-1] + [last[:-3] + "y"]))
        elif last.endswith("s") and len(last) > 3:
            candidates.add(" ".join(words[:-1] + [last[:-1]]))
        elif last.endswith("y") and len(last) > 2:
            candidates.add(" ".join(words[:-1] + [last[:-1] + "ies"]))
        else:
            candidates.add(normalized + "s")
        return any(f" {candidate} " in normalized_prompt for candidate in candidates)

    def select(self, prompt: str, limit: int = 4) -> list[Skill]:
        """Select by explicit `/skill` command or matching natural-language triggers."""
        explicit = re.match(r"^\s*/(?:skill\s+)?([a-z0-9_-]+)\b", prompt, re.I)
        if explicit:
            chosen = self.skills.get(explicit.group(1).lower())
            return [chosen] if chosen else []

        normalized = f" {self._normalize(prompt)} "
        ranked: list[tuple[int, Skill]] = []
        for skill in self.skills.values():
            matches = [t for t in skill.triggers if self._trigger_matches(normalized, t)]
            if matches:
                # Longer phrases are more specific and sort before broad matches.
                ranked.append((sum(len(self._normalize(t)) for t in matches), skill))
        ranked.sort(key=lambda row: (-row[0], row[1].name))
        return [skill for _, skill in ranked[:limit]]

    @staticmethod
    def allowed_tools(skills: list[Skill]) -> frozenset[str]:
        return frozenset(tool for skill in skills for tool in skill.tools)

    @staticmethod
    def skill_instructions(skills: list[Skill], max_chars: int = 16000) -> str:
        if not skills:
            return "No specialist skill was activated for this message. Use the catalog and task context to choose the existing tools only when needed."
        sections = [f"## {skill.title}\n{skill.instructions}" for skill in skills]
        return "\n\n".join(sections)[:max_chars]

    def catalog(self) -> list[dict[str, Any]]:
        return [self.skills[name].public_info() for name in sorted(self.skills)]

    def catalog_prompt(self) -> str:
        return "\n".join(
            f"- /{item['name']} — {item['description']}"
            for item in self.catalog()
        ) or "- No skill packs are installed."


skill_registry = SkillRegistry()
