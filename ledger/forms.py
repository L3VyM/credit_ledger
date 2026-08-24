from django import forms
from django.forms import inlineformset_factory
from django.core.exceptions import ValidationError
from .models import *


class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ["code", "name", "account_type", "normal_balance", "is_active"]


class CounterpartyForm(forms.ModelForm):
    class Meta:
        model = Counterparty
        fields = ["name", "type", "is_active"]


class JournalEntryForm(forms.ModelForm):
    requires_approval = forms.BooleanField(
        required=False,
        label="Requires Approval",
        help_text="Check to mark this entry as needing approval before posting",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"})
    )
    
    class Meta:
        model = JournalEntry
        fields = ["date", "reference", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
        }



class ManualTransactionApprovalForm(forms.ModelForm):
    """Form for approving or rejecting manual transactions."""
    
    ACTION_CHOICES = [
        ('approve', 'Approve'),
        ('reject', 'Reject'),
    ]
    
    action = forms.ChoiceField(
        choices=ACTION_CHOICES,
        widget=forms.RadioSelect,
        label="Approval Action"
    )
    
    class Meta:
        model = JournalEntry
        fields = ["approval_notes"]
        widgets = {
            "approval_notes": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Add notes about approval or rejection reason..."
            }),
        }
        labels = {
            "approval_notes": "Approval Notes (Optional)",
        }


class QuickTransactionForm(forms.Form):
    """Base form for quick transaction entry with common fields."""
    
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    amount = forms.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    description = forms.CharField(max_length=255)
    counterparty = forms.ModelChoiceField(
        queryset=Counterparty.objects.filter(is_active=True),
        required=False,
        empty_label="-- Optional --"
    )
    notes = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False)


class QuickIncomeForm(QuickTransactionForm):
    """Quick form for recording income/revenue transactions."""
    
    revenue_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.REVENUE, is_active=True),
        label="Revenue Account"
    )
    deposit_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.ASSET, is_active=True),
        label="Deposit To (Asset)"
    )


class QuickExpenseForm(QuickTransactionForm):
    """Quick form for recording expense transactions."""
    
    expense_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.EXPENSE, is_active=True),
        label="Expense Account"
    )
    pay_from_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.ASSET, is_active=True),
        label="Pay From (Asset)"
    )


class QuickTransferForm(QuickTransactionForm):
    """Quick form for transferring between accounts."""
    
    from_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.ASSET, is_active=True),
        label="Transfer From"
    )
    to_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.ASSET, is_active=True),
        label="Transfer To"
    )


class QuickWithdrawalForm(QuickTransactionForm):
    """Quick form for loan withdrawals and owner draws."""
    
    source_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.LIABILITY, is_active=True),
        label="Loan/Liability Account",
        help_text="The account being drawn from"
    )
    receive_account = forms.ModelChoiceField(
        queryset=Account.objects.filter(account_type=Account.ASSET, is_active=True),
        label="Receive Into (Asset)",
        help_text="Where funds are received"
    )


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
