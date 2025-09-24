from rest_framework import serializers
from inventories.models import Item
from users.serializers import SkillSerializer
from users.models import Skill
from inventories.utils import parse_skill_set
from inventories.serializers.batch_serializer import BatchSerializer
from inventories.serializers.item_category_serializer import ItemCategorySerializer


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model including skill_set, associated batches, and total quantity.
    """

    skill_set_details = SkillSerializer(source="skill_set", many=True, read_only=True)
    skill_set = serializers.CharField(write_only=True, required=False)
    batches = BatchSerializer(many=True, read_only=True)
    quantity = serializers.SerializerMethodField()
    barcode = serializers.CharField(read_only=True)
    price = serializers.SerializerMethodField()
    image = serializers.CharField(required=False, allow_null=True)

    class Meta:
        model = Item
        fields = "__all__"

    def get_quantity(self, obj):
        """
        Returns the total quantity available across all batches for this item.
        """
        return sum(batch.quantity for batch in obj.batches.all())

    def get_price(self, obj):
        """
        Returns the selling price according to the latest batch
        """
        if obj.batches.count() == 0:
            return 0
        purchase_price = obj.batches.first().purchase_price
        markup = obj.batches.first().markup
        sale_price = purchase_price * (markup / 100) + purchase_price
        return sale_price

    def create(self, validated_data):
        """
        Creates an Item instance with skill_set handling.
        """
        skill_set = validated_data.pop("skill_set", None)
        item = Item.objects.create(**validated_data)
        print(f"Skills in staging: {skill_set}")
        skill_set = parse_skill_set(skill_set) if skill_set else []
        print(f"Skills after parsing in staging:{skill_set}")
        if skill_set:
            skills = Skill.objects.filter(id__in=skill_set)
            item.skill_set.set(skills)
        return item

    def update(self, instance, validated_data):
        """
        Updates an existing Item instance with ski handling.
        """

        skill_set = validated_data.pop("skill_set", None)
        instance = super().update(instance, validated_data)
        skill_set = parse_skill_set(skill_set) if skill_set else []
        if skill_set:
            skills = Skill.objects.filter(id__in=skill_set)
            instance.skill_set.set(skills)
        return instance

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["category"] = ItemCategorySerializer(instance.category).data
        return representation


class ItemBasicSerializer(serializers.ModelSerializer):
    """
    Serializer for the Item model including skill_set, associated batches, and total quantity.
    """

    quantity = serializers.SerializerMethodField()
    barcode = serializers.CharField(read_only=True)
    price = serializers.SerializerMethodField()

    class Meta:
        model = Item
        fields = [
            "id",
            "name",
            "description",
            "category",
            "quantity",
            "barcode",
            "price",
            "image",
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["category"] = ItemCategorySerializer(instance.category).data
        return representation

    def get_quantity(self, obj):
        """
        Returns the total quantity available across all batches for this item.
        """
        return sum(batch.quantity for batch in obj.batches.all())

    def get_price(self, obj):
        """
        Returns the total quantity available across all batches for this item.
        """
        purchase_price = obj.batches.first().purchase_price
        markup = obj.batches.first().markup
        sale_price = purchase_price * (markup / 100) + purchase_price
        return sale_price
