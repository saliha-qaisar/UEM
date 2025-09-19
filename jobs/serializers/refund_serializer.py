from rest_framework import serializers
from jobs.models import Refund, RefundItem, RefundItemInstance


class RefundItemInstanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = RefundItemInstance
        fields = "__all__"


class RefundItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = RefundItem
        fields = "__all__"


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = "__all__"

    def save(self, **kwargs):
        print("called")
        user = self.context["request"].user
        print(self.context)
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        print("called")
        print(user)
        instance = Refund(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance
