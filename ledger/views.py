from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.generic import DetailView, ListView
from django.http import Http404

from .forms import *
from .models import Account, Counterparty, JournalEntry


@login_required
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
        "pending_manual_transactions": JournalEntry.objects.filter(
            is_manual=True,
            approval_status=JournalEntry.DRAFT
        ).order_by("-date")[:5],
    }
    context["net_income"] = context["total_revenue"] - context["total_expenses"]
    return render(request, "pages/dashboard.html", context)


# ---------------------------------------------------------------- Accounts

class AccountListView(LoginRequiredMixin, ListView):
    model = Account
    template_name = "pages/account_list.html"
    context_object_name = "accounts"

    def get_queryset(self):
        return Account.objects.all()


class AccountDetailView(LoginRequiredMixin, DetailView):
    model = Account
    template_name = "pages/account_detail.html"
    context_object_name = "account"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related(
            "journal_entry", "counterparty"
        ).order_by("-journal_entry__date", "-journal_entry__id")
        return context


@login_required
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
    return render(request, "pages/account_form.html", {"form": form, "account": account})


# ------------------------------------------------------------ Counterparties

class CounterpartyListView(LoginRequiredMixin, ListView):
    model = Counterparty
    template_name = "pages/counterparty_list.html"
    context_object_name = "counterparties"


class CounterpartyDetailView(LoginRequiredMixin, DetailView):
    model = Counterparty
    template_name = "pages/counterparty_detail.html"
    context_object_name = "counterparty"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related(
            "journal_entry", "account"
        ).order_by("-journal_entry__date", "-journal_entry__id")
        return context


@login_required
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
        request, "pages/counterparty_form.html", {"form": form, "counterparty": counterparty}
    )


# ------------------------------------------------------------- Journal Entries

class JournalEntryListView(LoginRequiredMixin, ListView):
    model = JournalEntry
    template_name = "pages/journalentry_list.html"
    context_object_name = "entries"
    paginate_by = 25

    def get_queryset(self):
        queryset = JournalEntry.objects.prefetch_related("lines")
        
        # Filter by approval status if specified
        status_filter = self.request.GET.get('status')
        if status_filter in ['draft', 'approved', 'rejected']:
            queryset = queryset.filter(approval_status=status_filter)
        
        # Filter by is_manual if specified
        manual_filter = self.request.GET.get('manual')
        if manual_filter == 'true':
            queryset = queryset.filter(is_manual=True)
        elif manual_filter == 'false':
            queryset = queryset.filter(is_manual=False)
        
        return queryset.order_by("-date", "-id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['current_status'] = self.request.GET.get('status', '')
        context['pending_count'] = JournalEntry.objects.filter(
            is_manual=True,
            approval_status=JournalEntry.DRAFT
        ).count()
        return context


class JournalEntryDetailView(LoginRequiredMixin, DetailView):
    model = JournalEntry
    template_name = "pages/journalentry_detail.html"
    context_object_name = "entry"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related("account", "counterparty")
        # Show approval information if this is a manual entry
        if self.object.is_manual:
            context["show_approval"] = True
        return context


@login_required
def journalentry_form_view(request, pk=None):
    entry = get_object_or_404(JournalEntry, pk=pk) if pk else None
    if request.method == "POST":
        form = JournalEntryForm(request.POST, instance=entry)
        formset = JournalEntryLineFormSet(request.POST, instance=entry or JournalEntry())
        if form.is_valid() and formset.is_valid():
            entry = form.save(commit=False)
            
            # Set manual/approval fields based on checkbox
            if form.cleaned_data.get('requires_approval'):
                entry.is_manual = True
                entry.approval_status = JournalEntry.DRAFT
            else:
                entry.is_manual = False
                entry.approval_status = JournalEntry.APPROVED
            
            entry.save()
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
        "pages/journalentry_form.html",
        {
            "form": form,
            "formset": formset,
            "entry": entry,
            "next_reference_hint": next_reference_hint,
        },
    )


@login_required
def journalentry_next_reference(request):
    """Helper used by the 'new entry' template to suggest the next JE-### number."""
    last = JournalEntry.objects.order_by("-id").first()
    next_number = (last.id + 1) if last else 1
    return f"JE-{next_number:03d}"


# ----------------------------------------------------------------- Reports

@login_required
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
        "pages/trial_balance.html",
        {
            "rows": rows,
            "total_debit": total_debit,
            "total_credit": total_credit,
            "difference": total_debit - total_credit,
        },
    )


@login_required
def income_statement(request):
    revenue_accounts = Account.objects.filter(account_type=Account.REVENUE, is_active=True)
    expense_accounts = Account.objects.filter(account_type=Account.EXPENSE, is_active=True)
    revenue_rows = [{"account": a, "amount": a.balance()} for a in revenue_accounts]
    expense_rows = [{"account": a, "amount": a.balance()} for a in expense_accounts]
    total_revenue = sum((r["amount"] for r in revenue_rows), Decimal("0"))
    total_expenses = sum((r["amount"] for r in expense_rows), Decimal("0"))
    return render(
        request,
        "pages/income_statement.html",
        {
            "revenue_rows": revenue_rows,
            "expense_rows": expense_rows,
            "total_revenue": total_revenue,
            "total_expenses": total_expenses,
            "net_income": total_revenue - total_expenses,
        },
    )


@login_required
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
        "pages/balance_sheet.html",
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


# --------------------------------------------------------- Manual Transactions

class ManualTransactionListView(LoginRequiredMixin, ListView):
    """List all manual transactions pending approval."""
    model = JournalEntry
    template_name = "pages/manual_transaction_list.html"
    context_object_name = "transactions"
    paginate_by = 25

    def get_queryset(self):
        return JournalEntry.objects.filter(is_manual=True).prefetch_related("lines").order_by("-date", "-id")


class ManualTransactionDetailView(LoginRequiredMixin, DetailView):
    """View details of a single manual transaction."""
    model = JournalEntry
    template_name = "pages/manual_transaction_detail.html"
    context_object_name = "transaction"

    def get_queryset(self):
        return JournalEntry.objects.filter(is_manual=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.select_related("account", "counterparty")
        return context


@login_required
def manual_transaction_create_view(request):
    """Create a new manual transaction requiring approval."""
    if request.method == "POST":
        form = ManualJournalEntryForm(request.POST)
        formset = JournalEntryLineFormSet(request.POST, instance=JournalEntry())
        if form.is_valid() and formset.is_valid():
            entry = form.save(commit=False)
            entry.is_manual = True
            entry.approval_status = JournalEntry.DRAFT
            entry.save()
            formset.instance = entry
            formset.save()
            messages.success(
                request,
                f"Manual transaction {entry.reference} created and awaiting approval."
            )
            return redirect("ledger:manual_transaction_detail", pk=entry.pk)
    else:
        form = ManualJournalEntryForm()
        formset = JournalEntryLineFormSet(instance=JournalEntry())

    last = JournalEntry.objects.order_by("-id").first()
    next_reference_hint = f"JE-{(last.id + 1) if last else 1:03d}"

    return render(
        request,
        "pages/manual_transaction_form.html",
        {
            "form": form,
            "formset": formset,
            "next_reference_hint": next_reference_hint,
            "title": "Create Manual Transaction",
        },
    )


@login_required
def manual_transaction_approve_view(request, pk):
    """Approve or reject a manual transaction."""
    transaction = get_object_or_404(JournalEntry, pk=pk, is_manual=True)

    if transaction.approval_status != JournalEntry.DRAFT:
        messages.warning(request, f"This transaction has already been {transaction.approval_status}.")
        return redirect("ledger:manual_transaction_detail", pk=transaction.pk)

    if request.method == "POST":
        form = ManualTransactionApprovalForm(request.POST, instance=transaction)
        if form.is_valid():
            action = request.POST.get("action")
            notes = form.cleaned_data.get("approval_notes", "")

            if action == "approve":
                transaction.approval_status = JournalEntry.APPROVED
                status_text = "approved"
            elif action == "reject":
                transaction.approval_status = JournalEntry.REJECTED
                status_text = "rejected"
            else:
                messages.error(request, "Invalid action.")
                return redirect("ledger:manual_transaction_approve", pk=transaction.pk)

            transaction.approved_by = request.user
            transaction.approved_at = timezone.now()
            transaction.approval_notes = notes
            transaction.save()

            messages.success(
                request,
                f"Manual transaction {transaction.reference} has been {status_text}."
            )
            return redirect("ledger:manual_transaction_detail", pk=transaction.pk)
    else:
        form = ManualTransactionApprovalForm(instance=transaction)

    return render(
        request,
        "pages/manual_transaction_approve.html",
        {
            "form": form,
            "transaction": transaction,
            "lines": transaction.lines.select_related("account", "counterparty"),
        },
    )


# --------------------------------------------------------- Quick Transactions

def _create_quick_journal_entry(transaction_type, form_data):
    """Helper to create journal entry from quick transaction form data."""
    from django.core.exceptions import ValidationError
    
    # Create reference
    last = JournalEntry.objects.order_by("-id").first()
    reference = f"JE-{(last.id + 1) if last else 1:03d}"
    
    entry = JournalEntry(
        date=form_data['date'],
        reference=reference,
        description=form_data['description'],
        is_manual=True,
        approval_status=JournalEntry.DRAFT
    )
    entry.save()
    
    try:
        if transaction_type == 'income':
            # Income: Credit revenue, Debit asset
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['deposit_account'],
                counterparty=form_data.get('counterparty'),
                description=form_data['description'],
                debit=form_data['amount']
            )
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['revenue_account'],
                counterparty=form_data.get('counterparty'),
                description=form_data['description'],
                credit=form_data['amount']
            )
        
        elif transaction_type == 'expense':
            # Expense: Debit expense, Credit asset
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['expense_account'],
                counterparty=form_data.get('counterparty'),
                description=form_data['description'],
                debit=form_data['amount']
            )
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['pay_from_account'],
                counterparty=form_data.get('counterparty'),
                description=form_data['description'],
                credit=form_data['amount']
            )
        
        elif transaction_type == 'transfer':
            # Transfer: Debit to_account, Credit from_account
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['to_account'],
                description=form_data['description'],
                debit=form_data['amount']
            )
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['from_account'],
                description=form_data['description'],
                credit=form_data['amount']
            )
        
        elif transaction_type == 'withdrawal':
            # Withdrawal: Debit asset, Credit liability
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['receive_account'],
                description=form_data['description'],
                debit=form_data['amount']
            )
            JournalEntryLine.objects.create(
                journal_entry=entry,
                account=form_data['source_account'],
                description=form_data['description'],
                credit=form_data['amount']
            )
    
    except Exception as e:
        entry.delete()
        raise ValidationError(f"Failed to create transaction: {str(e)}")
    
    return entry


@login_required
def quick_income_view(request):
    """Quick entry for income/revenue transactions."""
    if request.method == "POST":
        form = QuickIncomeForm(request.POST)
        if form.is_valid():
            try:
                entry = _create_quick_journal_entry('income', form.cleaned_data)
                messages.success(request, f"Income transaction {entry.reference} created successfully!")
                return redirect("ledger:manual_transaction_detail", pk=entry.pk)
            except Exception as e:
                messages.error(request, str(e))
    else:
        form = QuickIncomeForm()
    
    return render(request, "pages/quick_transaction.html", {
        "form": form,
        "title": "Record Income",
        "type": "income",
        "icon": "bi-arrow-down-circle",
        "description": "Record money received from sales, fees, or other revenue sources",
    })


@login_required
def quick_expense_view(request):
    """Quick entry for expense transactions."""
    if request.method == "POST":
        form = QuickExpenseForm(request.POST)
        if form.is_valid():
            try:
                entry = _create_quick_journal_entry('expense', form.cleaned_data)
                messages.success(request, f"Expense transaction {entry.reference} created successfully!")
                return redirect("ledger:manual_transaction_detail", pk=entry.pk)
            except Exception as e:
                messages.error(request, str(e))
    else:
        form = QuickExpenseForm()
    
    return render(request, "pages/quick_transaction.html", {
        "form": form,
        "title": "Record Expense",
        "type": "expense",
        "icon": "bi-arrow-up-circle",
        "description": "Record business expenses, fees, or payments",
    })


@login_required
def quick_transfer_view(request):
    """Quick entry for account transfers."""
    if request.method == "POST":
        form = QuickTransferForm(request.POST)
        if form.is_valid():
            try:
                entry = _create_quick_journal_entry('transfer', form.cleaned_data)
                messages.success(request, f"Transfer {entry.reference} created successfully!")
                return redirect("ledger:manual_transaction_detail", pk=entry.pk)
            except Exception as e:
                messages.error(request, str(e))
    else:
        form = QuickTransferForm()
    
    return render(request, "pages/quick_transaction.html", {
        "form": form,
        "title": "Transfer Between Accounts",
        "type": "transfer",
        "icon": "bi-arrow-left-right",
        "description": "Move funds between bank or asset accounts",
    })


@login_required
def quick_withdrawal_view(request):
    """Quick entry for loan withdrawals and draws."""
    if request.method == "POST":
        form = QuickWithdrawalForm(request.POST)
        if form.is_valid():
            try:
                entry = _create_quick_journal_entry('withdrawal', form.cleaned_data)
                messages.success(request, f"Withdrawal {entry.reference} created successfully!")
                return redirect("ledger:manual_transaction_detail", pk=entry.pk)
            except Exception as e:
                messages.error(request, str(e))
    else:
        form = QuickWithdrawalForm()
    
    return render(request, "pages/quick_transaction.html", {
        "form": form,
        "title": "Record Loan Withdrawal",
        "type": "withdrawal",
        "icon": "bi-cash-coin",
        "description": "Record loan disbursements or owner draws",
    })


@login_required
def cash_flow_view(request):
    """View cash flow and account movements."""
    # Get all manual transactions
    manual_transactions = JournalEntry.objects.filter(
        is_manual=True,
        approval_status=JournalEntry.APPROVED
    ).prefetch_related("lines").order_by("-date")
    
    # Calculate flows by account
    flows_by_account = {}
    for transaction in manual_transactions:
        for line in transaction.lines.all():
            account_id = line.account.id
            if account_id not in flows_by_account:
                flows_by_account[account_id] = {
                    'account': line.account,
                    'inflows': Decimal('0'),
                    'outflows': Decimal('0'),
                    'transactions': []
                }
            
            flow_data = flows_by_account[account_id]
            
            if line.debit:
                flow_data['inflows'] += line.debit
            if line.credit:
                flow_data['outflows'] += line.credit
            
            flow_data['transactions'].append({
                'entry': transaction,
                'line': line,
                'flow_type': 'in' if line.debit else 'out',
                'amount': line.debit or line.credit,
            })
    
    # Sort by net flow
    sorted_flows = sorted(
        flows_by_account.values(),
        key=lambda x: (x['inflows'] - x['outflows']),
        reverse=True
    )
    
    # Summary statistics
    total_inflows = sum(f['inflows'] for f in flows_by_account.values())
    total_outflows = sum(f['outflows'] for f in flows_by_account.values())
    net_flow = total_inflows - total_outflows
    
    return render(request, "pages/cash_flow.html", {
        "flows": sorted_flows,
        "total_inflows": total_inflows,
        "total_outflows": total_outflows,
        "net_flow": net_flow,
        "transaction_count": manual_transactions.count(),
    })
