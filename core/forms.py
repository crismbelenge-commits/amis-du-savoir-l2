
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
            })
        }
