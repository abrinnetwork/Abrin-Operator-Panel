import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

EXTENSION = re.compile(r"[0-9]{2,8}\Z")
IDENTIFIER = re.compile(r"[a-zA-Z0-9_.-]{1,80}\Z")


@dataclass
class Settings:
    demo: bool = False
    public_url: str = "https://panel.example.com"
    database: str = "data/abrin.sqlite3"
    inventory_file: str = ""
    ami_host: str = "127.0.0.1"
    ami_port: int = 5038
    ami_user: str = "abrin_panel"
    ami_secret: str = field(default="", repr=False)
    ami_tls: bool = False
    ami_ca: str = ""
    poll_interval: float = 3.0
    controls_enabled: bool = False
    session_idle: int = 1800
    session_lifetime: int = 28800
    extensions: list = field(default_factory=list)
    trunks: list = field(default_factory=list)

    @classmethod
    def from_env(cls):
        def flag(name):
            return os.getenv(name, "false").lower() == "true"

        cfg = cls(
            demo=flag("ABRIN_DEMO"),
            public_url=os.getenv("ABRIN_PUBLIC_URL", "https://panel.example.com").rstrip("/"),
            database=os.getenv("ABRIN_DATABASE", "data/abrin.sqlite3"),
            inventory_file=os.getenv("ABRIN_INVENTORY", ""),
            ami_host=os.getenv("ABRIN_AMI_HOST", "127.0.0.1"),
            ami_port=int(os.getenv("ABRIN_AMI_PORT", "5038")),
            ami_user=os.getenv("ABRIN_AMI_USER", "abrin_panel"),
            ami_secret=os.getenv("ABRIN_AMI_SECRET", ""),
            ami_tls=flag("ABRIN_AMI_TLS"),
            ami_ca=os.getenv("ABRIN_AMI_CA", ""),
            poll_interval=float(os.getenv("ABRIN_POLL_INTERVAL", "3")),
            controls_enabled=flag("ABRIN_CONTROLS"),
        )
        cfg.validate()
        return cfg

    def validate(self):
        u = urlsplit(self.public_url)
        if not u.hostname or u.username or u.password or u.path not in ("", "/") or u.query or u.fragment:
            raise ValueError("ABRIN_PUBLIC_URL must be an origin, without path or credentials")
        if u.scheme != "https" and not (self.demo and u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1")):
            raise ValueError("HTTPS is required; HTTP is only permitted for a local demo")
        if not 2 <= self.poll_interval <= 60 or not 1 <= self.ami_port <= 65535:
            raise ValueError("Invalid poll interval or AMI port")
        if not self.demo and not self.ami_secret:
            raise ValueError("Set ABRIN_AMI_SECRET for live mode")
        if not self.demo and self.ami_host not in ("127.0.0.1", "::1", "localhost") and not self.ami_tls:
            raise ValueError("Remote AMI requires verified TLS")
        if self.inventory_file:
            inventory = json.loads(Path(self.inventory_file).read_text(encoding="utf-8"))
            if not isinstance(inventory, dict):
                raise ValueError("Inventory must be a JSON object")
            self.extensions = inventory.get("extensions", [])
            self.trunks = inventory.get("trunks", [])
        if not isinstance(self.extensions, list) or not isinstance(self.trunks, list) or len(self.extensions) > 2000 or len(self.trunks) > 200:
            raise ValueError("Invalid or oversized inventory")
        seen = set()
        for item in self.extensions:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise ValueError("Invalid inventory entry")
            if not EXTENSION.fullmatch(item.get("id", "")) or item["id"] in seen:
                raise ValueError("Inventory extensions must be unique numeric identifiers")
            if item.get("technology", "PJSIP") not in ("PJSIP", "SIP"):
                raise ValueError("Unsupported extension technology")
            for key, limit in (("name", 128), ("group", 64)):
                if key in item and (not isinstance(item[key], str) or not 1 <= len(item[key]) <= limit):
                    raise ValueError("Invalid inventory label")
            seen.add(item["id"])
        for item in self.trunks:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not IDENTIFIER.fullmatch(item.get("id", "")):
                raise ValueError("Invalid trunk identifier")
            if "name" in item and (not isinstance(item["name"], str) or not 1 <= len(item["name"]) <= 128):
                raise ValueError("Invalid trunk label")
            if item.get("technology", "PJSIP") not in ("PJSIP", "SIP"):
                raise ValueError("Unsupported trunk technology")
        if self.controls_enabled and not self.extensions:
            raise ValueError("Live controls require an explicit extension inventory")
        return self

    @property
    def secure_cookie(self):
        return self.public_url.startswith("https://")
