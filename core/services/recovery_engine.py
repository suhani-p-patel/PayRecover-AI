import logging
from decimal import Decimal
from django.utils import timezone
from core.models import PaymentTransaction, RecoveryDecision

logger = logging.getLogger(__name__)

class RecoveryDecisionEngine:
    """
    Bounded AI Recovery Decision Engine.
    Applies strict business safety rules to convert AI analysis into actionable, simulated recovery strategies.
    """

    @classmethod
    def evaluate_transaction(cls, transaction):
        """
        Evaluates a PaymentTransaction and returns a saved RecoveryDecision instance.
        """
        amount = Decimal(str(transaction.amount))
        retry_count = transaction.retry_count
        probability = float(transaction.recovery_probability or 0.0)
        category = (transaction.ai_failure_category or 'UNKNOWN').upper()
        reason_text = (transaction.failure_reason or '').lower()
        ai_action = (transaction.recovery_action or '').upper()

        decision_code = RecoveryDecision.DECISION_NO_ACTION
        rule_reason = ""
        confidence_score = 0.50

        # Rule 1: Max Retries Exceeded Guard (Retry Cap Safety)
        if retry_count >= 3:
            decision_code = RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW
            confidence_score = 0.95
            rule_reason = (
                f"SAFETY RULE TRIGGERED: Maximum retry cap of 3 attempts reached (Current retries: {retry_count}). "
                f"Automated retries halted to prevent card blocking or bank penalties. Escalated for manual review."
            )

        # Rule 2: Low Probability / Confidence Guard (< 30%)
        elif probability < 0.30 and transaction.payment_status == PaymentTransaction.PAYMENT_STATUS_FAILED:
            decision_code = RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW
            confidence_score = 0.90
            rule_reason = (
                f"SAFETY RULE TRIGGERED: AI recovery probability ({round(probability * 100, 1)}%) is below the automated threshold (30%). "
                f"Flagged for manual review to prevent customer friction."
            )

        # Rule 3: High Amount Uncertainty Guard (>= ₹10,000 & confidence < 75%)
        elif amount >= Decimal('10000.00') and probability < 0.75:
            decision_code = RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW
            confidence_score = 0.88
            rule_reason = (
                f"SAFETY RULE TRIGGERED: High-value transaction (INR {amount:,.2f}) with moderate/uncertain AI confidence ({round(probability * 100, 1)}%). "
                f"Escalated for human operator authorization prior to retry execution."
            )


        # Rule 4: Transient Technical / Gateway Timeout Rule
        elif category in ['TECHNICAL_FAILURE', 'TEMPORARY_FAILURE'] or 'timeout' in reason_text or 'technical' in reason_text:
            if retry_count < 2:
                decision_code = RecoveryDecision.DECISION_INSTANT_RETRY
                confidence_score = 0.92
                rule_reason = (
                    f"BUSINESS RULE TRIGGERED: Transient gateway/network failure detected (Reason: {transaction.failure_reason}). "
                    f"Initiating instant automated retry on backup gateway node."
                )
            else:
                decision_code = RecoveryDecision.DECISION_SCHEDULED_RETRY
                confidence_score = 0.85
                rule_reason = (
                    f"BUSINESS RULE TRIGGERED: Repeated technical failures detected. "
                    f"Scheduling off-peak retry to allow gateway recovery."
                )

        # Rule 5: Customer Abandonment Rule
        elif category == 'CUSTOMER_ABANDONMENT' or 'abandoned' in reason_text:
            decision_code = RecoveryDecision.DECISION_SEND_WHATSAPP_NUDGE
            confidence_score = 0.85
            rule_reason = (
                f"BUSINESS RULE TRIGGERED: Checkout session abandoned by customer. "
                f"Dispatching interactive WhatsApp reminder nudge with one-click payment link."
            )

        # Rule 6: Customer Funds Rule (Insufficient Balance)
        elif category == 'CUSTOMER_FUNDS' or 'insufficient' in reason_text:
            decision_code = RecoveryDecision.DECISION_SCHEDULED_RETRY
            confidence_score = 0.80
            rule_reason = (
                f"BUSINESS RULE TRIGGERED: Insufficient account balance reported. "
                f"Suppressing immediate retries; scheduling off-peak retry aligned with standard salary cycles."
            )

        # Rule 7: Bank Security Decline Rule
        elif category == 'BANK_DECLINE' or 'decline' in reason_text:
            decision_code = RecoveryDecision.DECISION_SEND_PAYMENT_LINK
            confidence_score = 0.78
            rule_reason = (
                f"BUSINESS RULE TRIGGERED: Issuing bank declined direct charge attempt. "
                f"Suppressing card retries and issuing multi-channel UPI/Netbanking payment link."
            )

        # Rule 8: High Probability Prioritization (>= 80%)
        elif probability >= 0.80:
            if 'RETRY' in ai_action:
                decision_code = RecoveryDecision.DECISION_INSTANT_RETRY
            elif 'LINK' in ai_action or 'REMINDER' in ai_action:
                decision_code = RecoveryDecision.DECISION_SEND_PAYMENT_LINK
            else:
                decision_code = RecoveryDecision.DECISION_INSTANT_RETRY
            confidence_score = round(probability, 2)
            rule_reason = (
                f"BUSINESS RULE TRIGGERED: High AI recovery confidence ({round(probability * 100, 1)}%). "
                f"Prioritizing immediate automated recovery pipeline."
            )

        # Rule 9: Default Fallback Rule
        else:
            decision_code = RecoveryDecision.DECISION_SEND_PAYMENT_LINK
            confidence_score = 0.60
            rule_reason = (
                f"DEFAULT BUSINESS RULE: Standard recovery protocol applied. "
                f"Generating multi-channel payment link for customer."
            )

        # Get or create RecoveryDecision model instance
        decision_obj, _ = RecoveryDecision.objects.get_or_create(transaction=transaction)
        decision_obj.decision = decision_code
        decision_obj.reason = rule_reason
        decision_obj.confidence = confidence_score
        decision_obj.save()

        return decision_obj

    @classmethod
    def execute_simulated_decision(cls, transaction):
        """
        Simulates execution of the RecoveryDecision in sandbox (No real gateway calls).
        """
        decision_obj = cls.evaluate_transaction(transaction)

        if decision_obj.executed:
            return decision_obj

        decision_name = decision_obj.get_decision_display()

        if decision_obj.decision in [
            RecoveryDecision.DECISION_INSTANT_RETRY,
            RecoveryDecision.DECISION_SCHEDULED_RETRY,
            RecoveryDecision.DECISION_SEND_WHATSAPP_NUDGE,
            RecoveryDecision.DECISION_SEND_PAYMENT_LINK,
        ]:
            decision_obj.executed = True
            decision_obj.execution_result = (
                f"[SIMULATED_SUCCESS] Strategy '{decision_name}' executed cleanly in sandbox environment. "
                f"Simulated payment link generated & recovery verified. Zero real gateway API calls made."
            )
            transaction.recovery_status = PaymentTransaction.RECOVERY_RECOVERED
            transaction.recovered_amount = transaction.amount
            transaction.save()

        elif decision_obj.decision == RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW:
            decision_obj.executed = True
            decision_obj.execution_result = (
                f"[SIMULATED_ESCALATED] Strategy '{decision_name}' executed. "
                f"Flagged transaction for manual review in operator dashboard."
            )
            transaction.recovery_status = PaymentTransaction.RECOVERY_ESCALATED
            transaction.save()

        else:
            decision_obj.executed = True
            decision_obj.execution_result = (
                f"[SIMULATED_NO_ACTION] Strategy '{decision_name}' logged. No automated recovery triggered."
            )
            transaction.save()

        decision_obj.save()
        return decision_obj
