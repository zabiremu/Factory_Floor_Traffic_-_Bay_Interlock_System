from django.core.exceptions import ValidationError
from django.db import models


class ImmutableAuditQuerySet(models.QuerySet):

    def update(self, **kwargs):

        raise ValidationError(
            "Audit history cannot be updated."
        )

    def delete(self):

        raise ValidationError(
            "Audit history cannot be deleted."
        )

    def bulk_update(
        self,
        objs,
        fields,
        batch_size=None,
    ):

        raise ValidationError(
            "Bulk modification of audit history is prohibited."
        )

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):

        if update_conflicts:

            raise ValidationError(
                "Audit records cannot be overwritten."
            )

        return super().bulk_create(
            objs,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_conflicts=False,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )


class ImmutableAuditManager(
    models.Manager.from_queryset(
        ImmutableAuditQuerySet
    )
):

    pass
