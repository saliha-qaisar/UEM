from rest_framework import status
from rest_framework.response import Response


def handle_serializer(serializer_class, data, save_instance=False):
    """
    Utility function to handle serializer validation and response.
    
    Args:
        serializer_class: The serializer class to be used.
        data: The data to be serialized.
        save_instance: Whether to call `save()` on the serializer (default is False).
        
    Returns:
        Response object with appropriate status and data.
    """
    try:
        serializer = serializer_class(data=data)
        if serializer.is_valid(raise_exception=True):
            if save_instance:
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.validated_data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
