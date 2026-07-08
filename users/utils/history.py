from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class History:
    """Class to represent history of an employee."""

    id: int
    start_date: datetime
    end_date: datetime = None

    def to_dict(self):
        """
        Converts the History object to a dictionary.

        Returns:
            dict: A dictionary with fields {
                "id": int,
                "start_date": str (ISO format date string),
                "end_date": str (ISO format date string) or None
            }
        """
        return {
            "id": self.id,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat() if self.end_date else None,
        }

    @classmethod
    def get_object_from_dict(cls, data):
        """
        Creates a History object from a dictionary.

        Args:
            data (dict): Dictionary with structure {
                "id": int,
                "start_date": str (ISO format date string),
                "end_date": str (ISO format date string) or None
            }

        Returns:
            History: A History object.
        """
        return cls(
            id=data.get("id", None),
            start_date=datetime.fromisoformat(data.get("start_date", None)),
            end_date=(
                datetime.fromisoformat(data["end_date"]) if data["end_date"] else None
            ),
        )

    @classmethod
    def default_history(cls):
        """
        Returns the default structure for history fields.
        """
        return {"current": None, "previous": []}
