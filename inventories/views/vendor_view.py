from rest_framework import viewsets
from inventories.models import Vendor
from inventories.serializers import VendorSerializer


class VendorViewSet(viewsets.ModelViewSet):
    queryset = Vendor.objects.all()
    serializer_class = VendorSerializer
