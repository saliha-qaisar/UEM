from rest_framework import serializers
from users.models import ContractClient, Contract, ContractServices, ContractPayment


class ContractClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractClient
        fields = "__all__"


class ContractSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contract
        fields = "__all__"


class ContractServicesSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractServices
        fields = "__all__"


class ContractPaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractPayment
        fields = "__all__"
