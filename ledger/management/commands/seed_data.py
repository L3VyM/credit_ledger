from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from ledger.models import Account, Counterparty, JournalEntry, JournalEntryLine


ACCOUNTS = [
    ("1001", "Cash/Bank", Account.ASSET, Account.DEBIT),
    ("1002", "Capital Receivable (From Owner)", Account.ASSET, Account.DEBIT),
    ("1003", "Principal Receivable", Account.ASSET, Account.DEBIT),
    ("1004", "Interest Receivable", Account.ASSET, Account.DEBIT),
    ("1005", "Personnel Advance", Account.ASSET, Account.DEBIT),
    ("2001", "Accounts Payable", Account.LIABILITY, Account.CREDIT),
    ("3001", "Capital", Account.EQUITY, Account.CREDIT),
    ("3002", "Retained Earnings", Account.EQUITY, Account.CREDIT),
    ("4001", "Interest Income", Account.REVENUE, Account.CREDIT),
    ("5001", "Bank Charges", Account.EXPENSE, Account.DEBIT),
]

COUNTERPARTIES = [
    ("Mwiya Munguli", Counterparty.BORROWER),
    ("Namakau Tawila", Counterparty.BORROWER),
    ("Paxina Ndlovu", Counterparty.BORROWER),
    ("Nasilele", Counterparty.BORROWER),
    ("Mark Silavwe", Counterparty.BORROWER),
    ("Muyoba Aongola", Counterparty.BORROWER),
    ("Nora Silewo", Counterparty.BORROWER),
    ("Kennedy Silewo", Counterparty.PAYABLE),
    ("Levy Mbewe", Counterparty.OWNER_PERSONNEL),
    ("Capital Contribution", Counterparty.OWNER_TRANSACTION),
    ("Bank Transaction Fee", Counterparty.BANK),
    ("Loan Disbursement", Counterparty.LOAN),
    ("Loan Repayment", Counterparty.LOAN),
    ("Interest Payment", Counterparty.REVENUE),
]

# The four fully-logged entries from the workbook's 'Journal Entry Log' sheet.
JOURNAL_ENTRIES = [
    {
        "reference": "JE-001",
        "date": date(2026, 6, 16),
        "description": "Initial capital contribution received",
        "lines": [
            ("Cash/Bank", "Capital Contribution", "Initial capital contribution received", 710, 0),
            ("Capital", "Capital Contribution", "Initial capital contribution received", 0, 710),
        ],
    },
    {
        "reference": "JE-002",
        "date": date(2026, 6, 16),
        "description": "Capital receivable from owner",
        "lines": [
            ("Capital Receivable (From Owner)", "Levy Mbewe", "Capital receivable from owner", 2290, 0),
            ("Capital", "Levy Mbewe", "Capital receivable from owner", 0, 2290),
        ],
    },
    {
        "reference": "JE-003",
        "date": date(2026, 6, 16),
        "description": "Loan disbursement to Mwiya Munguli, 10% interest",
        "lines": [
            ("Principal Receivable", "Mwiya Munguli", "Loan disbursement - principal", 700, 0),
            ("Interest Receivable", "Mwiya Munguli", "Loan interest accrued (10%)", 70, 0),
            ("Cash/Bank", "Mwiya Munguli", "Loan disbursement", 0, 700),
            ("Interest Income", "Mwiya Munguli", "Interest income recognized", 0, 70),
        ],
    },
    {
        "reference": "JE-004",
        "date": date(2026, 6, 16),
        "description": "Bank transaction fee",
        "lines": [
            ("Bank Charges", "Bank Transaction Fee", "Bank transaction fee", 3, 0),
            ("Cash/Bank", "Bank Transaction Fee", "Bank transaction fee", 0, 3),
        ],
    },
]


class Command(BaseCommand):
    help = (
        "Seeds the Chart of Accounts, Counterparties, and the journal entries "
        "already logged in the source workbook's 'Journal Entry Log' sheet."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        for code, name, account_type, normal_balance in ACCOUNTS:
            account, created = Account.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "account_type": account_type,
                    "normal_balance": normal_balance,
                },
            )
            self.stdout.write(f"{'Created' if created else 'Updated'} account {account}")

        for name, ctype in COUNTERPARTIES:
            cp, created = Counterparty.objects.update_or_create(
                name=name, defaults={"type": ctype}
            )
            self.stdout.write(f"{'Created' if created else 'Updated'} counterparty {cp}")

        for entry_data in JOURNAL_ENTRIES:
            entry, created = JournalEntry.objects.update_or_create(
                reference=entry_data["reference"],
                defaults={
                    "date": entry_data["date"],
                    "description": entry_data["description"],
                },
            )
            entry.lines.all().delete()
            for account_name, cp_name, desc, debit, credit in entry_data["lines"]:
                JournalEntryLine.objects.create(
                    journal_entry=entry,
                    account=Account.objects.get(name=account_name),
                    counterparty=Counterparty.objects.get(name=cp_name) if cp_name else None,
                    description=desc,
                    debit=debit,
                    credit=credit,
                )
            self.stdout.write(f"{'Created' if created else 'Updated'} journal entry {entry.reference}")

        self.stdout.write(self.style.SUCCESS("Seed data loaded."))
