from rest_framework import generics, status

from rest_framework.authentication import (
    BasicAuthentication,
    SessionAuthentication,
)

from rest_framework.decorators import (
    api_view,
    permission_classes,
)

from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
    SAFE_METHODS,
)

from rest_framework.response import Response

from .models import Junction
from .serializers import JunctionSerializer
from .manual_permissions import IsManualOperator


@api_view(["GET"])
@permission_classes([AllowAny])
def api_status(request):

    return Response(
        {
            "status": "success",
            "message": (
                "Factory Traffic & Bay Interlock API is running"
            ),
            "version": "1.0.0",
        },
        status=status.HTTP_200_OK,
    )


class JunctionAccessMixin:

    authentication_classes = [
        BasicAuthentication,
        SessionAuthentication,
    ]

    def get_permissions(self):

        if self.request.method in SAFE_METHODS:

            return [
                IsAuthenticated(),
            ]

        return [
            IsAuthenticated(),
            IsManualOperator(),
        ]


class JunctionListCreateAPIView(
    JunctionAccessMixin,
    generics.ListCreateAPIView,
):

    queryset = Junction.objects.select_related(
        "state",
    ).all()

    serializer_class = JunctionSerializer


class JunctionDetailAPIView(
    JunctionAccessMixin,
    generics.RetrieveUpdateAPIView,
):

    queryset = Junction.objects.select_related(
        "state",
    ).all()

    serializer_class = JunctionSerializer

    http_method_names = [
        "get",
        "put",
        "patch",
        "head",
        "options",
    ]
