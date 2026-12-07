
from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Sum
from decimal import Decimal

from .models import Contribution, Expense, WeeklyFee

User = get_user_model()


class WeeklyFeeForm(forms.ModelForm):
    class Meta:
        model = WeeklyFee
        fields = ["month", "week_number", "amount"]

        widgets = {
            "month": forms.DateInput(attrs={
                "type": "date"
            }),
            "week_number": forms.Select(),
            "amount": forms.NumberInput(attrs={
                "min": "0.01",
                "step": "0.01",
                "placeholder": "Montant attendu en FC"
            }),
        }

        labels = {
            "month": "Mois concerné",
            "week_number": "Semaine",
            "amount": "Montant attendu (FC)",
        }

    def clean_month(self):
        month = self.cleaned_data["month"]
        return month.replace(day=1)


class ContributionForm(forms.ModelForm):
    member = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by("username"),
        label="Étudiant"
    )

    weekly_fee = forms.ModelChoiceField(
        queryset=WeeklyFee.objects.none(),
        required=False,
        label="Mois et semaine concernés"
    )

    class Meta:
        model = Contribution
        fields = [
            "member",
            "motive",
            "amount",
            "paid_on",
            "weekly_fee",
            "receipt_number",
            "note",
        ]

        widgets = {
            "paid_on": forms.DateInput(attrs={
                "type": "date"
            }),
            "amount": forms.NumberInput(attrs={
                "min": "0.01",
                "step": "0.01"
            }),
        }

        labels = {
            "motive": "Motif du paiement",
            "amount": "Montant effectivement reçu (FC)",
            "paid_on": "Date du paiement",
            "receipt_number": "Numéro du reçu",
            "note": "Observation",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["weekly_fee"].queryset = (
            WeeklyFee.objects.order_by("-month", "week_number")
        )

    def clean(self):


        cleaned_data = super().clean()

        motive = cleaned_data.get("motive")
        weekly_fee = cleaned_data.get("weekly_fee")
        note = (cleaned_data.get("note") or "").strip()

        # Une précision est exigée pour les cotisations non hebdomadaires.
        other_motives = {
            Contribution.BIRTHDAY,
            Contribution.SUPPORT,
            Contribution.PRACTICE,
            Contribution.OTHER,
        }

        if motive in other_motives and not note:
            ancienne_note = (
                (self.instance.note or "").strip()
                if self.instance.pk else ""
            )

            # Préserver les anciennes cotisations sans précision.
            if not self.instance.pk or ancienne_note:
                self.add_error(
                    "note",
                    "Veuillez préciser le motif de cette cotisation."
                )

        if motive == Contribution.WEEKLY and not weekly_fee:
            self.add_error(
                "weekly_fee",
                "Sélectionnez le mois et la semaine du paiement."
            )

        if motive != Contribution.WEEKLY and weekly_fee:
            self.add_error(
                "weekly_fee",
                "Ce champ est réservé aux cotisations hebdomadaires."
            )

        member = cleaned_data.get("member")
        amount = cleaned_data.get("amount")

        if motive == Contribution.WEEKLY and weekly_fee and member and amount:
            payments = Contribution.objects.filter(
                member=member,
                weekly_fee=weekly_fee,
            )

            if self.instance.pk:
                payments = payments.exclude(pk=self.instance.pk)

            already_paid = (
                payments.aggregate(total=Sum("amount"))["total"]
                or Decimal("0")
            )

            remaining = weekly_fee.amount - already_paid

            if amount > remaining:
                self.add_error(
                    "amount",
                    f"Versement trop eleve. Ce membre doit encore "
                    f"{max(remaining, Decimal('0'))} FC pour cette semaine."
                )

        return cleaned_data


class ExpenseForm(forms.ModelForm):
    MOTIVE_CHOICES = [
        ("SUPPORT", "Achat support"),
        ("PRACTICE", "Pratique"),
        ("BIRTHDAY", "Anniversaire"),
        ("OTHER", "Autre"),
    ]

    motive = forms.ChoiceField(
        choices=MOTIVE_CHOICES,
        label="Motif de la dépense",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        current = getattr(self.instance, "motive", None)

        known_values = [
            value for value, label in self.MOTIVE_CHOICES
        ]

        # Garder les anciens motifs pour permettre leur modification.
        if self.instance.pk and current and current not in known_values:
            self.fields["motive"].choices = [
                *self.MOTIVE_CHOICES,
                (current, f"Ancien motif : {current}"),
            ]

    class Meta:
        model = Expense
        fields = [
            "motive",
            "description",
            "amount",
            "spent_on",
            "receipt_file",
        ]

        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "spent_on": forms.DateInput(attrs={"type": "date"}),
            "amount": forms.NumberInput(attrs={
                "min": "0.01",
                "step": "0.01",
            }),
        }

        labels = {
            "motive": "Motif de la dépense",
            "description": "Description",
            "amount": "Montant (FC)",
            "spent_on": "Date de la dépense",
            "receipt_file": "Justificatif",
        }
