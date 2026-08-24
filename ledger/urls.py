from django.urls import path
from . import views

app_name = "ledger"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    path("accounts/", views.AccountListView.as_view(), name="account_list"),
    path("accounts/new/", views.account_form_view, name="account_create"),
    path("accounts/<int:pk>/", views.AccountDetailView.as_view(), name="account_detail"),
    path("accounts/<int:pk>/edit/", views.account_form_view, name="account_update"),

    path("counterparties/", views.CounterpartyListView.as_view(), name="counterparty_list"),
    path("counterparties/new/", views.counterparty_form_view, name="counterparty_create"),
    path(
        "counterparties/<int:pk>/",
        views.CounterpartyDetailView.as_view(),
        name="counterparty_detail",
    ),
    path(
        "counterparties/<int:pk>/edit/",
        views.counterparty_form_view,
        name="counterparty_update",
    ),

    path("entries/", views.JournalEntryListView.as_view(), name="journalentry_list"),
    path("entries/new/", views.journalentry_form_view, name="journalentry_create"),
    path(
        "entries/<int:pk>/",
        views.JournalEntryDetailView.as_view(),
        name="journalentry_detail",
    ),
    path(
        "entries/<int:pk>/edit/",
        views.journalentry_form_view,
        name="journalentry_update",
    ),
    path("entries/<int:pk>/approve/",views.journalentry_form_view,name="journalentry_approve",),



    path("quick/income/", views.quick_income_view, name="quick_income"),
    path("quick/expense/", views.quick_expense_view, name="quick_expense"),
    path("quick/transfer/", views.quick_transfer_view, name="quick_transfer"),
    path("quick/withdrawal/", views.quick_withdrawal_view, name="quick_withdrawal"),
    

    path("cash-flow/", views.cash_flow_view, name="cash_flow"),

    path("reports/trial-balance/", views.trial_balance, name="trial_balance"),
    path("reports/income-statement/", views.income_statement, name="income_statement"),
    path("reports/balance-sheet/", views.balance_sheet, name="balance_sheet"),
]
