"""Application settings."""
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    service_name: str = "TACTIQ API"
    version: str = "1.0.0"
    api_prefix: str = "/api/v1"

    @classmethod
    def from_environment(cls):
        return cls(service_name=os.environ.get("TACTIQ_SERVICE_NAME", "TACTIQ API"))
