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
            raise serializers.ValidationError(
                {"skill_set": "Invalid format. Expected a list of integers."}
            )

    if not isinstance(skill_set, list) or not all(
        isinstance(i, int) for i in skill_set
    ):
        raise serializers.ValidationError(
            {"skill_set": "Expected a list of integer IDs."}
        )

    return skill_set
