import django_filters

from users.models import Skill


class SkillFilter(django_filters.FilterSet):
    name = django_filters.BaseInFilter(lookup_expr="in")

    class Meta:
        model = Skill
        fields = ["name"]
