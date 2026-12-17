"""Local image-processing regressions built from fabricated in-memory fixtures."""

from base64 import b64encode
from io import BytesIO
import unittest

from PIL import Image

from mvp.images import ImageError, normalize_result, normalize_upload


def encode(image, image_format, **options):
    with BytesIO() as output:
        image.save(output, image_format, **options)
        return output.getvalue()


class ImageNormalizationTests(unittest.TestCase):
    def test_jpeg_exif_rotation_repositions_pixels_and_removes_exif(self):
        with Image.new("RGB", (64, 32), "blue") as source:
            source.paste("red", (0, 0, 32, 32))
            exif = Image.Exif()
            exif[274] = 6
            exif[270] = "synthetic metadata"
            upload = b64encode(encode(source, "JPEG", exif=exif)).decode("ascii")

        normalized = normalize_upload(upload, "person")
        with Image.open(BytesIO(normalized)) as image:
            self.assertEqual((image.format, image.mode, image.size), ("JPEG", "RGB", (32, 64)))
            red, _, blue = image.getpixel((16, 8))
            self.assertGreater(red, blue + 150)
            red, _, blue = image.getpixel((16, 56))
            self.assertGreater(blue, red + 150)
            self.assertFalse(image.getexif())

    def test_elongated_upload_keeps_original_geometry(self):
        with Image.new("RGB", (1000, 37), "navy") as source:
            upload = b64encode(encode(source, "PNG")).decode("ascii")

        with Image.open(BytesIO(normalize_upload(upload, "saree"))) as image:
            image.load()
            self.assertEqual((image.format, image.size), ("JPEG", (1000, 37)))

    def test_decoded_pixel_limit_rejects_a_small_file_with_valid_edges(self):
        with Image.new("RGB", (4000, 3001), "navy") as source:
            upload = b64encode(encode(source, "JPEG")).decode("ascii")

        with self.assertRaisesRegex(ImageError, "12 megapixels") as error:
            normalize_upload(upload, "person")
        self.assertEqual(error.exception.status, 413)

    def test_result_mime_must_match_the_decoded_image_format(self):
        with Image.new("RGB", (37, 80), (10, 20, 30)) as source:
            raw = encode(source, "PNG")

        with self.assertRaisesRegex(ImageError, "format could not be verified"):
            normalize_result(raw, "image/jpeg")

        normalized, mime = normalize_result(raw, "image/png")
        self.assertEqual(mime, "image/png")
        with Image.open(BytesIO(normalized)) as image:
            self.assertEqual((image.format, image.size), ("PNG", (37, 80)))
            self.assertEqual(image.getpixel((25, 40)), (10, 20, 30))
