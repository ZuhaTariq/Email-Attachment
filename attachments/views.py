from django.conf import settings
from django.contrib.admin.views.decorators import (
    staff_member_required,
)
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import render, get_object_or_404

from .models import Email, Attachment, StoredFile

@staff_member_required
def dashboard(request):
    query = request.GET.get("q", "").strip()

    records = Attachment.objects.select_related(
        "email",
        "file",
    ).order_by("-id")

    if query:
        records = records.filter(
            Q(original_name__icontains=query)
            | Q(email__subject__icontains=query)
            | Q(email__sender__icontains=query)
        )

    paginator = Paginator(records, 25)

    page = paginator.get_page(
        request.GET.get("page")
    )

    total_bytes = StoredFile.objects.aggregate(
        total=Sum("size")
    )["total"] or 0

    return render(
        request,
        "attachments/dashboard.html",
        {
            "page": page,
            "query": query,
            "email_count": Email.objects.count(),
            "attachment_count": Attachment.objects.count(),
            "file_count": StoredFile.objects.count(),
            "storage_mb": round(
                total_bytes / (1024 * 1024), 2
            ),
        },
    )

def get_file_path(record):
    root = settings.DOWNLOAD_DIR.resolve()

    path = (root / record.file.path).resolve()

    if not path.is_relative_to(root):
        raise Http404("Invalid file path.")

    if not path.is_file():
        raise Http404("File not found.")

    return path

@staff_member_required
def download(request, pk):
    record = get_object_or_404(
        Attachment.objects.select_related("file"),
        pk=pk,
    )

    return FileResponse(
        get_file_path(record).open("rb"),
        as_attachment=True,
        filename=record.original_name,
        content_type=record.content_type,
    )

@staff_member_required
def preview(request, pk):
    record = get_object_or_404(
        Attachment.objects.select_related("file"),
        pk=pk,
    )

    allowed = {
        "application/pdf",
        "image/jpeg",
        "image/png",
    }

    if record.content_type not in allowed:
        raise Http404("Preview not supported.")

    response = FileResponse(
        get_file_path(record).open("rb"),
        as_attachment=False,
        filename=record.original_name,
        content_type=record.content_type,
    )

    response["X-Content-Type-Options"] = "nosniff"

    return response

# Create your views here.
