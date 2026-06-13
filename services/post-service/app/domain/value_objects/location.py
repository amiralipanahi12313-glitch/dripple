"""
Location Value Object
"""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Location:
    """Immutable location value object."""

    name: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    def __post_init__(self):
        """Validate coordinates."""
        if self.latitude is not None and (self.latitude < -90 or self.latitude > 90):
            raise ValueError("Latitude must be between -90 and 90")
        if self.longitude is not None and (self.longitude < -180 or self.longitude > 180):
            raise ValueError("Longitude must be between -180 and 180")

    @property
    def has_coordinates(self) -> bool:
        return self.latitude is not None and self.longitude is not None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude
        }
