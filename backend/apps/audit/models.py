
from django.db import models
from django.core.exceptions import ValidationError
from apps.junctions.models import Junction


from .managers import ImmutableAuditManager


class AuditLog(models.Model):

    objects = ImmutableAuditManager()


    class Severity(models.TextChoices):
        INFO = "INFO", "Information"
        WARNING = "WARNING", "Warning"
        ERROR = "ERROR", "Error"
        CRITICAL = "CRITICAL", "Critical"

    junction = models.ForeignKey(
        Junction,
        on_delete=models.PROTECT,
        related_name="audit_logs",
        null=True,
        blank=True
    )

    event_type = models.CharField(max_length=100)

    source = models.CharField(
        max_length=50,
        default="SYSTEM"
    )

    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.INFO
    )

    description = models.TextField(blank=True)

    payload = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["junction", "created_at"]),
            models.Index(fields=["event_type", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk and AuditLog.objects.filter(pk=self.pk).exists():
            raise ValidationError("Audit logs cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Audit logs cannot be deleted.")

    def __str__(self):
        return f"{self.event_type} - {self.created_at}"

