import json
import logging
import os
from decimal import Decimal
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# Valid choice lists for validation
VALID_CATEGORIES = [
    'TEMPORARY_FAILURE',
    'CUSTOMER_FUNDS',
    'BANK_DECLINE',
    'TECHNICAL_FAILURE',
    'EXPIRED_PAYMENT',
    'CUSTOMER_ABANDONMENT',
    'UNKNOWN'
]

VALID_ACTIONS = [
    'RETRY',
    'SEND_REMINDER',
    'SEND_PAYMENT_LINK',
    'WAIT_AND_RETRY',
    'ESCALATE',
    'NO_ACTION'
]

VALID_URGENCIES = ['HIGH', 'MEDIUM', 'LOW']


def analyze_payment_failure(transaction):
    """
    Analyzes a failed payment transaction using Google Gemini API.
    Falls back gracefully to a deterministic rule analyzer if API key is missing or API fails.
    """
    if transaction.payment_status != 'FAILED':
        return {
            'status': 'SKIPPED',
            'message': 'Transaction is not in FAILED state.'
        }

    api_key = getattr(settings, 'GEMINI_API_KEY', '') or os.getenv('GEMINI_API_KEY', '')
    is_key_configured = bool(api_key and api_key != 'your_gemini_api_key_here')

    analysis_data = None
    source = "FALLBACK_ENGINE"

    if is_key_configured:
        try:
            analysis_data = _call_gemini_api(transaction, api_key)
            if analysis_data:
                source = "GEMINI_API"
        except Exception as e:
            logger.warning(f"Gemini API call failed for transaction {transaction.transaction_id}. Falling back. Error: {str(e)}")

    if not analysis_data:
        analysis_data = _fallback_rule_analyzer(transaction)
        source = "FALLBACK_ENGINE"

    # Normalize probability (ensure 0.0 to 1.0)
    raw_prob = float(analysis_data.get('recovery_probability', 0.5))
    if raw_prob > 1.0:
        raw_prob = raw_prob / 100.0
    probability = max(0.0, min(1.0, raw_prob))

    category = analysis_data.get('failure_category', 'UNKNOWN')
    if category not in VALID_CATEGORIES:
        category = 'UNKNOWN'

    action = analysis_data.get('recommended_action', 'NO_ACTION')
    if action not in VALID_ACTIONS:
        action = 'NO_ACTION'

    urgency = analysis_data.get('urgency', 'MEDIUM')
    if urgency not in VALID_URGENCIES:
        urgency = 'MEDIUM'

    explanation = analysis_data.get('failure_explanation', 'Payment processing failed.')
    reasoning = analysis_data.get('reasoning', 'Analysis based on payment parameters.')

    # Update PaymentTransaction record in database
    transaction.ai_failure_category = category
    transaction.ai_explanation = explanation
    transaction.recovery_probability = round(probability, 2)
    transaction.recovery_action = action
    transaction.ai_reasoning = reasoning
    transaction.ai_urgency = urgency
    transaction.ai_analyzed_at = timezone.now()

    if transaction.recovery_status == 'NOT_ANALYZED':
        transaction.recovery_status = 'AT_RISK' if probability >= 0.5 else 'FAILED'

    transaction.save()

    return {
        'status': 'SUCCESS',
        'source': source,
        'failure_category': category,
        'failure_explanation': explanation,
        'recovery_probability': round(probability, 2),
        'recommended_action': action,
        'reasoning': reasoning,
        'urgency': urgency,
    }


def _call_gemini_api(transaction, api_key):
    """
    Invokes Gemini API via google-genai SDK or REST endpoint with structured JSON mode.
    """
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    prompt = f"""
You are an expert AI Payment Recovery Specialist. Analyze the following failed transaction:

- Transaction ID: {transaction.transaction_id}
- Amount: {transaction.amount} {transaction.currency}
- Payment Method: {transaction.payment_method}
- Failure Reason: {transaction.failure_reason or 'Unknown'}
- Retry Count: {transaction.retry_count}
- Transaction Date: {transaction.transaction_date.strftime('%Y-%m-%d %H:%M:%S')}

Analyze the failure and provide structured recovery intelligence.
Output ONLY valid JSON matching this exact structure:

{{
  "failure_category": "ONE_OF [TEMPORARY_FAILURE, CUSTOMER_FUNDS, BANK_DECLINE, TECHNICAL_FAILURE, EXPIRED_PAYMENT, CUSTOMER_ABANDONMENT, UNKNOWN]",
  "failure_explanation": "A concise 1-2 sentence explanation of why this payment failed.",
  "recovery_probability": 0.85,  // float between 0.00 and 1.00
  "recommended_action": "ONE_OF [RETRY, SEND_REMINDER, SEND_PAYMENT_LINK, WAIT_AND_RETRY, ESCALATE, NO_ACTION]",
  "reasoning": "Detailed strategic reasoning explaining why this action is recommended.",
  "urgency": "ONE_OF [HIGH, MEDIUM, LOW]"
}}
"""

    response = client.models.generate_content(
        model='gemini-3.6-flash',
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        )
    )


    if response and response.text:
        cleaned_text = response.text.strip()
        # Parse JSON
        if cleaned_text.startswith("```json"):
            cleaned_text = cleaned_text[7:].strip()
        if cleaned_text.endswith("```"):
            cleaned_text = cleaned_text[:-3].strip()
        return json.loads(cleaned_text)

    return None


def _fallback_rule_analyzer(transaction):
    """
    Deterministic rule-based fallback analyzer used when Gemini API is unavailable.
    """
    reason = (transaction.failure_reason or '').lower()
    method = (transaction.payment_method or '').upper()

    if 'insufficient' in reason or 'funds' in reason:
        return {
            "failure_category": "CUSTOMER_FUNDS",
            "failure_explanation": "Transaction failed because the customer's account balance was insufficient at the time of payment.",
            "recovery_probability": 0.82,
            "recommended_action": "WAIT_AND_RETRY",
            "reasoning": "Account balance issues are often temporary. Scheduling a automated retry around standard salary cycles (1st/15th of month) yields high recovery rates.",
            "urgency": "HIGH"
        }
    elif 'decline' in reason or 'bank' in reason:
        return {
            "failure_category": "BANK_DECLINE",
            "failure_explanation": "Issuing bank declined the transaction due to security rules or transaction limit restrictions.",
            "recovery_probability": 0.65,
            "recommended_action": "SEND_PAYMENT_LINK",
            "reasoning": "Direct card retries may continue to be blocked by bank security filters. Sending a multi-method payment link allows customer to complete via UPI/Alternate card.",
            "urgency": "MEDIUM"
        }
    elif 'timeout' in reason:
        return {
            "failure_category": "TEMPORARY_FAILURE",
            "failure_explanation": "Network timeout occurred between the payment gateway and banking switch.",
            "recovery_probability": 0.92,
            "recommended_action": "RETRY",
            "reasoning": "Timeouts are transient technical glitches. Retrying immediately or triggering a One-Click UPI intent push notification has a >90% success rate.",
            "urgency": "HIGH"
        }
    elif 'expired' in reason:
        return {
            "failure_category": "EXPIRED_PAYMENT",
            "failure_explanation": "Payment session or UPI collect request expired before customer authorization.",
            "recovery_probability": 0.78,
            "recommended_action": "SEND_PAYMENT_LINK",
            "reasoning": "The payment window elapsed. Generating a fresh payment link via WhatsApp and SMS grants customer a new valid checkout session.",
            "urgency": "MEDIUM"
        }
    elif 'technical' in reason:
        return {
            "failure_category": "TECHNICAL_FAILURE",
            "failure_explanation": "Internal gateway or acquirer technical malfunction during payment routing.",
            "recovery_probability": 0.88,
            "recommended_action": "RETRY",
            "reasoning": "Technical routing errors resolve once routed through a secondary payment gateway node.",
            "urgency": "HIGH"
        }
    elif 'abandoned' in reason:
        return {
            "failure_category": "CUSTOMER_ABANDONMENT",
            "failure_explanation": "Customer closed the checkout page before completing payment authentication.",
            "recovery_probability": 0.60,
            "recommended_action": "SEND_REMINDER",
            "reasoning": "Customer lost context or abandoned checkout. An automated reminder nudge with discount/help support encourages session completion.",
            "urgency": "LOW"
        }
    else:
        return {
            "failure_category": "UNKNOWN",
            "failure_explanation": "Payment transaction failed due to unclassified gateway error.",
            "recovery_probability": 0.50,
            "recommended_action": "SEND_REMINDER",
            "reasoning": "Standard failure recovery procedure.",
            "urgency": "MEDIUM"
        }
