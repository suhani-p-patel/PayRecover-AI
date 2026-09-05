from django.contrib import admin
from .models import PaymentTransaction, RecoveryDecision, AuditLog

@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = (
        'transaction_id',
        'customer_id',
        'amount',
        'currency',
        'payment_status',
        'failure_reason',
        'ai_failure_category',
        'recovery_status',
        'recovery_probability',
        'ai_urgency',
        'transaction_date',
    )
    list_filter = (
        'payment_status',
        'recovery_status',
        'ai_failure_category',
        'ai_urgency',
        'payment_method',
        'failure_reason',
        'transaction_date',
    )
    search_fields = (
        'transaction_id',
        'customer_id',
        'failure_reason',
        'recovery_action',
        'ai_explanation',
        'ai_reasoning',
    )
    readonly_fields = ('created_at', 'updated_at', 'ai_analyzed_at')
    ordering = ('-transaction_date',)
    list_per_page = 25


@admin.register(RecoveryDecision)
class RecoveryDecisionAdmin(admin.ModelAdmin):
    list_display = (
        'transaction',
        'decision',
        'confidence',
        'executed',
        'created_at',
    )
    list_filter = (
        'decision',
        'executed',
        'created_at',
    )
    search_fields = (
        'transaction__transaction_id',
        'transaction__customer_id',
        'reason',
        'execution_result',
    )
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-created_at',)
    list_per_page = 25


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        'timestamp',
        'event_type',
        'target_reference',
        'action',
        'ai_recommendation',
        'final_decision',
        'confidence',
        'result',
        'status',
        'performed_by',
    )
    list_filter = (
        'event_type',
        'status',
        'performed_by',
        'timestamp',
    )
    search_fields = (
        'target_reference',
        'action',
        'ai_recommendation',
        'final_decision',
        'reason',
        'action_details',
        'performed_by',
    )
    ordering = ('-timestamp',)
    list_per_page = 25




