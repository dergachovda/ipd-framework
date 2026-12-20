"""Configuration loading and validation for .ipd/config.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath

from ipd import SCHEMA_VERSION
from ipd.errors import EXIT_CONFLICT, EXIT_IO, IpdError

CONFIG_REL = Path(".ipd/config.json")
VALID_STORAGE_MODES = ("committed", "local")
VALID_LAYOUTS = ("staged", "legacy")
DEFAULT_LAYOUT = "staged"
LEGACY_LAYOUT = "legacy"
STAGED_SUBDIRS = (
    ".ipd/00_raws",
    ".ipd/10_ideas",
    ".ipd/20_plans",
    ".ipd/30_decisions",
    ".ipd/40_docs",
)
LEGACY_SUBDIRS = (".ipd/ideas", ".ipd/plans")
LEGACY_MIGRATION_SOURCES = (
    ".ipd/raw",
    ".ipd/raws",
    ".ipd/ideas",
    ".ipd/plans",
    ".ipd/docs",
)
LEGACY_DIR_MOVES = (
    (".ipd/raw", ".ipd/00_raws"),
    (".ipd/raws", ".ipd/00_raws"),
    (".ipd/ideas", ".ipd/10_ideas"),
    (".ipd/plans", ".ipd/20_plans"),
    (".ipd/docs", ".ipd/40_docs"),
)


@dataclass
class IpdConfig:
    """Schema for .ipd/config.json."""

    schema_version: int = SCHEMA_VERSION
    adr_dir: str = "docs/adr"
    storage_mode: str = "local"
    layout: str = DEFAULT_LAYOUT

    @property
    def is_staged(self) -> bool:
        return self.layout == DEFAULT_LAYOUT

    @property
    def ideas_rel(self) -> str:
        return ".ipd/10_ideas" if self.is_staged else ".ipd/ideas"

    @property
    def plans_rel(self) -> str:
        return ".ipd/20_plans" if self.is_staged else ".ipd/plans"

    @property
    def raws_rel(self) -> str | None:
        return ".ipd/00_raws" if self.is_staged else None

    @property
    def decisions_rel(self) -> str | None:
        return ".ipd/30_decisions" if self.is_staged else None

    @property
    def docs_rel(self) -> str | None:
        return ".ipd/40_docs" if self.is_staged else None

    @property
    def required_subdirs(self) -> tuple[str, ...]:
        return STAGED_SUBDIRS if self.is_staged else LEGACY_SUBDIRS

    def ideas_dir(self, repo: Path) -> Path:
        return repo / self.ideas_rel

    def plans_dir(self, repo: Path) -> Path:
        return repo / self.plans_rel

    def raws_dir(self, repo: Path) -> Path | None:
        return repo / self.raws_rel if self.raws_rel else None

    def decisions_dir(self, repo: Path) -> Path | None:
        return repo / self.decisions_rel if self.decisions_rel else None

    def docs_dir(self, repo: Path) -> Path | None:
        return repo / self.docs_rel if self.docs_rel else None


def normalize_adr_dir(raw: str) -> str:
    """Validate and POSIX-normalize a relative ADR directory path."""
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned:
        raise IpdError("INVALID_ARGS", "adr_dir cannot be empty", EXIT_CONFLICT)
    pure = PurePosixPath(cleaned)
    if pure.is_absolute() or ".." in pure.parts or (len(cleaned) >= 2 and cleaned[1] == ":"):
        raise IpdError("INVALID_ARGS", f"adr_dir must be a relative path inside repo: '{raw}'", EXIT_CONFLICT)
    normalized = pure.as_posix().rstrip("/")
    if not normalized or normalized == ".":
        raise IpdError("INVALID_ARGS", f"Invalid adr_dir '{raw}'", EXIT_CONFLICT)
    return normalized


def load_config(repo: Path) -> IpdConfig:
    """Load and validate .ipd/config.json from repo."""
    cfg_path = repo / CONFIG_REL
    if not cfg_path.exists():
        raise IpdError("NOT_INITIALIZED", f"Missing {CONFIG_REL.as_posix()}; run 'ipd init' first", EXIT_CONFLICT)
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IpdError("INVALID_CONFIG", f"Failed to parse {CONFIG_REL.as_posix()}: {exc}", EXIT_IO) from exc

    if not isinstance(raw, dict):
        raise IpdError("INVALID_CONFIG", f"{CONFIG_REL.as_posix()} must be a JSON object", EXIT_IO)

    schema_version = raw.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise IpdError(
            "INVALID_CONFIG",
            f"Unsupported schema_version {schema_version!r}; expected {SCHEMA_VERSION}",
            EXIT_IO,
        )

    storage_mode = raw.get("storage_mode", "local")
    if storage_mode not in VALID_STORAGE_MODES:
        raise IpdError(
            "INVALID_CONFIG",
            f"Invalid storage_mode {storage_mode!r}; expected one of {VALID_STORAGE_MODES}",
            EXIT_IO,
        )

    adr_dir_raw = raw.get("adr_dir")
    if not isinstance(adr_dir_raw, str):
        raise IpdError("INVALID_CONFIG", "adr_dir must be a string", EXIT_IO)
    try:
        adr_dir = normalize_adr_dir(adr_dir_raw)
    except IpdError as exc:
        raise IpdError("INVALID_CONFIG", exc.message, EXIT_IO) from exc

    layout = raw.get("layout", LEGACY_LAYOUT)
    if layout not in VALID_LAYOUTS:
        raise IpdError(
            "INVALID_CONFIG",
            f"Invalid layout {layout!r}; expected one of {VALID_LAYOUTS}",
            EXIT_IO,
        )

    return IpdConfig(
        schema_version=schema_version,
        adr_dir=adr_dir,
        storage_mode=storage_mode,
        layout=layout,
    )


def save_config(repo: Path, cfg: IpdConfig) -> None:
    """Write .ipd/config.json deterministically."""
    cfg_path = repo / CONFIG_REL
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2) + "\n", encoding="utf-8")
