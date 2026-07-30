from decimal import Decimal

from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import DetailView, ListView

from .forms import (
    AccountForm,
    CounterpartyForm,
    JournalEntryForm,
    JournalEntryLineFormSet,
)
from .models import Account, Counterparty, JournalEntry


def dashboard(request):
    accounts = Account.objects.filter(is_active=True)
    context = {
        "total_assets": sum(
            (a.balance() for a in accounts.filter(account_type=Account.ASSET)), Decimal("0")
        ),
        "total_liabilities": sum(
            (a.balance() for a in accounts.filter(account_type=Account.LIABILITY)), Decimal("0")
        ),
        "total_equity": sum(
            (a.balance() for a in accounts.filter(account_type=Account.EQUITY)), Decimal("0")
        ),
        "total_revenue": sum(
            (a.balance() for a in accounts.filter(account_type=Account.REVENUE)), Decimal("0")
        ),
        "total_expenses": sum(
            (a.balance() for a in accounts.filter(account_type=Account.EXPENSE)), Decimal("0")
        ),
        "recent_entries": JournalEntry.objects.all()[:8],
        "borrower_count": Counterparty.objects.filter(type=Counterparty.BORROWER).count(),
    }
    context["net_income"] = context["total_revenue"] - context["total_expenses"]
    return render(request, "ledger/dashboard.html", context)


# ---------------------------------------------------------------- Accounts

class AccountListView(ListView):
    model = Account
    template_name = "ledger/account_list.html"
    context_object_name = "accounts"

    def get_queryset(self):
        return Account.objects.all()


class AccountDetailView(DetailView):
    model = Account
    template_name = "ledger/account_detail.html"
    context_object_name = "account"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related(
            "journal_entry", "counterparty"
        ).order_by("-journal_entry__date", "-journal_entry__id")
        return context


def account_form_view(request, pk=None):
    account = get_object_or_404(Account, pk=pk) if pk else None
    if request.method == "POST":
        form = AccountForm(request.POST, instance=account)
        if form.is_valid():
            account = form.save()
            messages.success(request, f"Account {account.code} - {account.name} saved.")
            return redirect("ledger:account_detail", pk=account.pk)
    else:
        form = AccountForm(instance=account)
    return render(request, "ledger/account_form.html", {"form": form, "account": account})


# ------------------------------------------------------------ Counterparties

class CounterpartyListView(ListView):
    model = Counterparty
    template_name = "ledger/counterparty_list.html"
    context_object_name = "counterparties"


class CounterpartyDetailView(DetailView):
    model = Counterparty
    template_name = "ledger/counterparty_detail.html"
    context_object_name = "counterparty"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related(
            "journal_entry", "account"
        ).order_by("-journal_entry__date", "-journal_entry__id")
        return context


def counterparty_form_view(request, pk=None):
    counterparty = get_object_or_404(Counterparty, pk=pk) if pk else None
    if request.method == "POST":
        form = CounterpartyForm(request.POST, instance=counterparty)
        if form.is_valid():
            counterparty = form.save()
            messages.success(request, f"Counterparty {counterparty.name} saved.")
            return redirect("ledger:counterparty_detail", pk=counterparty.pk)
    else:
        form = CounterpartyForm(instance=counterparty)
    return render(
        request, "ledger/counterparty_form.html", {"form": form, "counterparty": counterparty}
    )


# ------------------------------------------------------------- Journal Entries

class JournalEntryListView(ListView):
    model = JournalEntry
    template_name = "ledger/journalentry_list.html"
    context_object_name = "entries"
    paginate_by = 25

    def get_queryset(self):
        return JournalEntry.objects.prefetch_related("lines")


class JournalEntryDetailView(DetailView):
    model = JournalEntry
    template_name = "ledger/journalentry_detail.html"
    context_object_name = "entry"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related("account", "counterparty")
        return context


def journalentry_form_view(request, pk=None):
    entry = get_object_or_404(JournalEntry, pk=pk) if pk else None
    if request.method == "POST":
        form = JournalEntryForm(request.POST, instance=entry)
        formset = JournalEntryLineFormSet(request.POST, instance=entry or JournalEntry())
        if form.is_valid() and formset.is_valid():
            entry = form.save()
            formset.instance = entry
            formset.save()
            messages.success(request, f"Journal entry {entry.reference} saved.")
            return redirect("ledger:journalentry_detail", pk=entry.pk)
    else:
        form = JournalEntryForm(instance=entry)
        formset = JournalEntryLineFormSet(instance=entry)
    next_reference_hint = None
    if entry is None:
        last = JournalEntry.objects.order_by("-id").first()
        next_reference_hint = f"{(last.id + 1) if last else 1:03d}"

    return render(
        request,
        "ledger/journalentry_form.html",
        {
            "form": form,
            "formset": formset,
            "entry": entry,
            "next_reference_hint": next_reference_hint,
        },
    )


def journalentry_next_reference(request):
    """Helper used by the 'new entry' template to suggest the next JE-### number."""
    last = JournalEntry.objects.order_by("-id").first()
    next_number = (last.id + 1) if last else 1
    return f"JE-{next_number:03d}"


# ----------------------------------------------------------------- Reports

def trial_balance(request):
    accounts = Account.objects.filter(is_active=True)
    rows = []
    total_debit = Decimal("0")
    total_credit = Decimal("0")
    for account in accounts:
        bal = account.balance()
        if bal == 0:
            continue
        if account.normal_balance == Account.DEBIT:
            debit, credit = (bal, Decimal("0")) if bal >= 0 else (Decimal("0"), -bal)
        else:
            credit, debit = (bal, Decimal("0")) if bal >= 0 else (Decimal("0"), -bal)
        total_debit += debit
        total_credit += credit
        rows.append({"account": account, "debit": debit, "credit": credit})
    return render(
        request,
        "ledger/trial_balance.html",
        {
            "rows": rows,
            "total_debit": total_debit,
            "total_credit": total_credit,
            "difference": total_debit - total_credit,
        },
    )


def income_statement(request):
    revenue_accounts = Account.objects.filter(account_type=Account.REVENUE, is_active=True)
    expense_accounts = Account.objects.filter(account_type=Account.EXPENSE, is_active=True)
    revenue_rows = [{"account": a, "amount": a.balance()} for a in revenue_accounts]
    expense_rows = [{"account": a, "amount": a.balance()} for a in expense_accounts]
    total_revenue = sum((r["amount"] for r in revenue_rows), Decimal("0"))
    total_expenses = sum((r["amount"] for r in expense_rows), Decimal("0"))
    return render(
        request,
        "ledger/income_statement.html",
        {
            "revenue_rows": revenue_rows,
            "expense_rows": expense_rows,
            "total_revenue": total_revenue,
            "total_expenses": total_expenses,
            "net_income": total_revenue - total_expenses,
        },
    )


def balance_sheet(request):
    asset_accounts = Account.objects.filter(account_type=Account.ASSET, is_active=True)
    liability_accounts = Account.objects.filter(account_type=Account.LIABILITY, is_active=True)
    equity_accounts = Account.objects.filter(account_type=Account.EQUITY, is_active=True)

    asset_rows = [{"account": a, "amount": a.balance()} for a in asset_accounts]
    liability_rows = [{"account": a, "amount": a.balance()} for a in liability_accounts]
    equity_rows = [{"account": a, "amount": a.balance()} for a in equity_accounts]

    total_assets = sum((r["amount"] for r in asset_rows), Decimal("0"))
    total_liabilities = sum((r["amount"] for r in liability_rows), Decimal("0"))
    total_equity_capital = sum((r["amount"] for r in equity_rows), Decimal("0"))

    revenue_total = sum(
        (a.balance() for a in Account.objects.filter(account_type=Account.REVENUE)), Decimal("0")
    )
    expense_total = sum(
        (a.balance() for a in Account.objects.filter(account_type=Account.EXPENSE)), Decimal("0")
    )
    retained_earnings = revenue_total - expense_total
    total_equity = total_equity_capital + retained_earnings

    return render(
        request,
        "ledger/balance_sheet.html",
        {
            "asset_rows": asset_rows,
            "liability_rows": liability_rows,
            "equity_rows": equity_rows,
            "total_assets": total_assets,
            "total_liabilities": total_liabilities,
            "total_equity_capital": total_equity_capital,
            "retained_earnings": retained_earnings,
            "total_equity": total_equity,
            "total_liabilities_and_equity": total_liabilities + total_equity,
            "balance_check": total_assets - (total_liabilities + total_equity),
        },
    )
