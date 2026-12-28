from io import BytesIO

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from app.services.text_extraction import ExtractionError

MAX_IMAGE_SIDE = 2500  # pixeli

register_heif_opener()  # pozele făcute cu iPhone-ul (HEIC)


def prepare_image(content: bytes) -> bytes:
    """Transformă orice poză într-un JPEG drept și nu prea mare, pentru AI."""
    try:
        image = Image.open(BytesIO(content))
        image = ImageOps.exif_transpose(image).convert("RGBA")
        image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    except Exception as error:
        raise ExtractionError("The image could not be read") from error

    page = Image.new("RGBA", image.size, "white")
    page.alpha_composite(image)

    result = BytesIO()
    page.convert("RGB").save(result, format="JPEG", quality=90)
    return result.getvalue()
