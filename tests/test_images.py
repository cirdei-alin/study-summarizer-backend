from io import BytesIO

import pytest
from PIL import Image

from app.services.images import MAX_IMAGE_SIDE, prepare_image
from app.services.text_extraction import ExtractionError


def make_image(file_format, size=(200, 100), color="white", **options):
    mode = "RGBA" if file_format == "PNG" else "RGB"
    buffer = BytesIO()
    Image.new(mode, size, color).save(buffer, format=file_format, **options)
    return buffer.getvalue()


def open_result(content):
    return Image.open(BytesIO(prepare_image(content)))


@pytest.mark.parametrize("file_format", ["PNG", "JPEG", "WEBP", "HEIF"])
def test_every_format_becomes_jpeg(file_format):
    result = open_result(make_image(file_format))

    assert result.format == "JPEG"
    assert result.size == (200, 100)


def test_big_image_is_made_smaller_with_the_same_proportions():
    result = open_result(make_image("JPEG", size=(5000, 2500)))

    assert result.size == (MAX_IMAGE_SIDE, MAX_IMAGE_SIDE // 2)


def test_photo_taken_sideways_is_rotated():
    exif = Image.Exif()
    exif[0x0112] = 6  # telefonul a fost ținut vertical

    result = open_result(make_image("JPEG", size=(200, 100), exif=exif))

    assert result.size == (100, 200)


def test_transparent_background_becomes_white():
    result = open_result(make_image("PNG", color=(0, 0, 0, 0)))

    assert result.getpixel((10, 10)) == (255, 255, 255)


def test_broken_image_is_rejected():
    with pytest.raises(ExtractionError):
        prepare_image(b"nu este o poza")
