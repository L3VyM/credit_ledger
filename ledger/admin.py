from django.contrib import admin
from django.utils import timezone

from .forms import BaseJournalEntryLineFormSet
from .models import Account, Counterparty, JournalEntry, JournalEntryLine


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "account_type", "normal_balance", "current_balance", "is_active")
    list_filter = ("account_type", "normal_balance", "is_active")
    list_editable = ("is_active",)
    search_fields = ("code", "name")
    ordering = ("code",)
    actions = ("activate_accounts", "deactivate_accounts")

    def current_balance(self, obj):
        return obj.balance()
    current_balance.short_description = "Balance"

    @admin.action(description="Mark selected accounts as active")
    def activate_accounts(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description="Mark selected accounts as inactive")
    def deactivate_accounts(self, request, queryset):
        queryset.update(is_active=False)


@admin.register(Counterparty)
class CounterpartyAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "is_active")
    list_filter = ("type", "is_active")
    list_editable = ("is_active",)
    search_fields = ("name",)
    actions = ("activate_counterparties", "deactivate_counterparties")

    @admin.action(description="Mark selected counterparties as active")
    def activate_counterparties(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description="Mark selected counterparties as inactive")
    def deactivate_counterparties(self, request, queryset):
        queryset.update(is_active=False)


class JournalEntryLineInline(admin.TabularInline):
    model = JournalEntryLine
    formset = BaseJournalEntryLineFormSet
    extra = 2
    autocomplete_fields = ("account", "counterparty")
    fields = ("account", "counterparty", "description", "debit", "credit")


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ("reference", "date", "description", "is_manual", "approval_status", "total_debit", "total_credit", "variance", "balanced")
    list_filter = ("date", "is_manual", "approval_status")
    readonly_fields = ("created_at", "total_debit", "total_credit", "variance", "balanced", "approved_at")
    search_fields = ("reference", "description", "lines__account__name", "lines__counterparty__name")
    date_hierarchy = "date"
    ordering = ("-date", "-id")
    inlines = [JournalEntryLineInline]
    
    fieldsets = (
        ("Entry", {"fields": ("date", "reference", "description")}),
        ("Manual Transaction", {
            "fields": ("is_manual", "approval_status", "approval_notes", "approved_by", "approved_at"),
            "classes": ("collapse",)
        }),
        ("Control Totals", {"fields": ("total_debit", "total_credit", "variance", "balanced", "created_at")}),
    )
    
    actions = ("approve_manual_entries", "reject_manual_entries")

    def balanced(self, obj):
        if obj is None:
            return False
        return obj.is_balanced()
    balanced.boolean = True

    def variance(self, obj):
        if obj is None:
            return "-"
        return obj.total_debit() - obj.total_credit()
    variance.short_description = "Debit - Credit"
    
    @admin.action(description="Approve selected manual transactions")
    def approve_manual_entries(self, request, queryset):
        manual_entries = queryset.filter(is_manual=True, approval_status=JournalEntry.DRAFT)
        updated = manual_entries.update(
            approval_status=JournalEntry.APPROVED,
            approved_by=request.user,
            approved_at=timezone.now()
        )
        self.message_user(request, f"{updated} manual transaction(s) approved.")
    
    @admin.action(description="Reject selected manual transactions")
    def reject_manual_entries(self, request, queryset):
        manual_entries = queryset.filter(is_manual=True, approval_status=JournalEntry.DRAFT)
        updated = manual_entries.update(
            approval_status=JournalEntry.REJECTED,
            approved_by=request.user,
            approved_at=timezone.now()
        )
        self.message_user(request, f"{updated} manual transaction(s) rejected.")


@admin.register(JournalEntryLine)
class JournalEntryLineAdmin(admin.ModelAdmin):
    list_display = (
        "journal_entry",
        "entry_date",
        "account",
        "counterparty",
        "description",
        "debit",
        "credit",
    )
    list_filter = ("journal_entry__date", "account__account_type", "counterparty__type")
    autocomplete_fields = ("journal_entry", "account", "counterparty")
    search_fields = (
        "journal_entry__reference",
        "journal_entry__description",
        "account__code",
        "account__name",
        "counterparty__name",
        "description",
    )
    date_hierarchy = "journal_entry__date"

    def entry_date(self, obj):
        return obj.journal_entry.date
    entry_date.short_description = "Date"


admin.site.site_header = "Credit Business Accounting"
admin.site.site_title = "Credit Business Accounting"
admin.site.index_title = "Ledger Administration"
