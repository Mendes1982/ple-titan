# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""BIM & IFC Geometry and Model Generation Toolkit."""

from __future__ import annotations

import datetime
import os
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BimEntity:
    entity_id: int
    entity_type: str
    attributes: list[str]

    def to_step_line(self) -> str:
        attrs = ", ".join(self.attributes)
        return f"#{self.entity_id}={self.entity_type}({attrs});"


class PureIfcBuilder:
    """Pure Python IFC4 Step-File Generator for structural envelopes and site layouts."""

    def __init__(self, project_name: str = "PLE_Titan_Project"):
        self.project_name = project_name
        self.next_id = 1
        self.entities: list[BimEntity] = []

    def _alloc_id(self) -> int:
        eid = self.next_id
        self.next_id += 1
        return eid

    def add_entity(self, entity_type: str, *attrs: str) -> int:
        eid = self._alloc_id()
        self.entities.append(BimEntity(eid, entity_type, list(attrs)))
        return eid

    def generate_ifc_content(self) -> str:
        now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        header = f"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('{self.project_name}.ifc','{now_str}',('PLE Titan AI Agent'),('Gold Diamond Studios'),'PLE-Titan IFC Engine','PureIfcBuilder 1.0','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
"""
        body = "\n".join(e.to_step_line() for e in self.entities)
        footer = "\nENDSEC;\nEND-ISO-10303-21;\n"
        return header + body + footer


def validate_ifc_syntax(content_or_path: str) -> dict[str, Any]:
    """Validates basic IFC ISO-10303-21 syntax integrity."""
    raw = content_or_path
    if os.path.isfile(content_or_path):
        with open(content_or_path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()

    errors = []
    if "ISO-10303-21;" not in raw:
        errors.append("Missing ISO-10303-21 header declaration")
    if "HEADER;" not in raw or "ENDSEC;" not in raw:
        errors.append("Malformed HEADER section")
    if "DATA;" not in raw:
        errors.append("Missing DATA section")
    if "END-ISO-10303-21;" not in raw:
        errors.append("Missing END-ISO-10303-21 terminator")

    entity_matches = re.findall(r"#(\d+)\s*=\s*([A-Z0-9_]+)\(", raw)
    
    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "entity_count": len(entity_matches),
        "entities_found": list(set(e[1] for e in entity_matches[:30])),
    }
