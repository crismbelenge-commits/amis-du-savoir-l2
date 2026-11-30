
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import (
    MemberProfile,
    DiscussionTopic,
    DiscussionReply,
    DirectMessage,
    Publication,
    PublicationComment,
    Quiz,
    Question,
    Choice,
    QuizAnswer,
)

class RegisterForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=150,
        label="Prénom"
    )

    last_name = forms.CharField(
        max_length=150,
        label="Nom"
    )

    email = forms.EmailField(
        label="Adresse e-mail"
    )

    class Meta:
        model = User

        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        )

    def save(self, commit=True):
        user = super().save(commit=False)

        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]

        if commit:
            user.save()

        return user


class TopicForm(forms.ModelForm):
    class Meta:
        model = DiscussionTopic
        fields = ["subject", "title", "body"]


class ReplyForm(forms.ModelForm):
    class Meta:
        model = DiscussionReply
        fields = ["body"]


class DirectMessageForm(forms.ModelForm):
    class Meta:
        model = DirectMessage
        fields = ["body"]


class ProfileForm(forms.ModelForm):
    class Meta:
        model = MemberProfile
        fields = [
            "matricule",
            "phone",
            "avatar",
            "bio",
        ]


class PublicationForm(forms.ModelForm):
    content = forms.CharField(
        required=False,
        label="Que souhaitez-vous partager ?",
        widget=forms.Textarea(attrs={
            "rows": 4,
            "placeholder": (
                "Partagez une idée, une information "
                "ou une actualité..."
            ),
        })
    )

    class Meta:
        model = Publication
        fields = ["content"]




class PublicationCommentForm(forms.ModelForm):
    class Meta:
        model = PublicationComment
        fields = ["content"]

        widgets = {
            "content": forms.TextInput(attrs={
                "placeholder": "Écrire un commentaire...",
                "required": True,
            }),
        }


# ============================================================
# FORMULAIRES DU MODULE QUIZ
# ============================================================

class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = [
            "subject",
            "title",
            "description",
            "duration_minutes",
            "attempts_limit",
            "published",
            "available_from",
            "available_until",
        ]

        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "available_from": forms.DateTimeInput(
                attrs={"type": "datetime-local"}
            ),
            "available_until": forms.DateTimeInput(
                attrs={"type": "datetime-local"}
            ),
        }

    def clean(self):
        cleaned_data = super().clean()

        start = cleaned_data.get("available_from")
        end = cleaned_data.get("available_until")

        if start and end and end <= start:
            raise forms.ValidationError(
                "La date de fin doit être postérieure à la date de début."
            )

        return cleaned_data


class QuestionForm(forms.ModelForm):
    correct_boolean = forms.TypedChoiceField(
        label="Bonne réponse (vrai ou faux)",
        choices=[
            ("", "Non applicable"),
            ("True", "Vrai"),
            ("False", "Faux"),
        ],
        coerce=lambda value: value == "True",
        empty_value=None,
        required=False,
    )

    class Meta:
        model = Question
        fields = [
            "quiz",
            "text",
            "question_type",
            "points",
            "order",
            "correct_boolean",
        ]

        widgets = {
            "text": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned_data = super().clean()

        question_type = cleaned_data.get("question_type")
        correct_boolean = cleaned_data.get("correct_boolean")

        if question_type == Question.TYPE_TRUE_FALSE:
            if correct_boolean is None:
                self.add_error(
                    "correct_boolean",
                    "Sélectionne la bonne réponse."
                )

        elif correct_boolean is not None:
            self.add_error(
                "correct_boolean",
                "Ce champ est réservé aux questions vrai ou faux."
            )

        return cleaned_data


class ChoiceForm(forms.ModelForm):
    class Meta:
        model = Choice
        fields = [
            "question",
            "text",
            "is_correct",
            "order",
        ]


class QuizAnswerGradingForm(forms.ModelForm):
    class Meta:
        model = QuizAnswer
        fields = [
            "awarded_points",
            "feedback",
        ]

        widgets = {
            "feedback": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_awarded_points(self):
        points = self.cleaned_data.get("awarded_points")

        if points is None:
            raise forms.ValidationError(
                "Indique le nombre de points attribués."
            )

        if points < 0:
            raise forms.ValidationError(
                "La note ne peut pas être négative."
            )

        if self.instance.question_id:
            maximum = self.instance.question.points

            if points > maximum:
                raise forms.ValidationError(
                    f"La note ne peut pas dépasser {maximum} points."
                )

        return points
