import json
from datetime import datetime, timedelta
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Count, Sum, Avg, Q
from django.core.paginator import Paginator
from django.utils import timezone
from .models import PaymentTransaction, AuditLog
from core.services import ai_service
from core.services.recovery_engine import RecoveryDecisionEngine
from core.services.ai_agent import AIRecoveryAgent

def home(request):
    """
    PayRecover AI Production Landing Page view.
    Includes system overview, 5-stage agent workflow, live demo transaction widget,
    and database-backed live telemetry summary metrics.
    """
    # 1. Summary KPIs
    at_risk_agg = PaymentTransaction.objects.filter(
        payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
        recovery_status__in=[
            PaymentTransaction.RECOVERY_AT_RISK,
            PaymentTransaction.RECOVERY_ESCALATED,
            PaymentTransaction.RECOVERY_NOT_ANALYZED,
            PaymentTransaction.RECOVERY_FAILED
        ]
    ).aggregate(total=Sum('amount'))
    revenue_at_risk = at_risk_agg['total'] or Decimal('0.00')

    recovered_agg = PaymentTransaction.objects.aggregate(total=Sum('recovered_amount'))
    revenue_recovered = recovered_agg['total'] or Decimal('0.00')

    failed_agg = PaymentTransaction.objects.filter(payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED).aggregate(total=Sum('amount'))
    total_failed_revenue = failed_agg['total'] or Decimal('0.00')

    if total_failed_revenue > 0:
        recovery_rate = float((revenue_recovered / total_failed_revenue) * Decimal('100.0'))
    else:
        recovery_rate = 0.0

    payments_recovered_count = PaymentTransaction.objects.filter(
        recovery_status=PaymentTransaction.RECOVERY_RECOVERED
    ).count()

    ai_decisions_count = AuditLog.objects.filter(
        event_type=AuditLog.EVENT_RECOVERY_DECIDED
    ).count()

    # 2. Featured Failed Transaction for Live Demonstration
    featured_txn = PaymentTransaction.objects.filter(
        transaction_id='TXN_RZP_1005'
    ).first()

    if not featured_txn:
        featured_txn = PaymentTransaction.objects.filter(
            payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED
        ).first()

    featured_audit_logs = []
    if featured_txn:
        featured_audit_logs = featured_txn.audit_logs.all().order_by('timestamp')

    context = {
        'page_title': 'Home',
        'revenue_at_risk': revenue_at_risk,
        'revenue_recovered': revenue_recovered,
        'recovery_rate': round(recovery_rate, 1),
        'payments_recovered_count': payments_recovered_count,
        'ai_decisions_count': ai_decisions_count,
        'featured_txn': featured_txn,
        'featured_audit_logs': featured_audit_logs,
    }
    return render(request, 'core/home.html', context)


def demo_recovery_action_view(request, pk):
    """
    Triggers simulated AI recovery on the featured landing page transaction.
    """
    transaction = get_object_or_404(PaymentTransaction, pk=pk)
    res = AIRecoveryAgent.run_agent_on_transaction(transaction)

    if res.get('status') == 'COMPLETED':
        sim_result = res.get('simulated_result')
        action = res.get('agent_action')
        if sim_result == AIRecoveryAgent.RESULT_SUCCESS:
            messages.success(
                request,
                f"Interactive Demo Execution Completed! Action: '{action}', Outcome: SUCCESS. Revenue recovered: ₹{res.get('recovered_amount'):,.2f}."
            )
        elif sim_result == AIRecoveryAgent.RESULT_ESCALATED:
            messages.warning(
                request,
                f"Interactive Demo Execution Completed! Action: '{action}', Outcome: ESCALATED for manual human review."
            )
        else:
            messages.error(
                request,
                f"Interactive Demo Execution Completed! Action: '{action}', Outcome: FAILED (Simulated)."
            )
    else:
        messages.info(request, res.get('message', 'Demo execution skipped.'))

    return redirect('home')


def dashboard(request):
    """
    Main PayRecover AI Dashboard with dynamic KPI calculations,
    filterable payment transactions table, and pagination.
    """
    # 1. Dynamic KPI Calculations
    total_transactions = PaymentTransaction.objects.count()
    failed_payments = PaymentTransaction.objects.filter(payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED).count()
    
    # Revenue at Risk: Total amount of failed payments that are NOT YET recovered
    at_risk_agg = PaymentTransaction.objects.filter(
        payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED,
        recovery_status__in=[
            PaymentTransaction.RECOVERY_AT_RISK,
            PaymentTransaction.RECOVERY_ESCALATED,
            PaymentTransaction.RECOVERY_NOT_ANALYZED,
            PaymentTransaction.RECOVERY_FAILED
        ]
    ).aggregate(total=Sum('amount'))
    revenue_at_risk = at_risk_agg['total'] or Decimal('0.00')

    # Revenue Recovered: Total amount actually recovered
    recovered_agg = PaymentTransaction.objects.aggregate(total=Sum('recovered_amount'))
    revenue_recovered = recovered_agg['total'] or Decimal('0.00')

    # Total Failed Revenue (for recovery rate calculation)
    failed_agg = PaymentTransaction.objects.filter(payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED).aggregate(total=Sum('amount'))
    total_failed_revenue = failed_agg['total'] or Decimal('0.00')

    # Recovery Rate Percentage
    if total_failed_revenue > 0:
        recovery_rate = (revenue_recovered / total_failed_revenue) * 100
    else:
        recovery_rate = 0.0

    # Average Recovery Probability (for failed transactions)
    avg_prob_agg = PaymentTransaction.objects.filter(
        payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED
    ).aggregate(avg=Avg('recovery_probability'))
    avg_recovery_probability = (avg_prob_agg['avg'] or 0.0) * 100

    # 2. Filtering & Search Logic for Transaction Table
    transactions = PaymentTransaction.objects.all()

    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()
    failure_reason_filter = request.GET.get('failure_reason', '').strip()

    if search_query:
        transactions = transactions.filter(
            Q(transaction_id__icontains=search_query) |
            Q(customer_id__icontains=search_query) |
            Q(failure_reason__icontains=search_query) |
            Q(recovery_action__icontains=search_query)
        )

    if status_filter and status_filter != 'ALL':
        transactions = transactions.filter(payment_status=status_filter)

    if failure_reason_filter and failure_reason_filter != 'ALL':
        transactions = transactions.filter(failure_reason=failure_reason_filter)

    # 3. Pagination
    paginator = Paginator(transactions, 10)  # 10 records per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'page_title': 'Dashboard',
        'total_transactions': total_transactions,
        'failed_payments': failed_payments,
        'revenue_at_risk': revenue_at_risk,
        'revenue_recovered': revenue_recovered,
        'recovery_rate': round(recovery_rate, 1),
        'avg_recovery_probability': round(avg_recovery_probability, 1),
        'transactions': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'failure_reason_filter': failure_reason_filter,
        'payment_status_choices': PaymentTransaction.PAYMENT_STATUS_CHOICES,
        'failure_reason_choices': PaymentTransaction.FAILURE_REASON_CHOICES,
    }

    return render(request, 'core/dashboard.html', context)


def transactions_list(request):
    """
    Dedicated Payment Transactions Directory View.
    """
    transactions = PaymentTransaction.objects.all()

    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()
    payment_method_filter = request.GET.get('method', '').strip()

    if search_query:
        transactions = transactions.filter(
            Q(transaction_id__icontains=search_query) |
            Q(customer_id__icontains=search_query) |
            Q(failure_reason__icontains=search_query)
        )

    if status_filter and status_filter != 'ALL':
        transactions = transactions.filter(payment_status=status_filter)

    if payment_method_filter and payment_method_filter != 'ALL':
        transactions = transactions.filter(payment_method=payment_method_filter)

    paginator = Paginator(transactions, 15)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'page_title': 'Transactions',
        'transactions': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'payment_method_filter': payment_method_filter,
        'payment_status_choices': PaymentTransaction.PAYMENT_STATUS_CHOICES,
        'payment_method_choices': PaymentTransaction.PAYMENT_METHOD_CHOICES,
    }
    return render(request, 'core/transactions.html', context)


def recovery_queue(request):
    """
    Payment Recovery Operations & Queue View with Batch Results Telemetry.
    """
    failed_transactions = PaymentTransaction.objects.filter(
        payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED
    )

    recovery_status_filter = request.GET.get('recovery_status', '').strip()

    if recovery_status_filter and recovery_status_filter != 'ALL':
        failed_transactions = failed_transactions.filter(recovery_status=recovery_status_filter)

    # Check for session batch result stats
    batch_result = request.session.pop('batch_recovery_result', None)

    # Overall Telemetry Summary
    analyzed_count = PaymentTransaction.objects.exclude(recovery_status=PaymentTransaction.RECOVERY_NOT_ANALYZED).count()
    action_count = PaymentTransaction.objects.exclude(recovery_action__isnull=True).exclude(recovery_action='').exclude(recovery_action='NO_ACTION').count()
    success_count = PaymentTransaction.objects.filter(recovery_status=PaymentTransaction.RECOVERY_RECOVERED).count()
    failed_count = PaymentTransaction.objects.filter(recovery_status=PaymentTransaction.RECOVERY_FAILED).count()
    escalated_count = PaymentTransaction.objects.filter(recovery_status=PaymentTransaction.RECOVERY_ESCALATED).count()
    
    total_recovered_agg = PaymentTransaction.objects.aggregate(total=Sum('recovered_amount'))
    total_revenue_recovered = total_recovered_agg['total'] or Decimal('0.00')

    paginator = Paginator(failed_transactions, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'page_title': 'Recovery Queue',
        'transactions': page_obj,
        'page_obj': page_obj,
        'recovery_status_filter': recovery_status_filter,
        'recovery_status_choices': PaymentTransaction.RECOVERY_STATUS_CHOICES,
        'batch_result': batch_result,
        'analyzed_count': analyzed_count,
        'action_count': action_count,
        'success_count': success_count,
        'failed_count': failed_count,
        'escalated_count': escalated_count,
        'total_revenue_recovered': total_revenue_recovered,
    }
    return render(request, 'core/recovery.html', context)


def run_single_recovery_agent_view(request, pk):
    """
    Triggers full 6-stage AI Payment Recovery Agent workflow on a single transaction.
    """
    transaction = get_object_or_404(PaymentTransaction, pk=pk)
    res = AIRecoveryAgent.run_agent_on_transaction(transaction)

    if res.get('status') == 'COMPLETED':
        sim_result = res.get('simulated_result')
        action = res.get('agent_action')
        if sim_result == AIRecoveryAgent.RESULT_SUCCESS:
            messages.success(
                request,
                f"AI Recovery Agent workflow executed successfully! Action: '{action}', Outcome: SUCCESS. Revenue recovered: ₹{res.get('recovered_amount'):,.2f}."
            )
        elif sim_result == AIRecoveryAgent.RESULT_ESCALATED:
            messages.warning(
                request,
                f"AI Recovery Agent executed. Action: '{action}', Outcome: ESCALATED for manual human review."
            )
        else:
            messages.error(
                request,
                f"AI Recovery Agent executed. Action: '{action}', Outcome: FAILED (Simulated)."
            )
    else:
        messages.info(request, res.get('message', 'Agent execution skipped.'))

    return redirect('transaction_detail', pk=pk)


def run_batch_recovery_view(request):
    """
    Executes AI Recovery Agent batch processing across all unrecovered failed payments.
    """
    batch_stats = AIRecoveryAgent.run_recovery_batch()

    # Store stats in session for rendering summary banner in recovery.html
    request.session['batch_recovery_result'] = {
        'analyzed_count': batch_stats['analyzed_count'],
        'action_count': batch_stats['action_count'],
        'success_count': batch_stats['success_count'],
        'failed_count': batch_stats['failed_count'],
        'escalated_count': batch_stats['escalated_count'],
        'total_revenue_recovered': float(batch_stats['total_revenue_recovered']),
    }

    messages.success(
        request,
        f"AI Recovery Agent Batch Execution Complete! Processed {batch_stats['analyzed_count']} payments. "
        f"Recovered ₹{batch_stats['total_revenue_recovered']:,.2f} in revenue."
    )

    return redirect('recovery')


def analytics(request):
    """
    Revenue Recovery Analytics System (Phase 7).
    Calculates 10 real-time KPIs and 5 chart datasets with date range filtering.
    """
    date_filter = request.GET.get('date_filter', 'all').strip().lower()
    start_date_str = request.GET.get('start_date', '').strip()
    end_date_str = request.GET.get('end_date', '').strip()

    now = timezone.now()
    transactions_qs = PaymentTransaction.objects.all()

    # Apply date range filtering
    if date_filter == 'today':
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        transactions_qs = transactions_qs.filter(transaction_date__gte=today_start)
    elif date_filter == '7days':
        seven_days_ago = now - timedelta(days=7)
        transactions_qs = transactions_qs.filter(transaction_date__gte=seven_days_ago)
    elif date_filter == '30days':
        thirty_days_ago = now - timedelta(days=30)
        transactions_qs = transactions_qs.filter(transaction_date__gte=thirty_days_ago)
    elif date_filter == 'custom' and (start_date_str or end_date_str):
        if start_date_str:
            try:
                s_date = datetime.strptime(start_date_str, '%Y-%m-%d')
                s_dt = timezone.make_aware(s_date) if timezone.is_naive(s_date) else s_date
                transactions_qs = transactions_qs.filter(transaction_date__gte=s_dt)
            except ValueError:
                pass
        if end_date_str:
            try:
                e_date = datetime.strptime(end_date_str, '%Y-%m-%d') + timedelta(days=1)
                e_dt = timezone.make_aware(e_date) if timezone.is_naive(e_date) else e_date
                transactions_qs = transactions_qs.filter(transaction_date__lt=e_dt)
            except ValueError:
                pass

    # -------------------------------------------------------------
    # 10 DATABASE-CALCULATED KPI METRICS
    # -------------------------------------------------------------
    
    # 1. Total payment volume
    vol_agg = transactions_qs.aggregate(total=Sum('amount'))
    total_payment_volume = vol_agg['total'] or Decimal('0.00')

    # 2. Total failed payment value
    failed_qs = transactions_qs.filter(payment_status=PaymentTransaction.PAYMENT_STATUS_FAILED)
    failed_val_agg = failed_qs.aggregate(total=Sum('amount'))
    total_failed_payment_value = failed_val_agg['total'] or Decimal('0.00')

    # 3. Total revenue at risk (failed payments not yet recovered)
    at_risk_agg = failed_qs.filter(
        recovery_status__in=[
            PaymentTransaction.RECOVERY_AT_RISK,
            PaymentTransaction.RECOVERY_ESCALATED,
            PaymentTransaction.RECOVERY_NOT_ANALYZED,
            PaymentTransaction.RECOVERY_FAILED
        ]
    ).aggregate(total=Sum('amount'))
    total_revenue_at_risk = at_risk_agg['total'] or Decimal('0.00')

    # 4. Total revenue recovered
    rec_val_agg = transactions_qs.aggregate(total=Sum('recovered_amount'))
    total_revenue_recovered = rec_val_agg['total'] or Decimal('0.00')

    # 5. Recovery rate percentage
    if total_failed_payment_value > 0:
        recovery_rate = float((total_revenue_recovered / total_failed_payment_value) * Decimal('100.0'))
    else:
        recovery_rate = 0.0

    # 6. Average recovery probability (for failed transactions)
    avg_prob_agg = failed_qs.aggregate(avg=Avg('recovery_probability'))
    avg_recovery_probability = float((avg_prob_agg['avg'] or 0.0) * 100.0)

    # 7. Number of successful recoveries
    successful_recoveries_count = transactions_qs.filter(recovery_status=PaymentTransaction.RECOVERY_RECOVERED).count()

    # 8. Number of failed recoveries
    failed_recoveries_count = transactions_qs.filter(recovery_status=PaymentTransaction.RECOVERY_FAILED).count()

    # 9. Number of escalations
    escalations_count = transactions_qs.filter(recovery_status=PaymentTransaction.RECOVERY_ESCALATED).count()

    # 10. Average retry count
    avg_retry_agg = transactions_qs.aggregate(avg=Avg('retry_count'))
    avg_retry_count = float(avg_retry_agg['avg'] or 0.0)

    # -------------------------------------------------------------
    # 5 CHART DATASETS (JSON SERIALIZABLE FOR CHART.JS)
    # -------------------------------------------------------------

    # Chart 1: Failed Payments by Failure Reason
    failure_breakdown_qs = failed_qs.values('failure_reason').annotate(
        count=Count('id'),
        total_amount=Sum('amount')
    ).order_by('-count')

    chart1_labels = [item['failure_reason'] or 'Unknown' for item in failure_breakdown_qs]
    chart1_counts = [item['count'] for item in failure_breakdown_qs]
    chart1_amounts = [float(item['total_amount'] or 0.0) for item in failure_breakdown_qs]

    # Chart 2: Revenue Recovered by Recovery Action
    action_breakdown_qs = transactions_qs.exclude(
        recovery_action__isnull=True
    ).exclude(recovery_action='').values('recovery_action').annotate(
        recovered=Sum('recovered_amount'),
        count=Count('id')
    ).order_by('-recovered')

    chart2_labels = [item['recovery_action'] for item in action_breakdown_qs]
    chart2_recovered = [float(item['recovered'] or 0.0) for item in action_breakdown_qs]
    chart2_counts = [item['count'] for item in action_breakdown_qs]

    # Chart 3: Recovery Status Breakdown (Success Rate)
    status_rec_qs = transactions_qs.values('recovery_status').annotate(count=Count('id'))
    status_map = {item['recovery_status']: item['count'] for item in status_rec_qs}
    
    chart3_labels = ['Recovered', 'Failed', 'Escalated', 'At Risk / Pending']
    chart3_counts = [
        status_map.get('RECOVERED', 0),
        status_map.get('FAILED', 0),
        status_map.get('ESCALATED', 0),
        status_map.get('AT_RISK', 0) + status_map.get('NOT_ANALYZED', 0)
    ]

    # Chart 4: Revenue at Risk vs Revenue Recovered Comparison
    chart4_labels = ['Failed Volume', 'Revenue at Risk', 'Revenue Recovered']
    chart4_values = [
        float(total_failed_payment_value),
        float(total_revenue_at_risk),
        float(total_revenue_recovered)
    ]

    # Chart 5: Payment Status Distribution
    payment_status_qs = transactions_qs.values('payment_status').annotate(count=Count('id'))
    payment_map = {item['payment_status']: item['count'] for item in payment_status_qs}

    chart5_labels = ['Success', 'Failed', 'Pending']
    chart5_counts = [
        payment_map.get('SUCCESS', 0),
        payment_map.get('FAILED', 0),
        payment_map.get('PENDING', 0)
    ]

    # Construct JSON payload for JavaScript
    chart_json = json.dumps({
        'chart1': {'labels': chart1_labels, 'counts': chart1_counts, 'amounts': chart1_amounts},
        'chart2': {'labels': chart2_labels, 'recovered': chart2_recovered, 'counts': chart2_counts},
        'chart3': {'labels': chart3_labels, 'counts': chart3_counts},
        'chart4': {'labels': chart4_labels, 'values': chart4_values},
        'chart5': {'labels': chart5_labels, 'counts': chart5_counts},
    })

    context = {
        'page_title': 'Revenue Recovery Analytics',
        'date_filter': date_filter,
        'start_date': start_date_str,
        'end_date': end_date_str,

        # 10 KPIs
        'total_payment_volume': total_payment_volume,
        'total_failed_payment_value': total_failed_payment_value,
        'total_revenue_at_risk': total_revenue_at_risk,
        'total_revenue_recovered': total_revenue_recovered,
        'recovery_rate': round(recovery_rate, 1),
        'avg_recovery_probability': round(avg_recovery_probability, 1),
        'successful_recoveries_count': successful_recoveries_count,
        'failed_recoveries_count': failed_recoveries_count,
        'escalations_count': escalations_count,
        'avg_retry_count': round(avg_retry_count, 1),

        # Chart JSON
        'chart_json': chart_json,
        'failure_breakdown': failure_breakdown_qs,
    }
    return render(request, 'core/analytics.html', context)


def audit_logs(request):
    """
    Audit Trail & Event Log View displaying real AuditLog records from database (Phase 8).
    Supports filtering by event_type, transaction_id, status, and full-text search.
    """
    logs = AuditLog.objects.select_related('transaction').all()

    search_query = request.GET.get('search', '').strip()
    event_filter = request.GET.get('event_type', '').strip()
    transaction_filter = request.GET.get('transaction_id', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if search_query:
        logs = logs.filter(
            Q(target_reference__icontains=search_query) |
            Q(action__icontains=search_query) |
            Q(ai_recommendation__icontains=search_query) |
            Q(final_decision__icontains=search_query) |
            Q(reason__icontains=search_query) |
            Q(action_details__icontains=search_query) |
            Q(performed_by__icontains=search_query)
        )

    if event_filter and event_filter != 'ALL':
        logs = logs.filter(event_type=event_filter)

    if transaction_filter and transaction_filter != 'ALL':
        logs = logs.filter(Q(transaction__transaction_id=transaction_filter) | Q(target_reference=transaction_filter))

    if status_filter and status_filter != 'ALL':
        logs = logs.filter(status=status_filter)

    paginator = Paginator(logs, 15)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    # Fetch list of distinct transactions for dropdown filter
    distinct_transactions = PaymentTransaction.objects.values_list('transaction_id', flat=True).distinct()

    context = {
        'page_title': 'AI Recovery Audit Trail',
        'logs': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'event_filter': event_filter,
        'transaction_filter': transaction_filter,
        'status_filter': status_filter,
        'event_type_choices': AuditLog.EVENT_TYPE_CHOICES,
        'status_choices': AuditLog.STATUS_CHOICES,
        'distinct_transactions': distinct_transactions,
    }
    return render(request, 'core/audit_logs.html', context)


def settings_view(request):
    """
    System & Recovery Settings View.
    """
    context = {
        'page_title': 'Settings',
    }
    return render(request, 'core/settings.html', context)


def transaction_detail(request, pk):
    """
    Renders detailed view of a single PaymentTransaction with complete AI Recovery Lifecycle Audit Trail.
    """
    transaction = get_object_or_404(PaymentTransaction, pk=pk)
    audit_lifecycle_logs = transaction.audit_logs.all().order_by('timestamp')

    context = {
        'page_title': f"Transaction {transaction.transaction_id}",
        'transaction': transaction,
        'audit_lifecycle_logs': audit_lifecycle_logs,
    }
    return render(request, 'core/transaction_detail.html', context)


def analyze_transaction_view(request, pk):
    """
    Triggers AI analysis for a failed payment transaction using Gemini API / AI Service.
    Also auto-runs RecoveryDecisionEngine evaluation.
    """
    transaction = get_object_or_404(PaymentTransaction, pk=pk)

    if transaction.payment_status != PaymentTransaction.PAYMENT_STATUS_FAILED:
        messages.warning(request, "Only failed transactions can be analyzed by AI.")
        return redirect('transaction_detail', pk=pk)

    result = ai_service.analyze_payment_failure(transaction)

    if result.get('status') == 'SUCCESS':
        # Auto evaluate bounded decision engine
        RecoveryDecisionEngine.evaluate_transaction(transaction)
        messages.success(
            request,
            f"AI Failure Analysis & Recovery Strategy evaluation completed! (Engine: {result.get('source')})"
        )
    else:
        messages.error(request, f"AI Analysis failed: {result.get('message')}")

    return redirect('transaction_detail', pk=pk)


def evaluate_decision_view(request, pk):
    """
    Executes simulated strategy for RecoveryDecision via RecoveryDecisionEngine.
    """
    transaction = get_object_or_404(PaymentTransaction, pk=pk)

    decision_obj = RecoveryDecisionEngine.execute_simulated_decision(transaction)
    messages.success(
        request,
        f"Simulated execution complete for strategy: '{decision_obj.get_decision_display()}'. Status: Executed in Sandbox."
    )

    return redirect('transaction_detail', pk=pk)





