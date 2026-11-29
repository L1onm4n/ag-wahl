from django import forms

from .models import Activity

MAX_PHOTO_BYTES = 5 * 1024 * 1024


class ActivityForm(forms.ModelForm):
    """Formular, mit dem eine Lehrkraft eine AG anbietet.

    Schuljahr und Leitung setzt die Ansicht auf der Instanz; sie stehen
    deshalb nicht im Formular.
    """

    class Meta:
        model = Activity
        fields = [
            "title", "category", "description",
            "grade_from", "grade_to", "max_participants",
            "weekday", "start_time", "end_time", "location",
            "note", "photo",
        ]
        labels = {"max_participants": "Höchstzahl"}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "grade_from": forms.NumberInput(attrs={"min": 1, "max": 13, "inputmode": "numeric"}),
            "grade_to": forms.NumberInput(attrs={"min": 1, "max": 13, "inputmode": "numeric"}),
            "max_participants": forms.NumberInput(attrs={"min": 1, "inputmode": "numeric"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "end_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "photo": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].empty_label = "Bitte wählen"
        # Djangos Standardtext für die leere Auswahl ist hier nicht übersetzt.
        self.fields["weekday"].choices = [("", "Bitte wählen"), *Activity.Weekday.choices]
        # Erst hier: Django überschreibt ein in "widgets" gesetztes min mit 0.
        self.fields["max_participants"].widget.attrs["min"] = 1

    def _clean_grade(self, name):
        grade = self.cleaned_data[name]
        if not 1 <= grade <= 13:
            raise forms.ValidationError("Bitte eine Stufe zwischen 1 und 13 angeben.")
        return grade

    def clean_grade_from(self):
        return self._clean_grade("grade_from")

    def clean_grade_to(self):
        return self._clean_grade("grade_to")

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        # Nur neu hochgeladene Dateien prüfen, nicht das bereits gespeicherte Foto.
        if photo and "photo" in self.changed_data and photo.size > MAX_PHOTO_BYTES:
            raise forms.ValidationError("Das Foto darf höchstens 5 MB groß sein.")
        return photo
