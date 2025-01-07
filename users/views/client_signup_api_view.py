from rest_framework import status
from rest_framework.response import Response
from rest_framework.generics import CreateAPIView
from users.serializers import ClientSerializer


class ClientSignupAPIView(CreateAPIView):
    """
    View for creating a new client.
    """

    serializer_class = ClientSerializer

    def perform_create(self, serializer):
        """
        Save a new client instance and generate JWT tokens for the client.

        Args:
            serializer (ClientSerializer): The serializer instance containing
            the validated client data.

        Sets:
            self.tokens (dict): A dictionary containing 'refresh' and 'access'
            JWT tokens for the newly created client.
        """
        client = serializer.save()
        client.save()

    def create(self, request, *args, **kwargs):
        """
        Handle the creation of a new client and attach JWT tokens to the response.

        Args:
            request (Request): The request object containing the client data.
            *args: Additional positional arguments.
            **kwargs: Additional keyword arguments.

        Returns:
            Response: A response object with the created client data and JWT tokens.
        """
        try:
            response = super().create(request, *args, **kwargs)

            return Response(
                {"message": "Account has been created successfully"},
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:

            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
