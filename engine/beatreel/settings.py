"""Preferenze dell'utente, salvate sul suo computer."""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, field_validator

from . import paths


class Settings(BaseModel):
    handle: str = ""  # @profilo
    producer: str = ""
    link: str = ""
    hashtags: str = "typebeat beatmaker producer"
    color: str = "#ffffff"
    layout: str = "full"
    output: str = ""
    configured: bool = False

    @field_validator("handle")
    @classmethod
    def _handle(cls, value: str) -> str:
        value = re.sub(r"^https?://(www\.)?instagram\.com/", "", value.strip(), flags=re.I).strip("/@ ")
        return f"@{value}" if value else ""

    @field_validator("color")
    @classmethod
    def _color(cls, value: str) -> str:
        return value if re.fullmatch(r"#[0-9a-fA-F]{6}", value) else "#ffffff"

    @field_validator("layout")
    @classmethod
    def _layout(cls, value: str) -> str:
        return value if value in ("full", "crop") else "full"


def _file():
    return paths.data_dir() / "settings.json"


def load() -> Settings:
    try:
        settings = Settings(**json.loads(_file().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        settings = Settings()
    settings.output = settings.output or str(paths.default_output_dir())
    return settings


def save(settings: Settings) -> Settings:
    settings.output = settings.output or str(paths.default_output_dir())
    _file().write_text(settings.model_dump_json(indent=1), encoding="utf-8")
    return settings
