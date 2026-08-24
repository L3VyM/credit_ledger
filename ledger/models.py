from django.db import models
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from decimal import Decimal


class Account(models.Model):
    """Chart of Accounts — mirrors the 'Chart of Accounts' sheet."""

    ASSET = "Asset"
    LIABILITY = "Liability"
    EQUITY = "Equity"
    REVENUE = "Revenue"
    EXPENSE = "Expense"
    ACCOUNT_TYPE_CHOICES = [
        (ASSET, "Asset"),
        (LIABILITY, "Liability"),
        (EQUITY, "Equity"),
        (REVENUE, "Revenue"),
        (EXPENSE, "Expense"),
    ]

    DEBIT = "Debit"
    CREDIT = "Credit"
    NORMAL_BALANCE_CHOICES = [
        (DEBIT, "Debit"),
        (CREDIT, "Credit"),
    ]

    code = models.CharField(max_length=10, unique=True, help_text="e.g. 1001")
    name = models.CharField(max_length=100, unique=True)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPE_CHOICES)
    normal_balance = models.CharField(max_length=10, choices=NORMAL_BALANCE_CHOICES)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"

    def get_absolute_url(self):
        return reverse("ledger:account_detail", args=[self.pk])

    def balance(self):
        """Signed balance in the direction of the account's normal balance."""
        totals = self.lines.aggregate(
            debit=models.Sum("debit"), credit=models.Sum("credit")
        )
        debit = totals["debit"] or Decimal("0")
        credit = totals["credit"] or Decimal("0")
        if self.normal_balance == self.DEBIT:
            return debit - credit
        return credit - debit


class Counterparty(models.Model):
    """People/entities transactions are recorded against — mirrors the
    Counterparty/Description list on the 'Chart of Accounts' sheet."""

    BORROWER = "Borrower"
    PAYABLE = "Payable"
    OWNER_PERSONNEL = "Owner/Personnel"
    OWNER_TRANSACTION = "Owner Transaction"
    BANK = "Bank"
    LOAN = "Loan"
    REVENUE = "Revenue"
    TYPE_CHOICES = [
        (BORROWER, "Borrower"),
        (PAYABLE, "Payable"),
        (OWNER_PERSONNEL, "Owner/Personnel"),
        (OWNER_TRANSACTION, "Owner Transaction"),
        (BANK, "Bank"),
        (LOAN, "Loan"),
        (REVENUE, "Revenue"),
    ]

    name = models.CharField(max_length=150, unique=True)
    type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Counterparties"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("ledger:counterparty_detail", args=[self.pk])


class JournalEntry(models.Model):
    """A single transaction (header) — mirrors one Entry # / JE-### in the
    'Journal Entry Log' sheet. Holds two or more balanced lines."""

    # Approval status choices
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPROVAL_STATUS_CHOICES = [
        (DRAFT, "Draft - Pending Review"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
    ]

    date = models.DateField()
    reference = models.CharField(max_length=20, unique=True, help_text="e.g. JE-005")
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Manual transaction fields
    is_manual = models.BooleanField(
        default=False,
        help_text="Manual transaction requiring approval"
    )
    approval_status = models.CharField(
        max_length=20,
        choices=APPROVAL_STATUS_CHOICES,
        default=DRAFT,
        help_text="Approval workflow status"
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_journal_entries"
    )
    approval_notes = models.TextField(
        blank=True,
        help_text="Notes on approval or rejection reason"
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
        verbose_name_plural = "Journal Entries"

    def __str__(self):
        return f"{self.reference} ({self.date})"

    def get_absolute_url(self):
        return reverse("ledger:journalentry_detail", args=[self.pk])

    def total_debit(self):
        return self.lines.aggregate(total=models.Sum("debit"))["total"] or Decimal("0")

    def total_credit(self):
        return self.lines.aggregate(total=models.Sum("credit"))["total"] or Decimal("0")

    def is_balanced(self):
        return self.total_debit() == self.total_credit()


class JournalEntryLine(models.Model):
    """A single debit or credit line within a JournalEntry — mirrors one row
    of the 'Journal Entry Log' sheet."""

    journal_entry = models.ForeignKey(
        JournalEntry, related_name="lines", on_delete=models.CASCADE
    )
    account = models.ForeignKey(
        Account, related_name="lines", on_delete=models.PROTECT
    )
    counterparty = models.ForeignKey(
        Counterparty,
        related_name="lines",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    description = models.CharField(max_length=255, blank=True)
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=0, blank=True)
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=0, blank=True)

    class Meta:
        ordering = ["journal_entry", "id"]

    def __str__(self):
        return f"{self.journal_entry.reference}: {self.account} D{self.debit}/C{self.credit}"

    def clean(self):
        if self.debit and self.credit:
            raise ValidationError("A line cannot have both a debit and a credit amount.")
        if not self.debit and not self.credit:
            raise ValidationError("A line must have either a debit or a credit amount.")
