# Credit Business Ledger

A Django double-entry bookkeeping app that digitizes the structure of
`Credit_Business_Accounting_Entries.xlsx` — chart of accounts, counterparties,
a journal entry log, and the Trial Balance / Income Statement / Balance Sheet
reports computed from it.

## How the workbook maps to this app

| Workbook sheet | App equivalent |
|---|---|
| Chart of Accounts (accounts half) | `Account` model — code, name, type, normal balance |
| Chart of Accounts (counterparty half) | `Counterparty` model — Borrower, Payable, Owner/Personnel, Bank, Loan, Revenue, Owner Transaction |
| Journal Entry Log | `JournalEntry` (header: date, reference, description) + `JournalEntryLine` (debit/credit rows) |
| Journal Entries (T-accounts) | Not modeled directly — this was a manual, redundant view of the same transactions. The Account detail page in the app now shows this same "all transactions posted to this account" view, generated automatically from journal entries instead of maintained by hand. |
| Trial Balance | `/reports/trial-balance/` — computed live from account balances |
| Income Statement | `/reports/income-statement/` — computed live from Revenue/Expense accounts |
| Balance Sheet | `/reports/balance-sheet/` — computed live from Asset/Liability/Equity accounts + retained earnings |

Only the four transactions that were fully logged in the workbook's "Journal
Entry Log" sheet (JE-001 through JE-004) are seeded as data. The workbook's
"Journal Entries" T-account sheet has more transaction history than that, but
it only shows one side of each transaction per account — reconstructing full
balanced entries from it would need manual reconciliation. Everything from
JE-005 onward (the 10th of July onward, per the T-account sheet) can be
entered through the app's journal entry form.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_data         # loads chart of accounts, counterparties, JE-001..004
python manage.py createsuperuser   # for /admin/ access
python manage.py runserver
```

Then visit `http://127.0.0.1:8000/` for the app, or `http://127.0.0.1:8000/admin/`
for the Django admin (bulk data entry, especially useful when back-filling
historical transactions).

## What's included

- **Models** (`ledger/models.py`): `Account`, `Counterparty`, `JournalEntry`, `JournalEntryLine`
- **Admin** (`ledger/admin.py`): full CRUD with inline journal entry lines, autocomplete on account/counterparty
- **Views & templates**: dashboard, account/counterparty list & detail pages, journal entry list/detail/create/edit (with a balanced-lines formset), and the three reports
- **Seed command** (`ledger/management/commands/seed_data.py`): loads the chart of accounts, counterparties, and JE-001–004 from the workbook
- **Validation**: a journal entry's lines must have at least 2 rows and total debits must equal total credits — enforced both in the form and as a model-level check (`JournalEntry.is_balanced()`)

## Notes / next steps you may want

- **Loans**: the workbook implies loan tracking (principal, 10% interest, repayment) purely through account/counterparty combinations. There's no dedicated `Loan` model yet — if you want principal/interest/due-date tracked per loan rather than inferred from journal lines, that's a natural next model to add.
- **Auth**: no login is required on the app views yet (only `/admin/` is gated). Worth adding if more than one person will use it.
- **Historical backfill**: happy to help reconcile the "Journal Entries" T-account sheet into proper balanced `JournalEntry` records for June–July if you want that history in the app rather than just going forward from today.
