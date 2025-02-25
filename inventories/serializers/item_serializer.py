from rest_framework import serializers
from inventories.models import Item
from users.serializers import SkillSerializer
from users.models import Skill
from inventories.utils import parse_skill_set


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model including skill_set.
    """

    skill_set = SkillSerializer(many=True, read_only=True)
    skill_set = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Item
        fields = "__all__"

    def create(self, validated_data):
        """
        Creates an Item instance with skill_set handling.
        """
        skill_set = validated_data.pop("skill_set", [])

        item = Item.objects.create(**validated_data)
        skill_set = parse_skill_set(skill_set) if skill_set else []
        if skill_set:
            skills = Skill.objects.filter(id__in=skill_set)
            item.skill_set.set(skills)
        return item

    def update(self, instance, validated_data):
        """
        Updates an existing Item instance with skill_set handling.
        """
        skill_set = validated_data.pop("skill_set", None)
        instance = super().update(instance, validated_data)
        skill_set = parse_skill_set(skill_set) if skill_set else []
        if skill_set:
            skills = Skill.objects.filter(id__in=skill_set)
            instance.skill_set.set(skills)
        return instance
