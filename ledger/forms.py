from django import forms
from django.forms import inlineformset_factory
from django.core.exceptions import ValidationError
from .models import Account, Counterparty, JournalEntry, JournalEntryLine


class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ["code", "name", "account_type", "normal_balance", "is_active"]


class CounterpartyForm(forms.ModelForm):
    class Meta:
        model = Counterparty
        fields = ["name", "type", "is_active"]


class JournalEntryForm(forms.ModelForm):
    class Meta:
        model = JournalEntry
        fields = ["date", "reference", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
        }


class JournalEntryLineForm(forms.ModelForm):
    class Meta:
        model = JournalEntryLine
        fields = ["account", "counterparty", "description", "debit", "credit"]

    def clean_debit(self):
        return self.cleaned_data.get("debit") or 0

    def clean_credit(self):
        return self.cleaned_data.get("credit") or 0

    def clean(self):
        cleaned_data = super().clean()
        debit = cleaned_data.get("debit") or 0
        credit = cleaned_data.get("credit") or 0
        if debit and credit:
            raise ValidationError("A line cannot have both a debit and a credit amount.")
        return cleaned_data


class BaseJournalEntryLineFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        total_debit = 0
        total_credit = 0
        filled_forms = 0
        for form in self.forms:
            if not hasattr(form, "cleaned_data") or not form.cleaned_data:
                continue
            if form.cleaned_data.get("DELETE"):
                continue
            debit = form.cleaned_data.get("debit") or 0
            credit = form.cleaned_data.get("credit") or 0
            if debit or credit:
                filled_forms += 1
            total_debit += debit
            total_credit += credit
        if filled_forms < 2:
            raise ValidationError("A journal entry needs at least two lines (a debit and a credit).")
        if total_debit != total_credit:
            raise ValidationError(
                f"Debits ({total_debit}) and credits ({total_credit}) must balance."
            )


JournalEntryLineFormSet = inlineformset_factory(
    JournalEntry,
    JournalEntryLine,
    form=JournalEntryLineForm,
    formset=BaseJournalEntryLineFormSet,
    extra=2,
    can_delete=True,
)
