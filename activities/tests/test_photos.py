"""Tests zu AG-Fotos: Verkleinern und Entfernen von Aufnahmedaten."""

import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from activities.models import Activity
from activities.photos import MAX_EDGE

from .test_views import ViewTestCase

GPS_IFD = 0x8825
ORIENTATION = 0x0112
CAMERA_MODEL = 0x0110


def image_upload(name="foto.jpg", size=(3000, 2000), fmt="JPEG", mode="RGB", exif=None):
    color = (200, 40, 40, 100) if mode == "RGBA" else (200, 40, 40)
    buffer = io.BytesIO()
    extra = {"exif": exif} if exif else {}
    Image.new(mode, size, color).save(buffer, fmt, **extra)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{fmt.lower()}")


def private_exif(orientation=1):
    exif = Image.Exif()
    exif[ORIENTATION] = orientation
    exif[CAMERA_MODEL] = "Geheime Kamera"
    exif[GPS_IFD] = {1: "N", 2: (50.0, 6.0, 0.0)}
    return exif.tobytes()


class PhotoTests(ViewTestCase):
    def setUp(self):
        super().setUp()
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = override_settings(MEDIA_ROOT=media.name)
        override.enable()
        self.addCleanup(override.disable)

    def stored(self, activity):
        activity.photo.open("rb")
        try:
            image = Image.open(io.BytesIO(activity.photo.read()))
            image.load()
            return image
        finally:
            activity.photo.close()

    def test_large_photo_is_scaled_down(self):
        activity = self.make_activity(photo=image_upload(size=(3000, 2000)))
        self.assertEqual(self.stored(activity).size, (MAX_EDGE, round(MAX_EDGE * 2 / 3)))

    def test_small_photo_is_not_enlarged(self):
        activity = self.make_activity(photo=image_upload(size=(300, 200)))
        self.assertEqual(self.stored(activity).size, (300, 200))

    def test_location_and_camera_data_are_removed(self):
        upload = image_upload(exif=private_exif())
        activity = self.make_activity(photo=upload)
        image = self.stored(activity)
        self.assertEqual(dict(image.getexif()), {})
        self.assertNotIn("exif", image.info)
        with activity.photo.open("rb") as file:
            self.assertNotIn(b"Geheime Kamera", file.read())

    def test_orientation_is_applied_before_removal(self):
        # Orientierung 6: Das Bild muss um 90 Grad gedreht angezeigt werden.
        activity = self.make_activity(
            photo=image_upload(size=(300, 200), exif=private_exif(orientation=6))
        )
        self.assertEqual(self.stored(activity).size, (200, 300))

    def test_transparency_is_kept(self):
        activity = self.make_activity(photo=image_upload("logo.png", (100, 100), "PNG", "RGBA"))
        image = self.stored(activity)
        self.assertEqual((image.format, image.mode), ("PNG", "RGBA"))
        self.assertTrue(activity.photo.name.endswith(".png"))

    def test_other_formats_become_jpeg(self):
        activity = self.make_activity(photo=image_upload("bild.bmp", (100, 100), "BMP"))
        self.assertEqual(self.stored(activity).format, "JPEG")
        self.assertTrue(activity.photo.name.endswith(".jpg"))

    def test_saving_again_keeps_the_stored_file(self):
        activity = self.make_activity(photo=image_upload())
        name = activity.photo.name
        activity = Activity.objects.get(pk=activity.pk)
        activity.title = "Neuer Titel"
        activity.save()
        self.assertEqual(activity.photo.name, name)

    def test_truncated_photo_is_rejected_with_a_message(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        data = image_upload(size=(800, 600)).read()
        broken = SimpleUploadedFile("kaputt.jpg", data[: len(data) // 2], content_type="image/jpeg")
        response = self.client.post(
            reverse("activities:activity_create"), self.form_data(photo=broken)
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors.get("photo"))
        self.assertFalse(Activity.objects.filter(title="Schach").exists())

    def test_upload_through_teacher_form_is_cleaned(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("activities:activity_create"),
            self.form_data(photo=image_upload(exif=private_exif())),
        )
        self.assertEqual(response.status_code, 302)
        image = self.stored(Activity.objects.get(title="Schach"))
        self.assertLessEqual(max(image.size), MAX_EDGE)
        self.assertEqual(dict(image.getexif()), {})


class PolishTests(ViewTestCase):
    def test_max_participants_field_starts_at_one(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("activities:activity_create"))
        field = str(response.context["form"]["max_participants"])
        self.assertIn('min="1"', field)

    def test_empty_choices_are_labelled_in_german(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("activities:activity_create"))
        for name in ("category", "weekday"):
            field = str(response.context["form"][name])
            self.assertIn("Bitte wählen", field, name)
            self.assertNotIn("Select an option", field, name)

    def test_print_page_has_a_main_heading(self):
        self.set_phase("done")
        self.make_activity()
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("activities:rosters_print"))
        self.assertContains(response, "<h1")

    def test_forbidden_page_uses_the_app_layout(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("activities:rosters"))
        self.assertContains(response, 'class="site-header"', status_code=403)
        self.assertContains(response, "Abmelden", status_code=403)
