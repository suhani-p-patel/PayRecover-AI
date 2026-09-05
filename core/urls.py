from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('demo-recovery/<int:pk>/', views.demo_recovery_action_view, name='demo_recovery_action'),
    path('transactions/', views.transactions_list, name='transactions'),
    path('transactions/<int:pk>/', views.transaction_detail, name='transaction_detail'),
    path('transactions/<int:pk>/analyze/', views.analyze_transaction_view, name='analyze_transaction'),
    path('transactions/<int:pk>/evaluate/', views.evaluate_decision_view, name='evaluate_decision'),
    path('transactions/<int:pk>/run-agent/', views.run_single_recovery_agent_view, name='run_agent'),
    path('recovery/', views.recovery_queue, name='recovery'),
    path('recovery/run-batch/', views.run_batch_recovery_view, name='run_batch_recovery'),
    path('analytics/', views.analytics, name='analytics'),
    path('audit-logs/', views.audit_logs, name='audit_logs'),
    path('settings/', views.settings_view, name='settings'),
]



