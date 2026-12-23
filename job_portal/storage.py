import posixpath
import uuid
from urllib.request import urlopen
import cloudinary.uploader
import cloudinary.utils
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from django.utils.text import slugify

RAW_EXTENSIONS = {".doc", ".docx", ".txt", ".rtf"}


@deconstructible
class CloudinaryMediaStorage(Storage):
    """Store images/PDFs as Cloudinary 'image' assets and office docs as 'raw'."""

    def _clean_name(self, name):
        return name.replace("\\", "/").lstrip("/")

    def _is_raw(self, name):
        _, ext = posixpath.splitext(self._clean_name(name))
        return ext.lower() in RAW_EXTENSIONS

    def _open(self, name, mode="rb"):
        with urlopen(self.url(name), timeout=15) as response:
            return ContentFile(response.read(), name=name)

    def _save(self, name, content):
        clean_name = self._clean_name(name)
        folder, filename = posixpath.split(clean_name)
        stem, ext = posixpath.splitext(filename)
        ext = ext.lower()

        safe_stem = slugify(stem)[:50] or "file"
        unique_base = posixpath.join(folder, f"{safe_stem}_{uuid.uuid4().hex[:8]}")

        is_raw = ext in RAW_EXTENSIONS
        resource_type = "raw" if is_raw else "image"
        public_id = f"{unique_base}{ext}" if is_raw else unique_base

        if hasattr(content, "seek"):
            content.seek(0)

        result = cloudinary.uploader.upload(
            content.read(),
            public_id=public_id,
            resource_type=resource_type,
            overwrite=True,
            unique_filename=False,
        )

        if is_raw:
            return result["public_id"]

        file_format = result.get("format") or ext.lstrip(".")
        return f"{result['public_id']}.{file_format}" if file_format else result["public_id"]

    def exists(self, name):
        return False

    def get_available_name(self, name, max_length=None):
        return name

    def delete(self, name):
        if not name:
            return
        clean_name = self._clean_name(name)
        is_raw = self._is_raw(clean_name)
        public_id = clean_name if is_raw else posixpath.splitext(clean_name)[0]
        cloudinary.uploader.destroy(
            public_id,
            resource_type="raw" if is_raw else "image",
            invalidate=True,
        )

    def url(self, name):
        if not name:
            return ""
        if name.startswith(("http://", "https://")):
            return name

        clean_name = self._clean_name(name)
        if self._is_raw(clean_name):
            generated_url, _ = cloudinary.utils.cloudinary_url(
                clean_name,
                resource_type="raw",
                secure=True,
            )
            return generated_url

        base, ext = posixpath.splitext(clean_name)
        generated_url, _ = cloudinary.utils.cloudinary_url(
            base,
            resource_type="image",
            format=ext.lstrip(".").lower() or None,
            secure=True,
        )
        return generated_url