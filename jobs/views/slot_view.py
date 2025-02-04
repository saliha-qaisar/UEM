from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from jobs.models import Slot
from jobs.serializers import SlotSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class SlotViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Slot.objects.all()
    serializer_class = SlotSerializer

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter  by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = Slot.objects.all()

        for field, value in request.query_params.items():
            if hasattr(Slot, field):
                queryset = queryset.filter(**{field: value})

        serializer = SlotSerializer(queryset, many=True)
        return Response(serializer.data)
