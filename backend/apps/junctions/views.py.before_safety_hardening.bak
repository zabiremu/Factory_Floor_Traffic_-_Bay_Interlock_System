
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status, generics

from .models import Junction
from .serializers import JunctionSerializer


# API Health Check
@api_view(["GET"])
def api_status(request):
    return Response(
        {
            "status": "success",
            "message": "Factory Traffic & Bay Interlock API is running",
            "version": "1.0.0",
        },
        status=status.HTTP_200_OK,
    )


# List all Junctions and Create a new Junction
class JunctionListCreateAPIView(generics.ListCreateAPIView):

    queryset = Junction.objects.all()

    serializer_class = JunctionSerializer


# Retrieve, Update and Delete a Junction
class JunctionDetailAPIView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Junction.objects.all()

    serializer_class = JunctionSerializer
