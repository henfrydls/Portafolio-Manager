"""Blog featured images must stay small enough to work as og:image previews."""
import os
from io import BytesIO

from django.core.files.base import ContentFile
from django.test import SimpleTestCase
from PIL import Image

from portfolio.utils.images import ImageOptimizer, optimize_uploaded_image


def noisy_png(width=1200, height=800, noise=(500, 400)):
    """A PNG with a noisy patch: well over 300 KB but under the old 2 MB threshold."""
    img = Image.new('RGB', (width, height), (250, 250, 250))
    nw, nh = noise
    img.paste(Image.frombytes('RGB', (nw, nh), os.urandom(nw * nh * 3)), (0, 0))
    buf = BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name='cover.png')


class FakeImageField:
    """Minimal stand-in for a FieldFile: exposes .file and records .save()."""

    def __init__(self, file):
        self.file = file
        self.saved = None

    def __bool__(self):
        return True

    def save(self, name, content, save=True):
        self.saved = (name, content)


class BlogSocialPreviewTest(SimpleTestCase):

    def test_blog_png_under_2mb_but_over_300kb_is_optimized(self):
        original = noisy_png()
        self.assertGreater(original.size, 300 * 1024)
        self.assertLess(original.size, 2 * 1024 * 1024)
        field = FakeImageField(original)

        self.assertTrue(optimize_uploaded_image(field, image_type='blog', quality='medium'))

        name, content = field.saved
        self.assertTrue(name.endswith('.jpg'))
        with Image.open(BytesIO(content.read())) as out:
            self.assertEqual(out.format, 'JPEG')
            self.assertLessEqual(out.size, (1200, 800))

    def test_small_blog_image_is_left_alone(self):
        img = Image.new('RGB', (1200, 800), (240, 240, 240))
        buf = BytesIO()
        img.save(buf, format='JPEG', quality=75)
        small = ContentFile(buf.getvalue(), name='cover.jpg')
        self.assertLess(small.size, 300 * 1024)
        field = FakeImageField(small)

        self.assertFalse(optimize_uploaded_image(field, image_type='blog', quality='medium'))
        self.assertIsNone(field.saved)

    def test_project_images_keep_the_2mb_threshold(self):
        original = noisy_png(800, 600)
        self.assertGreater(original.size, 300 * 1024)
        self.assertLess(original.size, 2 * 1024 * 1024)
        field = FakeImageField(original)

        self.assertFalse(optimize_uploaded_image(field, image_type='project', quality='medium'))
        self.assertIsNone(field.saved)
