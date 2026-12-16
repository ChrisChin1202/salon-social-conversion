"""頁面 views。資料由前端呼叫 /api/* 取得。"""
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie

from .services import aggregates, data_loader, training


def _ctx(active, **extra):
    df = data_loader.get_dataframe()
    ctx = {
        'active': active,
        'has_data': not df.empty,
        'models_ready': training.models_ready(),
        'opts': aggregates.options(df) if not df.empty else {},
    }
    ctx.update(extra)
    return ctx


def dashboard(request):
    return render(request, 'analytics/dashboard.html', _ctx('dashboard'))


def methodology(request):
    m = training.load_metrics() or {}
    df = data_loader.get_dataframe()
    data_info = {}
    if not df.empty:
        data_info = {
            'rows': len(df), 'salons': df['salon_id'].nunique(),
            'date_min': df['publish_date'].min().strftime('%Y-%m-%d'),
            'date_max': df['publish_date'].max().strftime('%Y-%m-%d'),
            'visit_rate': round(float((df['attributed_store_visits'] > 0).mean()) * 100, 1),
        }
    return render(request, 'analytics/methodology.html',
                  _ctx('methodology', meta=m, data_info=data_info,
                       algo_labels=training.ALGO_LABELS))


def model_report(request):
    return render(request, 'analytics/model_report.html', _ctx('model_report'))


@ensure_csrf_cookie
def simulator(request):
    return render(request, 'analytics/simulator.html',
                  _ctx('simulator', default_paid_cost=settings.DEFAULT_PAID_COST,
                       hours=list(range(9, 22)), months=list(range(1, 13)),
                       discounts=[0, 5, 10, 15, 20]))


@ensure_csrf_cookie
def predict(request):
    return render(request, 'analytics/predict.html',
                  _ctx('predict', hours=list(range(9, 22)), months=list(range(1, 13)),
                       discounts=[0, 5, 10, 15, 20]))
