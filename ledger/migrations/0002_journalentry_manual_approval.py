# Generated migration for manual transaction approval workflow

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ledger', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='journalentry',
            name='is_manual',
            field=models.BooleanField(default=False, help_text='Manual transaction requiring approval'),
        ),
        migrations.AddField(
            model_name='journalentry',
            name='approval_status',
            field=models.CharField(
                choices=[('draft', 'Draft - Pending Review'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                default='draft',
                help_text='Approval workflow status',
                max_length=20
            ),
        ),
        migrations.AddField(
            model_name='journalentry',
            name='approval_notes',
            field=models.TextField(blank=True, help_text='Notes on approval or rejection reason'),
        ),
        migrations.AddField(
            model_name='journalentry',
            name='approved_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='journalentry',
            name='approved_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='approved_journal_entries', to=settings.AUTH_USER_MODEL),
        ),
    ]
