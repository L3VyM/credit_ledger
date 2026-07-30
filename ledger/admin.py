from django.contrib import admin
from .models import Account, Counterparty, JournalEntry, JournalEntryLine


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "account_type", "normal_balance", "current_balance", "is_active")
    list_filter = ("account_type", "normal_balance", "is_active")
    search_fields = ("code", "name")
    ordering = ("code",)

    def current_balance(self, obj):
        return obj.balance()
    current_balance.short_description = "Balance"


@admin.register(Counterparty)
class CounterpartyAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "is_active")
    list_filter = ("type", "is_active")
    search_fields = ("name",)


class JournalEntryLineInline(admin.TabularInline):
    model = JournalEntryLine
    extra = 2
    autocomplete_fields = ("account", "counterparty")


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ("reference", "date", "description", "total_debit", "total_credit", "balanced")
    list_filter = ("date",)
    search_fields = ("reference", "description", "lines__account__name", "lines__counterparty__name")
    date_hierarchy = "date"
    inlines = [JournalEntryLineInline]

    def balanced(self, obj):
        return obj.is_balanced()
    balanced.boolean = True


admin.site.site_header = "Credit Business Accounting"
admin.site.site_title = "Credit Business Accounting"
admin.site.index_title = "Ledger Administration"
