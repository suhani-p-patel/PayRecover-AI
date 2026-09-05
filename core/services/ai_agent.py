import logging
from decimal import Decimal
from django.utils import timezone
from core.models import PaymentTransaction, RecoveryDecision, AuditLog
from core.services import ai_service
from core.services.recovery_engine import RecoveryDecisionEngine

logger = logging.getLogger(__name__)

class AIRecoveryAgent:
    """
    Simulated AI Payment Recovery Agent.
    Executes the 6-stage autonomous recovery workflow with complete Audit Trail traceability:
    PAYMENT_DETECTED -> AI_ANALYZED -> RECOVERY_DECIDED -> RECOVERY_EXECUTED -> RECOVERY_SUCCESS / RECOVERY_FAILED / ESCALATED
    """

    ACTION_RETRY_PAYMENT = 'RETRY_PAYMENT'
    ACTION_SEND_REMINDER = 'SEND_REMINDER'
    ACTION_SEND_PAYMENT_LINK = 'SEND_PAYMENT_LINK'
    ACTION_WAIT_AND_RETRY = 'WAIT_AND_RETRY'
    ACTION_ESCALATE = 'ESCALATE'
    ACTION_NO_ACTION = 'NO_ACTION'

    RESULT_SUCCESS = 'SUCCESS'
    RESULT_FAILED = 'FAILED'
    RESULT_ESCALATED = 'ESCALATED'

    @classmethod
    def run_agent_on_transaction(cls, transaction):
        """
        Runs the complete 6-stage recovery agent workflow for a single PaymentTransaction
        and logs full audit trail parameters.
        """

        # -------------------------------------------------------------
        # STAGE 1: PAYMENT_DETECTED
        # -------------------------------------------------------------
        is_recoverable = (transaction.payment_status == PaymentTransaction.PAYMENT_STATUS_FAILED)

        if not is_recoverable:
            detect_log = AuditLog.objects.create(
                transaction=transaction,
                event_type=AuditLog.EVENT_PAYMENT_DETECTED,
                target_reference=transaction.transaction_id,
                action=cls.ACTION_NO_ACTION,
                reason=f"Payment transaction {transaction.transaction_id} is in status '{transaction.payment_status}'. Not eligible for recovery.",
                result='SKIPPED',
                action_details=f"[DETECT] Payment transaction {transaction.transaction_id} is in status '{transaction.payment_status}'. Not eligible for failure recovery.",
                status=AuditLog.STATUS_INFO,
                performed_by='AI_AGENT'
            )
            return {
                'status': 'SKIPPED',
                'message': f"Transaction {transaction.transaction_id} is not in FAILED state.",
                'logs': [detect_log]
            }

        AuditLog.objects.create(
            transaction=transaction,
            event_type=AuditLog.EVENT_PAYMENT_DETECTED,
            target_reference=transaction.transaction_id,
            action=cls.ACTION_NO_ACTION,
            reason=f"Failed payment transaction detected. Customer: {transaction.customer_id}, Amount: ₹{transaction.amount:,.2f}, Reason: '{transaction.failure_reason or 'Unknown'}'. Flagged for recovery.",
            result='DETECTED',
            action_details=f"[DETECT] Failed transaction detected. ID: {transaction.transaction_id}, Customer: {transaction.customer_id}, Amount: ₹{transaction.amount:,.2f}, Failure Reason: '{transaction.failure_reason or 'Unknown'}'. Flagged for recovery.",
            status=AuditLog.STATUS_INFO,
            performed_by='AI_AGENT'
        )

        # -------------------------------------------------------------
        # STAGE 2: AI_ANALYZED
        # -------------------------------------------------------------
        ai_result = ai_service.analyze_payment_failure(transaction)
        transaction.refresh_from_db()

        category = transaction.ai_failure_category or 'UNKNOWN'
        probability = float(transaction.recovery_probability or 0.0)
        rec_action = transaction.recovery_action or 'NO_ACTION'

        AuditLog.objects.create(
            transaction=transaction,
            event_type=AuditLog.EVENT_AI_ANALYZED,
            target_reference=transaction.transaction_id,
            ai_recommendation=rec_action,
            confidence=round(probability, 2),
            reason=f"Gemini AI Diagnosis: Category '{category}', Urgency '{transaction.ai_urgency}'. Cause: {transaction.ai_explanation}",
            result='ANALYZED',
            action_details=f"[ANALYZE] Gemini AI Failure Diagnosis completed (Source: {ai_result.get('source', 'ENGINE')}). Category: {category}, Recovery Probability: {round(probability * 100, 1)}%, Urgency: {transaction.ai_urgency}. Explanation: {transaction.ai_explanation}",
            status=AuditLog.STATUS_INFO,
            performed_by='AI_AGENT'
        )

        # -------------------------------------------------------------
        # STAGE 3: RECOVERY_DECIDED
        # -------------------------------------------------------------
        decision_obj = RecoveryDecisionEngine.evaluate_transaction(transaction)
        engine_decision = decision_obj.decision

        # Map Bounded Engine Decision to Agent Action Choices
        if engine_decision == RecoveryDecision.DECISION_INSTANT_RETRY:
            agent_action = cls.ACTION_RETRY_PAYMENT
        elif engine_decision == RecoveryDecision.DECISION_SCHEDULED_RETRY:
            agent_action = cls.ACTION_WAIT_AND_RETRY
        elif engine_decision == RecoveryDecision.DECISION_SEND_WHATSAPP_NUDGE:
            agent_action = cls.ACTION_SEND_REMINDER
        elif engine_decision == RecoveryDecision.DECISION_SEND_PAYMENT_LINK:
            agent_action = cls.ACTION_SEND_PAYMENT_LINK
        elif engine_decision == RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW:
            agent_action = cls.ACTION_ESCALATE
        else:
            agent_action = cls.ACTION_NO_ACTION

        # Save action onto transaction
        transaction.recovery_action = agent_action
        transaction.save()

        AuditLog.objects.create(
            transaction=transaction,
            event_type=AuditLog.EVENT_RECOVERY_DECIDED,
            target_reference=transaction.transaction_id,
            action=agent_action,
            ai_recommendation=rec_action,
            final_decision=decision_obj.get_decision_display(),
            confidence=round(decision_obj.confidence, 2),
            reason=decision_obj.reason,
            result='DECIDED',
            action_details=f"[DECIDE] System Strategy formulated. Selected Action: '{agent_action}' (Decision: '{decision_obj.get_decision_display()}', Confidence: {round(decision_obj.confidence * 100, 1)}%). Rationale: {decision_obj.reason}",
            status=AuditLog.STATUS_INFO,
            performed_by='AI_AGENT'
        )

        # -------------------------------------------------------------
        # STAGE 4: RECOVERY_EXECUTED
        # -------------------------------------------------------------
        AuditLog.objects.create(
            transaction=transaction,
            event_type=AuditLog.EVENT_RECOVERY_EXECUTED,
            target_reference=transaction.transaction_id,
            action=agent_action,
            ai_recommendation=rec_action,
            final_decision=decision_obj.get_decision_display(),
            confidence=round(decision_obj.confidence, 2),
            reason=f"Executed simulated recovery action '{agent_action}' for customer {transaction.customer_id} in sandbox mode.",
            result='EXECUTED',
            action_details=f"[ACT] Executing simulated bounded action '{agent_action}' for customer {transaction.customer_id}. Zero real gateway API calls made (Sandbox Mode).",
            status=AuditLog.STATUS_INFO,
            performed_by='AI_AGENT'
        )

        # -------------------------------------------------------------
        # STAGE 5: MEASURE OUTCOME & LOG RESULT
        # -------------------------------------------------------------
        if agent_action == cls.ACTION_ESCALATE:
            simulated_result = cls.RESULT_ESCALATED
            outcome_event = AuditLog.EVENT_ESCALATED
            log_status = AuditLog.STATUS_ESCALATED
        elif agent_action == cls.ACTION_NO_ACTION:
            simulated_result = cls.RESULT_FAILED
            outcome_event = AuditLog.EVENT_RECOVERY_FAILED
            log_status = AuditLog.STATUS_FAILED
        else:
            if probability >= 0.50 or decision_obj.confidence >= 0.75:
                simulated_result = cls.RESULT_SUCCESS
                outcome_event = AuditLog.EVENT_RECOVERY_SUCCESS
                log_status = AuditLog.STATUS_SUCCESS
            else:
                simulated_result = cls.RESULT_FAILED
                outcome_event = AuditLog.EVENT_RECOVERY_FAILED
                log_status = AuditLog.STATUS_FAILED

        # Apply database state updates
        if simulated_result == cls.RESULT_SUCCESS:
            transaction.payment_status = PaymentTransaction.PAYMENT_STATUS_SUCCESS
            transaction.recovery_status = PaymentTransaction.RECOVERY_RECOVERED
            transaction.recovered_amount = transaction.amount
        elif simulated_result == cls.RESULT_ESCALATED:
            transaction.recovery_status = PaymentTransaction.RECOVERY_ESCALATED
        else:
            transaction.recovery_status = PaymentTransaction.RECOVERY_FAILED

        transaction.save()

        # Update decision object execution tracking
        decision_obj.executed = True
        decision_obj.execution_result = (
            f"[AGENT_SIMULATION] Action '{agent_action}' produced outcome '{simulated_result}'. "
            f"Updated transaction payment_status to '{transaction.payment_status}' and recovery_status to '{transaction.recovery_status}'."
        )
        decision_obj.save()

        # Write specific outcome log entry
        outcome_log = AuditLog.objects.create(
            transaction=transaction,
            event_type=outcome_event,
            target_reference=transaction.transaction_id,
            action=agent_action,
            ai_recommendation=rec_action,
            final_decision=decision_obj.get_decision_display(),
            confidence=round(decision_obj.confidence, 2),
            reason=f"Recovery action '{agent_action}' resulted in '{simulated_result}'. Transaction state updated to payment_status='{transaction.payment_status}', recovery_status='{transaction.recovery_status}'.",
            result=simulated_result,
            action_details=f"[MEASURE] Simulated recovery outcome measured as '{simulated_result}'. State updated: payment_status='{transaction.payment_status}', recovery_status='{transaction.recovery_status}', recovered_amount=₹{transaction.recovered_amount:,.2f}.",
            status=log_status,
            performed_by='AI_AGENT'
        )

        return {
            'status': 'COMPLETED',
            'transaction_id': transaction.transaction_id,
            'agent_action': agent_action,
            'simulated_result': simulated_result,
            'payment_status': transaction.payment_status,
            'recovery_status': transaction.recovery_status,
            'recovered_amount': transaction.recovered_amount,
            'log': outcome_log
        }

    @classmethod
    def run_recovery_batch(cls, queryset=None):
        """
        Executes simulated batch AI recovery across multiple failed payments.
        Returns aggregate telemetry stats.
        """
        if queryset is None:
            queryset = PaymentTransaction.objects.filter(
                payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED
            )

        transactions_to_process = list(queryset)

        analyzed_count = 0
        action_count = 0
        success_count = 0
        failed_count = 0
        escalated_count = 0
        total_revenue_recovered = Decimal('0.00')

        results_list = []

        for txn in transactions_to_process:
            res = cls.run_agent_on_transaction(txn)
            if res.get('status') == 'COMPLETED':
                analyzed_count += 1
                action = res.get('agent_action')
                if action and action != cls.ACTION_NO_ACTION:
                    action_count += 1

                result = res.get('simulated_result')
                if result == cls.RESULT_SUCCESS:
                    success_count += 1
                    total_revenue_recovered += res.get('recovered_amount', Decimal('0.00'))
                elif result == cls.RESULT_ESCALATED:
                    escalated_count += 1
                else:
                    failed_count += 1

                results_list.append(res)

        # Create aggregate Batch Audit Log
        batch_log = AuditLog.objects.create(
            transaction=None,
            event_type=AuditLog.EVENT_BATCH_RECOVERY,
            target_reference='BATCH_RUN',
            action='BATCH_RECOVERY',
            reason=f"Processed batch of {analyzed_count} failed payments. Actions: {action_count}, Recovered: {success_count}, Failed: {failed_count}, Escalated: {escalated_count}.",
            result=f"RECOVERED_₹{total_revenue_recovered:,.2f}",
            action_details=(
                f"[BATCH_RECOVERY] Batch recovery run completed. Processed {analyzed_count} payments. "
                f"Actions taken: {action_count}, Recovered: {success_count}, Failed: {failed_count}, Escalated: {escalated_count}. "
                f"Total Revenue Recovered: ₹{total_revenue_recovered:,.2f}."
            ),
            status=AuditLog.STATUS_SUCCESS if success_count > 0 else AuditLog.STATUS_INFO,
            performed_by='AI_AGENT'
        )

        return {
            'analyzed_count': analyzed_count,
            'action_count': action_count,
            'success_count': success_count,
            'failed_count': failed_count,
            'escalated_count': escalated_count,
            'total_revenue_recovered': total_revenue_recovered,
            'batch_log': batch_log,
            'details': results_list
        }
