from django.core.exceptions import ValidationError

MAX_DIGITAL_FILE_BYTES = 500 * 1024 * 1024  # 500MB
ALLOWED_DIGITAL_EXTENSIONS = ("pdf", "zip", "mp3", "mp4", "epub")
ALLOWED_DIGITAL_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "application/zip",
        "application/x-zip-compressed",
        "audio/mpeg",
        "audio/mp3",
        "video/mp4",
        "application/epub+zip",
    }
)


def validate_digital_file_size(file):
    if file.size > MAX_DIGITAL_FILE_BYTES:
        raise ValidationError("File must be 500MB or smaller.")


def validate_digital_file_mime(file):
    ext = (file.name or "").rsplit(".", 1)[-1].lower() if "." in (file.name or "") else ""
    if ext not in ALLOWED_DIGITAL_EXTENSIONS:
        raise ValidationError(
            f"Allowed types: {', '.join(ALLOWED_DIGITAL_EXTENSIONS)}."
        )
    ctype = (getattr(file, "content_type", None) or "").split(";")[0].strip().lower()
    if ctype and ctype not in ALLOWED_DIGITAL_CONTENT_TYPES:
        # Some browsers send octet-stream; extension already checked
        if ctype != "application/octet-stream":
            raise ValidationError("Unsupported file type.")
