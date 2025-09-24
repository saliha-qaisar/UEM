import json
from rest_framework import serializers


import json
from rest_framework import serializers


def parse_skill_set(skill_set):
    """
    Parses and validates the skill_set input.

    :param skill_set: A JSON string or list of integers representing skill IDs.
    :return: A validated list of skill IDs.
    :raises ValidationError: If the format is invalid.
    """

    if isinstance(skill_set, str):
        try:
            skill_set = json.loads(skill_set)
        except json.JSONDecodeError:
            # Fallback: try comma-separated string like "1,2,3"
            skill_set = [s.strip() for s in skill_set.split(",") if s.strip()]

    if not isinstance(skill_set, list):
        raise serializers.ValidationError(
            {"skill_set": "Expected a list of integer IDs."}
        )

    try:
        skill_set = [int(i) for i in skill_set]
    except (TypeError, ValueError):
        raise serializers.ValidationError(
            {"skill_set": "All skill IDs must be integers."}
        )

    return skill_set
