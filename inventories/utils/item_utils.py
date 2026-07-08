import json
from rest_framework import serializers


import json
from rest_framework import serializers


import json
from rest_framework import serializers


def parse_skill_set(skill_set):
    """
    Parses and validates the skill_set input.
    Handles cases like:
      - "[5,6]"
      - ['[5,6]']
      - "5,6"
      - [5,6]
      - []
    Always returns a clean list of integers.
    """

    if not skill_set:
        return []

    # Case 1: If it's already a list of ints (or strings)
    if isinstance(skill_set, list):
        # But handle weird case like ['[5,6]']
        if (
            len(skill_set) == 1
            and isinstance(skill_set[0], str)
            and skill_set[0].startswith("[")
        ):
            try:
                skill_set = json.loads(skill_set[0])
            except json.JSONDecodeError:
                pass  # Will fall through to other parsing below
        # Otherwise, assume it's just ["5","6"] or [5,6]

    # Case 2: If it's a string
    elif isinstance(skill_set, str):
        s = skill_set.strip()

        if not s:
            return []

        # Try to load as JSON
        try:
            skill_set = json.loads(s)
        except json.JSONDecodeError:
            # Try fallback: "5,6"
            skill_set = [part.strip() for part in s.split(",") if part.strip()]

    # At this point, skill_set should be list-like
    if not isinstance(skill_set, list):
        raise serializers.ValidationError(
            {
                "skill_set": f"Expected a list of integer IDs, got {type(skill_set).__name__}"
            }
        )

    # Filter and validate ints
    cleaned = []
    for i, val in enumerate(skill_set):
        try:
            cleaned.append(int(val))
        except (TypeError, ValueError):
            raise serializers.ValidationError(
                {
                    "skill_set": f"Invalid skill ID at position {i}: '{val}' (type: {type(val).__name__}). All skill IDs must be integers."
                }
            )

    return cleaned
