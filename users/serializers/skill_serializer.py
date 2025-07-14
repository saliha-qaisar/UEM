from rest_framework import serializers

from users.models import Skill


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = "__all__"

    def validate_name(self, value):
        if Skill.objects.filter(name=value).exists():
            raise serializers.ValidationError(
                "A skillset with this name already exists"
            )
        return value
