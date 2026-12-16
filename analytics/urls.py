from django.urls import path

from . import api, views

app_name = 'analytics'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('methodology/', views.methodology, name='methodology'),
    path('models/', views.model_report, name='model_report'),
    path('simulator/', views.simulator, name='simulator'),
    path('predict/', views.predict, name='predict'),

    path('api/kpis/', api.kpis, name='api_kpis'),
    path('api/trend/', api.trend, name='api_trend'),
    path('api/funnel/', api.funnel, name='api_funnel'),
    path('api/breakdown/<str:dim>/', api.breakdown, name='api_breakdown'),
    path('api/heatmap/', api.heatmap, name='api_heatmap'),
    path('api/models/metrics/', api.model_metrics, name='api_model_metrics'),
    path('api/models/curves/<int:run_id>/', api.model_curves, name='api_model_curves'),
    path('api/simulate/', api.simulate, name='api_simulate'),
    path('api/optimize/', api.optimize, name='api_optimize'),
    path('api/predict/', api.predict, name='api_predict'),
]
