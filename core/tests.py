from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from core.models import PaymentTransaction, RecoveryDecision, AuditLog
from core.services import ai_service
from core.services.recovery_engine import RecoveryDecisionEngine
from core.services.ai_agent import AIRecoveryAgent


class PaymentTransactionModelTest(TestCase):
    def setUp(self):
        self.txn = PaymentTransaction.objects.create(
            transaction_id="TXN_TEST_001",
            customer_id="CUST_001",
            amount=Decimal('1500.50'),
            currency="INR",
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_INSUFFICIENT_FUNDS,
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI,
            retry_count=1
        )

    def test_transaction_creation(self):
        self.assertEqual(self.txn.transaction_id, "TXN_TEST_001")
        self.assertEqual(self.txn.amount, Decimal('1500.50'))
        self.assertEqual(self.txn.currency, "INR")
        self.assertEqual(self.txn.payment_status, PaymentTransaction.PAYMENT_STATUS_FAILED)
        self.assertEqual(self.txn.recovery_status, PaymentTransaction.RECOVERY_NOT_ANALYZED)
        self.assertEqual(self.txn.recovered_amount, Decimal('0.00'))
        self.assertIn("TXN_TEST_001", str(self.txn))


class RecoveryDecisionModelTest(TestCase):
    def setUp(self):
        self.txn = PaymentTransaction.objects.create(
            transaction_id="TXN_TEST_002",
            customer_id="CUST_002",
            amount=Decimal('2500.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD
        )
        self.decision = RecoveryDecision.objects.create(
            transaction=self.txn,
            decision=RecoveryDecision.DECISION_INSTANT_RETRY,
            reason="Transient technical error",
            confidence=0.92,
            executed=False
        )

    def test_decision_creation(self):
        self.assertEqual(self.decision.transaction, self.txn)
        self.assertEqual(self.decision.decision, RecoveryDecision.DECISION_INSTANT_RETRY)
        self.assertEqual(self.decision.confidence, 0.92)
        self.assertFalse(self.decision.executed)
        self.assertIn("TXN_TEST_002", str(self.decision))


class AuditLogModelTest(TestCase):
    def setUp(self):
        self.txn = PaymentTransaction.objects.create(
            transaction_id="TXN_TEST_003",
            customer_id="CUST_003",
            amount=Decimal('500.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI
        )
        self.log = AuditLog.objects.create(
            transaction=self.txn,
            event_type=AuditLog.EVENT_PAYMENT_DETECTED,
            target_reference=self.txn.transaction_id,
            action=AIRecoveryAgent.ACTION_NO_ACTION,
            reason="Failed payment detected",
            status=AuditLog.STATUS_INFO,
            performed_by="AI_AGENT"
        )

    def test_audit_log_creation(self):
        self.assertEqual(self.log.transaction, self.txn)
        self.assertEqual(self.log.event_type, AuditLog.EVENT_PAYMENT_DETECTED)
        self.assertEqual(self.log.target_reference, "TXN_TEST_003")
        self.assertEqual(self.log.performed_by, "AI_AGENT")
        self.assertIn("TXN_TEST_003", str(self.log))


class AIServiceTest(TestCase):
    def setUp(self):
        self.failed_txn = PaymentTransaction.objects.create(
            transaction_id="TXN_FAIL_001",
            customer_id="CUST_101",
            amount=Decimal('1200.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="timeout",
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI
        )
        self.success_txn = PaymentTransaction.objects.create(
            transaction_id="TXN_SUCC_001",
            customer_id="CUST_102",
            amount=Decimal('1200.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_SUCCESS,
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD
        )

    @patch('core.services.ai_service._call_gemini_api')
    def test_analyze_failed_transaction(self, mock_api):
        mock_api.return_value = {
            "failure_category": "TEMPORARY_FAILURE",
            "failure_explanation": "Network timeout during payment gateway switch routing.",
            "recovery_probability": 0.92,
            "recommended_action": "RETRY",
            "reasoning": "Timeouts are transient glitches.",
            "urgency": "HIGH"
        }
        res = ai_service.analyze_payment_failure(self.failed_txn)
        self.assertEqual(res['status'], 'SUCCESS')
        self.failed_txn.refresh_from_db()
        self.assertEqual(self.failed_txn.ai_failure_category, "TEMPORARY_FAILURE")
        self.assertEqual(self.failed_txn.recovery_probability, 0.92)

    def test_analyze_successful_transaction_skipped(self):
        res = ai_service.analyze_payment_failure(self.success_txn)
        self.assertEqual(res['status'], 'SKIPPED')


class RecoveryDecisionEngineTest(TestCase):
    def setUp(self):
        self.txn = PaymentTransaction.objects.create(
            transaction_id="TXN_ENG_001",
            customer_id="CUST_201",
            amount=Decimal('800.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="timeout",
            payment_method=PaymentTransaction.PAYMENT_METHOD_NETBANKING,
            recovery_probability=0.90,
            ai_failure_category="TEMPORARY_FAILURE"
        )

    def test_engine_evaluation(self):
        decision = RecoveryDecisionEngine.evaluate_transaction(self.txn)
        self.assertIsNotNone(decision)
        self.assertEqual(decision.transaction, self.txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_INSTANT_RETRY)

    def test_simulated_execution(self):
        decision = RecoveryDecisionEngine.execute_simulated_decision(self.txn)
        self.assertTrue(decision.executed)
        self.assertIsNotNone(decision.execution_result)


class AIRecoveryAgentTest(TestCase):
    def setUp(self):
        self.txn1 = PaymentTransaction.objects.create(
            transaction_id="TXN_AGT_001",
            customer_id="CUST_301",
            amount=Decimal('1000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="timeout",
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI
        )
        self.txn2 = PaymentTransaction.objects.create(
            transaction_id="TXN_AGT_002",
            customer_id="CUST_302",
            amount=Decimal('2000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="insufficient funds",
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD
        )

    @patch('core.services.ai_service._call_gemini_api')
    def test_run_agent_on_single_transaction(self, mock_api):
        mock_api.return_value = {
            "failure_category": "TEMPORARY_FAILURE",
            "failure_explanation": "Network timeout.",
            "recovery_probability": 0.90,
            "recommended_action": "RETRY",
            "reasoning": "Instant retry.",
            "urgency": "HIGH"
        }
        res = AIRecoveryAgent.run_agent_on_transaction(self.txn1)
        self.assertEqual(res['status'], 'COMPLETED')
        self.txn1.refresh_from_db()
        self.assertEqual(self.txn1.payment_status, PaymentTransaction.PAYMENT_STATUS_SUCCESS)
        self.assertEqual(self.txn1.recovery_status, PaymentTransaction.RECOVERY_RECOVERED)
        logs = AuditLog.objects.filter(transaction=self.txn1)
        self.assertGreaterEqual(logs.count(), 4)

    @patch('core.services.ai_service._call_gemini_api')
    def test_run_recovery_batch(self, mock_api):
        mock_api.return_value = {
            "failure_category": "TEMPORARY_FAILURE",
            "failure_explanation": "Gateway glitch.",
            "recovery_probability": 0.85,
            "recommended_action": "RETRY",
            "reasoning": "Retry pipeline.",
            "urgency": "HIGH"
        }
        stats = AIRecoveryAgent.run_recovery_batch()
        self.assertEqual(stats['analyzed_count'], 2)
        self.assertGreaterEqual(stats['action_count'], 1)
        self.assertIsNotNone(stats['batch_log'])


class ViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.txn = PaymentTransaction.objects.create(
            transaction_id="TXN_VW_001",
            customer_id="CUST_401",
            amount=Decimal('1200.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="bank decline",
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD
        )

    def test_dashboard_view(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('total_transactions', response.context)

    def test_transactions_list_view(self):
        response = self.client.get(reverse('transactions'))
        self.assertEqual(response.status_code, 200)

    def test_recovery_queue_view(self):
        response = self.client.get(reverse('recovery'))
        self.assertEqual(response.status_code, 200)

    def test_analytics_view(self):
        response = self.client.get(reverse('analytics'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('total_payment_volume', response.context)

    def test_audit_logs_view(self):
        response = self.client.get(reverse('audit_logs'))
        self.assertEqual(response.status_code, 200)

    def test_transaction_detail_view(self):
        response = self.client.get(reverse('transaction_detail', args=[self.txn.pk]))
        self.assertEqual(response.status_code, 200)


class TwelvePaymentScenariosTest(TestCase):
    """
    Test suite verifying the 12 required payment recovery test scenarios.
    """

    # Scenario 1: Successful payment
    def test_scenario_1_successful_payment(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_01",
            customer_id="CUST_S01",
            amount=Decimal('5000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_SUCCESS,
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI
        )
        res = AIRecoveryAgent.run_agent_on_transaction(txn)
        self.assertEqual(res['status'], 'SKIPPED')
        txn.refresh_from_db()
        self.assertEqual(txn.payment_status, PaymentTransaction.PAYMENT_STATUS_SUCCESS)

    # Scenario 2: Temporary failure
    def test_scenario_2_temporary_failure(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_02",
            customer_id="CUST_S02",
            amount=Decimal('1500.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_TIMEOUT,
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI,
            retry_count=0
        )
        res = ai_service._fallback_rule_analyzer(txn)
        self.assertEqual(res['failure_category'], 'TEMPORARY_FAILURE')
        txn.ai_failure_category = res['failure_category']
        txn.recovery_probability = res['recovery_probability']
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_INSTANT_RETRY)

    # Scenario 3: Insufficient funds
    def test_scenario_3_insufficient_funds(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_03",
            customer_id="CUST_S03",
            amount=Decimal('3000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_INSUFFICIENT_FUNDS,
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD
        )
        res = ai_service._fallback_rule_analyzer(txn)
        self.assertEqual(res['failure_category'], 'CUSTOMER_FUNDS')
        txn.ai_failure_category = res['failure_category']
        txn.recovery_probability = res['recovery_probability']
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_SCHEDULED_RETRY)

    # Scenario 4: Bank decline
    def test_scenario_4_bank_decline(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_04",
            customer_id="CUST_S04",
            amount=Decimal('4500.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_BANK_DECLINE,
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD
        )
        res = ai_service._fallback_rule_analyzer(txn)
        self.assertEqual(res['failure_category'], 'BANK_DECLINE')
        txn.ai_failure_category = res['failure_category']
        txn.recovery_probability = res['recovery_probability']
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_SEND_PAYMENT_LINK)

    # Scenario 5: Technical failure
    def test_scenario_5_technical_failure(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_05",
            customer_id="CUST_S05",
            amount=Decimal('2200.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_TECHNICAL_FAILURE,
            payment_method=PaymentTransaction.PAYMENT_METHOD_NETBANKING,
            retry_count=1
        )
        res = ai_service._fallback_rule_analyzer(txn)
        self.assertEqual(res['failure_category'], 'TECHNICAL_FAILURE')
        txn.ai_failure_category = res['failure_category']
        txn.recovery_probability = res['recovery_probability']
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_INSTANT_RETRY)

    # Scenario 6: Payment abandonment
    def test_scenario_6_payment_abandonment(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_06",
            customer_id="CUST_S06",
            amount=Decimal('999.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_PAYMENT_ABANDONED,
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI
        )
        res = ai_service._fallback_rule_analyzer(txn)
        self.assertEqual(res['failure_category'], 'CUSTOMER_ABANDONMENT')
        txn.ai_failure_category = res['failure_category']
        txn.recovery_probability = res['recovery_probability']
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_SEND_WHATSAPP_NUDGE)

    # Scenario 7: Maximum retry limit
    def test_scenario_7_maximum_retry_limit(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_07",
            customer_id="CUST_S07",
            amount=Decimal('1000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_TIMEOUT,
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD,
            retry_count=3
        )
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW)

    # Scenario 8: Low recovery probability
    def test_scenario_8_low_recovery_probability(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_08",
            customer_id="CUST_S08",
            amount=Decimal('500.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="unclassified error",
            payment_method=PaymentTransaction.PAYMENT_METHOD_WALLET,
            recovery_probability=0.15
        )
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW)

    # Scenario 9: High-value transaction
    def test_scenario_9_high_value_transaction(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_09",
            customer_id="CUST_S09",
            amount=Decimal('25000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="bank decline",
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD,
            recovery_probability=0.65
        )
        decision = RecoveryDecisionEngine.evaluate_transaction(txn)
        self.assertEqual(decision.decision, RecoveryDecision.DECISION_ESCALATE_MANUAL_REVIEW)

    # Scenario 10: Recovery success
    @patch('core.services.ai_service._call_gemini_api')
    def test_scenario_10_recovery_success(self, mock_api):
        mock_api.return_value = {
            "failure_category": "TEMPORARY_FAILURE",
            "failure_explanation": "Network timeout.",
            "recovery_probability": 0.90,
            "recommended_action": "RETRY",
            "reasoning": "Instant retry.",
            "urgency": "HIGH"
        }
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_10",
            customer_id="CUST_S10",
            amount=Decimal('1800.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_TIMEOUT,
            payment_method=PaymentTransaction.PAYMENT_METHOD_UPI,
            recovery_probability=0.90
        )
        res = AIRecoveryAgent.run_agent_on_transaction(txn)
        self.assertEqual(res['simulated_result'], AIRecoveryAgent.RESULT_SUCCESS)
        txn.refresh_from_db()
        self.assertEqual(txn.payment_status, PaymentTransaction.PAYMENT_STATUS_SUCCESS)
        self.assertEqual(txn.recovery_status, PaymentTransaction.RECOVERY_RECOVERED)
        self.assertEqual(txn.recovered_amount, Decimal('1800.00'))

    # Scenario 11: Recovery failure
    @patch('core.services.ai_service._call_gemini_api')
    def test_scenario_11_recovery_failure(self, mock_api):
        mock_api.return_value = {
            "failure_category": "UNKNOWN",
            "failure_explanation": "Unclassified gateway error.",
            "recovery_probability": 0.15,
            "recommended_action": "NO_ACTION",
            "reasoning": "Low confidence failure.",
            "urgency": "LOW"
        }
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_11",
            customer_id="CUST_S11",
            amount=Decimal('1200.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason="unknown error",
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD,
            recovery_probability=0.15
        )
        res = AIRecoveryAgent.run_agent_on_transaction(txn)
        txn.refresh_from_db()
        self.assertIn(txn.recovery_status, [PaymentTransaction.RECOVERY_FAILED, PaymentTransaction.RECOVERY_ESCALATED])

    # Scenario 12: Escalation
    def test_scenario_12_escalation(self):
        txn = PaymentTransaction.objects.create(
            transaction_id="SCENARIO_12",
            customer_id="CUST_S12",
            amount=Decimal('50000.00'),
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
            failure_reason=PaymentTransaction.FAILURE_BANK_DECLINE,
            payment_method=PaymentTransaction.PAYMENT_METHOD_CARD,
            retry_count=3
        )
        res = AIRecoveryAgent.run_agent_on_transaction(txn)
        self.assertEqual(res['simulated_result'], AIRecoveryAgent.RESULT_ESCALATED)
        txn.refresh_from_db()
        self.assertEqual(txn.recovery_status, PaymentTransaction.RECOVERY_ESCALATED)
