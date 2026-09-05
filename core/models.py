from django.db import models
from django.utils import timezone

class PaymentTransaction(models.Model):
    # Payment status choices
    PAYMENT_STATUS_SUCCESS = 'SUCCESS'
    PAYMENT_STATUS_FAILED = 'FAILED'
    PAYMENT_STATUS_PENDING = 'PENDING'

    PAYMENT_STATUS_CHOICES = [
        (PAYMENT_STATUS_SUCCESS, 'Success'),
        (PAYMENT_STATUS_FAILED, 'Failed'),
        (PAYMENT_STATUS_PENDING, 'Pending'),
    ]

    # Payment method choices
    PAYMENT_METHOD_CARD = 'CARD'
    PAYMENT_METHOD_UPI = 'UPI'
    PAYMENT_METHOD_NETBANKING = 'NETBANKING'
    PAYMENT_METHOD_WALLET = 'WALLET'

    PAYMENT_METHOD_CHOICES = [
        (PAYMENT_METHOD_CARD, 'Card'),
        (PAYMENT_METHOD_UPI, 'UPI'),
        (PAYMENT_METHOD_NETBANKING, 'Netbanking'),
        (PAYMENT_METHOD_WALLET, 'Wallet'),
    ]

    # Failure reason constants
    FAILURE_INSUFFICIENT_FUNDS = 'insufficient funds'
    FAILURE_BANK_DECLINE = 'bank decline'
    FAILURE_TIMEOUT = 'timeout'
    FAILURE_EXPIRED_PAYMENT = 'expired payment'
    FAILURE_TECHNICAL_FAILURE = 'technical failure'
    FAILURE_PAYMENT_ABANDONED = 'payment abandoned'

    FAILURE_REASON_CHOICES = [
        (FAILURE_INSUFFICIENT_FUNDS, 'Insufficient Funds'),
        (FAILURE_BANK_DECLINE, 'Bank Decline'),
        (FAILURE_TIMEOUT, 'Timeout'),
        (FAILURE_EXPIRED_PAYMENT, 'Expired Payment'),
        (FAILURE_TECHNICAL_FAILURE, 'Technical Failure'),
        (FAILURE_PAYMENT_ABANDONED, 'Payment Abandoned'),
    ]

    # Recovery status choices
    RECOVERY_NOT_ANALYZED = 'NOT_ANALYZED'
    RECOVERY_AT_RISK = 'AT_RISK'
    RECOVERY_RECOVERED = 'RECOVERED'
    RECOVERY_FAILED = 'FAILED'
    RECOVERY_ESCALATED = 'ESCALATED'

    RECOVERY_STATUS_CHOICES = [
        (RECOVERY_NOT_ANALYZED, 'Not Analyzed'),
        (RECOVERY_AT_RISK, 'At Risk'),
        (RECOVERY_RECOVERED, 'Recovered'),
        (RECOVERY_FAILED, 'Failed'),
        (RECOVERY_ESCALATED, 'Escalated'),
    ]

    # AI Failure Category Choices
    AI_CAT_TEMPORARY_FAILURE = 'TEMPORARY_FAILURE'
    AI_CAT_CUSTOMER_FUNDS = 'CUSTOMER_FUNDS'
    AI_CAT_BANK_DECLINE = 'BANK_DECLINE'
    AI_CAT_TECHNICAL_FAILURE = 'TECHNICAL_FAILURE'
    AI_CAT_EXPIRED_PAYMENT = 'EXPIRED_PAYMENT'
    AI_CAT_CUSTOMER_ABANDONMENT = 'CUSTOMER_ABANDONMENT'
    AI_CAT_UNKNOWN = 'UNKNOWN'

    AI_FAILURE_CATEGORY_CHOICES = [
        (AI_CAT_TEMPORARY_FAILURE, 'Temporary Failure'),
        (AI_CAT_CUSTOMER_FUNDS, 'Customer Funds Issue'),
        (AI_CAT_BANK_DECLINE, 'Bank Decline'),
        (AI_CAT_TECHNICAL_FAILURE, 'Technical Failure'),
        (AI_CAT_EXPIRED_PAYMENT, 'Expired Payment'),
        (AI_CAT_CUSTOMER_ABANDONMENT, 'Customer Abandonment'),
        (AI_CAT_UNKNOWN, 'Unknown / Other'),
    ]

    # AI Action Choices
    AI_ACTION_RETRY = 'RETRY'
    AI_ACTION_SEND_REMINDER = 'SEND_REMINDER'
    AI_ACTION_SEND_PAYMENT_LINK = 'SEND_PAYMENT_LINK'
    AI_ACTION_WAIT_AND_RETRY = 'WAIT_AND_RETRY'
    AI_ACTION_ESCALATE = 'ESCALATE'
    AI_ACTION_NO_ACTION = 'NO_ACTION'

    AI_ACTION_CHOICES = [
        (AI_ACTION_RETRY, 'Instant Retry'),
        (AI_ACTION_SEND_REMINDER, 'Send Reminder'),
        (AI_ACTION_SEND_PAYMENT_LINK, 'Send Payment Link'),
        (AI_ACTION_WAIT_AND_RETRY, 'Wait and Retry'),
        (AI_ACTION_ESCALATE, 'Escalate'),
        (AI_ACTION_NO_ACTION, 'No Action'),
    ]

    # AI Urgency Choices
    AI_URGENCY_HIGH = 'HIGH'
    AI_URGENCY_MEDIUM = 'MEDIUM'
    AI_URGENCY_LOW = 'LOW'

    AI_URGENCY_CHOICES = [
        (AI_URGENCY_HIGH, 'High'),
        (AI_URGENCY_MEDIUM, 'Medium'),
        (AI_URGENCY_LOW, 'Low'),
    ]

    # Fields
    transaction_id = models.CharField(max_length=64, unique=True, help_text="Unique transaction identifier")
    customer_id = models.CharField(max_length=64, help_text="Customer or account reference ID")
    amount = models.DecimalField(max_digits=12, decimal_places=2, help_text="Transaction amount")
    currency = models.CharField(max_length=10, default='INR', help_text="Transaction currency (e.g. INR)")
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default=PAYMENT_STATUS_PENDING)
    failure_reason = models.CharField(max_length=255, blank=True, null=True, help_text="Reason for payment failure if applicable")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, help_text="Payment method used")
    transaction_date = models.DateTimeField(default=timezone.now, help_text="Date and time transaction occurred")
    retry_count = models.IntegerField(default=0, help_text="Number of payment retry attempts made")
    recovery_status = models.CharField(max_length=20, choices=RECOVERY_STATUS_CHOICES, default=RECOVERY_NOT_ANALYZED)
    recovery_probability = models.FloatField(default=0.0, help_text="AI estimated recovery probability (0.0 to 1.0)")
    recovery_action = models.CharField(max_length=255, blank=True, null=True, help_text="Recommended or taken recovery action")
    recovered_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, help_text="Amount successfully recovered")
    
    # AI Analysis Specific Fields
    ai_failure_category = models.CharField(max_length=50, choices=AI_FAILURE_CATEGORY_CHOICES, blank=True, null=True, help_text="AI classified failure category")
    ai_explanation = models.TextField(blank=True, null=True, help_text="AI generated explanation of failure cause")
    ai_reasoning = models.TextField(blank=True, null=True, help_text="AI detailed reasoning for recommended action")
    ai_urgency = models.CharField(max_length=20, choices=AI_URGENCY_CHOICES, blank=True, null=True, help_text="Urgency level of recovery")
    ai_analyzed_at = models.DateTimeField(blank=True, null=True, help_text="Timestamp when AI analysis was performed")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-transaction_date']
        verbose_name = 'Payment Transaction'
        verbose_name_plural = 'Payment Transactions'

    def __str__(self):
        return f"{self.transaction_id} - {self.customer_id} ({self.amount} {self.currency}) [{self.payment_status}]"


class RecoveryDecision(models.Model):
    # Decision Action Choices
    DECISION_INSTANT_RETRY = 'INSTANT_RETRY'
    DECISION_SCHEDULED_RETRY = 'SCHEDULED_RETRY'
    DECISION_SEND_WHATSAPP_NUDGE = 'SEND_WHATSAPP_NUDGE'
    DECISION_SEND_PAYMENT_LINK = 'SEND_PAYMENT_LINK'
    DECISION_ESCALATE_MANUAL_REVIEW = 'ESCALATE_MANUAL_REVIEW'
    DECISION_NO_ACTION = 'NO_ACTION'

    DECISION_CHOICES = [
        (DECISION_INSTANT_RETRY, 'Instant Gateway Retry'),
        (DECISION_SCHEDULED_RETRY, 'Scheduled Off-Peak Retry'),
        (DECISION_SEND_WHATSAPP_NUDGE, 'Send WhatsApp Nudge'),
        (DECISION_SEND_PAYMENT_LINK, 'Send Multi-Channel Payment Link'),
        (DECISION_ESCALATE_MANUAL_REVIEW, 'Escalate for Manual Review'),
        (DECISION_NO_ACTION, 'No Recovery Action'),
    ]

    transaction = models.OneToOneField(
        PaymentTransaction,
        on_delete=models.CASCADE,
        related_name='recovery_decision',
        help_text="Target payment transaction"
    )
    decision = models.CharField(
        max_length=50,
        choices=DECISION_CHOICES,
        help_text="System calculated recovery decision"
    )
    reason = models.TextField(help_text="Business rule rationale explaining why this action was selected")
    confidence = models.FloatField(default=0.0, help_text="Engine confidence score (0.0 to 1.0)")
    executed = models.BooleanField(default=False, help_text="Whether simulated action has been executed")
    execution_result = models.TextField(blank=True, null=True, help_text="Result of simulated action execution")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Recovery Decision'
        verbose_name_plural = 'Recovery Decisions'

    def __str__(self):
        return f"Decision for {self.transaction.transaction_id}: {self.get_decision_display()} (Executed: {self.executed})"


class AuditLog(models.Model):
    EVENT_PAYMENT_DETECTED = 'PAYMENT_DETECTED'
    EVENT_AI_ANALYZED = 'AI_ANALYZED'
    EVENT_RECOVERY_DECIDED = 'RECOVERY_DECIDED'
    EVENT_RECOVERY_EXECUTED = 'RECOVERY_EXECUTED'
    EVENT_RECOVERY_SUCCESS = 'RECOVERY_SUCCESS'
    EVENT_RECOVERY_FAILED = 'RECOVERY_FAILED'
    EVENT_ESCALATED = 'ESCALATED'

    # Legacy / Internal stage choices
    EVENT_DETECT = 'DETECT'
    EVENT_ANALYZE = 'ANALYZE'
    EVENT_DECIDE = 'DECIDE'
    EVENT_ACT = 'ACT'
    EVENT_MEASURE = 'MEASURE'
    EVENT_LOG = 'LOG'
    EVENT_RECOVERY_COMPLETE = 'RECOVERY_COMPLETE'
    EVENT_BATCH_RECOVERY = 'BATCH_RECOVERY'
    EVENT_DATABASE_SEED = 'DATABASE_SEED'
    EVENT_APP_INIT = 'APP_INIT'

    EVENT_TYPE_CHOICES = [
        (EVENT_PAYMENT_DETECTED, 'Payment Detected'),
        (EVENT_AI_ANALYZED, 'AI Analyzed'),
        (EVENT_RECOVERY_DECIDED, 'Recovery Decided'),
        (EVENT_RECOVERY_EXECUTED, 'Recovery Executed'),
        (EVENT_RECOVERY_SUCCESS, 'Recovery Success'),
        (EVENT_RECOVERY_FAILED, 'Recovery Failed'),
        (EVENT_ESCALATED, 'Escalated'),
        (EVENT_DETECT, 'Detect Stage'),
        (EVENT_ANALYZE, 'Analyze Stage'),
        (EVENT_DECIDE, 'Decide Stage'),
        (EVENT_ACT, 'Act Stage'),
        (EVENT_MEASURE, 'Measure Stage'),
        (EVENT_LOG, 'Log Stage'),
        (EVENT_RECOVERY_COMPLETE, 'Recovery Complete'),
        (EVENT_BATCH_RECOVERY, 'Batch Recovery'),
        (EVENT_DATABASE_SEED, 'Database Seed'),
        (EVENT_APP_INIT, 'App Init'),
    ]

    STATUS_SUCCESS = 'SUCCESS'
    STATUS_FAILED = 'FAILED'
    STATUS_ESCALATED = 'ESCALATED'
    STATUS_INFO = 'INFO'

    STATUS_CHOICES = [
        (STATUS_SUCCESS, 'Success'),
        (STATUS_FAILED, 'Failed'),
        (STATUS_ESCALATED, 'Escalated'),
        (STATUS_INFO, 'Info'),
    ]

    transaction = models.ForeignKey(
        PaymentTransaction,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='audit_logs',
        help_text="Target transaction associated with event if applicable"
    )
    event_type = models.CharField(max_length=50, choices=EVENT_TYPE_CHOICES, default=EVENT_LOG)
    target_reference = models.CharField(max_length=100, help_text="Target transaction ID or system module")
    action = models.CharField(max_length=100, blank=True, null=True, help_text="Recovery action executed")
    ai_recommendation = models.CharField(max_length=100, blank=True, null=True, help_text="AI recommended action strategy")
    final_decision = models.CharField(max_length=100, blank=True, null=True, help_text="Final bounded decision code")
    reason = models.TextField(blank=True, null=True, help_text="Detailed rationale explaining decision/action")
    confidence = models.FloatField(default=0.0, help_text="Confidence or recovery probability score (0.0 to 1.0)")
    result = models.CharField(max_length=50, blank=True, null=True, help_text="Execution or evaluation outcome result")
    action_details = models.TextField(blank=True, null=True, help_text="Detailed description of the logged event or step")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_INFO)
    performed_by = models.CharField(max_length=50, default='AI_AGENT', help_text="Entity performing action")
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.event_type} - {self.target_reference} ({self.status})"
