from rest_framework.viewsets import ReadOnlyModelViewSet

from rest_framework.authentication import (
    BasicAuthentication,
    SessionAuthentication,
)

from rest_framework.permissions import IsAuthenticated

from .models import AuditLog
from .serializers import AuditLogSerializer
from .permissions import CanViewAuditHistory
from .pagination import AuditLogPagination
from .filter_serializers import AuditLogFilterSerializer


class AuditLogViewSet(ReadOnlyModelViewSet):

    serializer_class = AuditLogSerializer

    authentication_classes = [
        BasicAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [
        IsAuthenticated,
        CanViewAuditHistory,
    ]

    pagination_class = AuditLogPagination

    http_method_names = [
        "get",
        "head",
        "options",
    ]

    def get_queryset(self):

        queryset = AuditLog.objects.select_related(
            "junction"
        ).order_by(
            "-created_at",
            "-pk",
        )

        if self.action != "list":
            return queryset

        serializer = AuditLogFilterSerializer(
            data=self.request.query_params,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        filters = serializer.validated_data

        if "junction" in filters:

            queryset = queryset.filter(
                junction_id=filters["junction"],
            )

        if "severity" in filters:

            queryset = queryset.filter(
                severity=filters["severity"],
            )

        if "event_type" in filters:

            queryset = queryset.filter(
                event_type=filters["event_type"],
            )

        if "source" in filters:

            queryset = queryset.filter(
                source=filters["source"],
            )

        if "date_from" in filters:

            queryset = queryset.filter(
                created_at__gte=filters["date_from"],
            )

        if "date_to" in filters:

            queryset = queryset.filter(
                created_at__lte=filters["date_to"],
            )

        return queryset
