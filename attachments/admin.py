from django.contrib import admin

from .models import (
    Email,
    Attachment,
    StoredFile,
    SyncState,
)

admin.site.register(Email)
admin.site.register(Attachment)
admin.site.register(StoredFile)
admin.site.register(SyncState)

# Register your models here.
