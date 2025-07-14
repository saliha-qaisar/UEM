from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from jobs.models import Attachment
from jobs.serializers import AttachmentSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class AttachmentViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Attachment.objects.all()
    serializer_class = AttachmentSerializer
