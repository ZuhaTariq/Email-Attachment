from django.db import models

class Email(models.Model):
    account = models.EmailField()
    mailbox = models.CharField(max_length=100)
    uid_validity = models.PositiveBigIntegerField()
    uid = models.PositiveBigIntegerField()

    subject = models.TextField(blank=True)
    sender = models.TextField(blank=True)
    received_at = models.TextField(blank=True)

    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "account",
                    "mailbox",
                    "uid_validity",
                    "uid",
                ],
                name="unique_email_identity",
            )
        ]

    def __str__(self):
        return self.subject or str(self.uid)

class StoredFile(models.Model):
    sha256 = models.CharField(max_length=64, unique=True)
    path = models.CharField(max_length=500, unique=True)
    size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.path

class Attachment(models.Model):
    email = models.ForeignKey(
        Email,
        on_delete=models.CASCADE,
        related_name="attachments",
    )

    file = models.ForeignKey(
        StoredFile,
        on_delete=models.PROTECT,
        related_name="attachments",
    )

    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    part_index = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["email", "part_index"],
                name="unique_email_attachment",
            )
        ]

    def __str__(self):
        return self.original_name

class SyncState(models.Model):
    account = models.EmailField()
    mailbox = models.CharField(max_length=100)
    uid_validity = models.PositiveBigIntegerField()
    last_uid = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account", "mailbox", "uid_validity"],
                name="unique_sync_state",
            )
        ]

# Create your models here.
