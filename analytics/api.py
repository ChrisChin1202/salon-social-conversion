"""JSON API（供 ECharts 前端使用）。"""
import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .services import aggregates, data_loader, training
from .services.simulator import SimulationError, evaluate_budget, predict_single


def _filters(request) -> dict:
    g = request.GET
    return {
        'salon_name': [v for v in g.getlist('salon') if v],
        'platform': [v for v in g.getlist('platform') if v],
        'date_from': g.get('from') or None,
        'date_to': g.get('to') or None,
    }


def _json_body(request) -> dict:
    try:
        data = json.loads(request.body or b'{}')
    except json.JSONDecodeError:
        raise SimulationError('JSON 格式錯誤')
    if not isinstance(data, dict):
        raise SimulationError('JSON 需為物件')
    return data


def _err(msg, status=400):
    return JsonResponse({'error': msg}, status=status, json_dumps_params={'ensure_ascii': False})


def _ok(data):
    return JsonResponse(data, safe=not isinstance(data, list),
                        json_dumps_params={'ensure_ascii': False})


@require_GET
def kpis(request):
    return _ok(aggregates.kpis(data_loader.get_dataframe(_filters(request))))


@require_GET
def trend(request):
    return _ok(aggregates.trend(data_loader.get_dataframe(_filters(request))))


@require_GET
def funnel(request):
    return _ok(aggregates.funnel(data_loader.get_dataframe(_filters(request))))


@require_GET
def breakdown(request, dim):
    if dim not in aggregates.DIMENSIONS:
        return _err(f'不支援的維度: {dim}', 404)
    return _ok(aggregates.by_dimension(data_loader.get_dataframe(_filters(request)), dim))


@require_GET
def heatmap(request):
    return _ok(aggregates.heatmap_weekday_hour(data_loader.get_dataframe(_filters(request))))


@require_GET
def model_metrics(request):
    m = training.load_metrics()
    if not m:
        return _err('尚未訓練模型', 503)
    task = request.GET.get('task', 'clf')
    scenario = request.GET.get('scenario', 'pre')
    if task not in training.TASKS or scenario not in training.SCENARIOS:
        return _err('task / scenario 參數錯誤')
    rows = [{k: r[k] for k in ('id', 'algo', 'label', 'cv', 'test', 'is_best')}
            for r in m['runs'].values() if r['task'] == task and r['scenario'] == scenario]
    # 發布前 vs 發布後 對照（各取最佳）
    compare = {}
    for sc in training.SCENARIOS:
        best = next(r for r in m['runs'].values()
                    if r['task'] == task and r['scenario'] == sc and r['is_best'])
        compare[sc] = {'algo': best['algo'], 'label': best['label'], 'test': best['test']}
    return _ok({'task': task, 'scenario': scenario, 'rows': rows, 'compare': compare,
                'meta': {k: m[k] for k in ('generated_at', 'cutoff', 'train_range', 'test_range',
                                           'n_train', 'n_test', 'train_pos_rate',
                                           'test_pos_rate')}})


@require_GET
def model_curves(request, run_id):
    m = training.load_metrics()
    if not m:
        return _err('尚未訓練模型', 503)
    for r in m['runs'].values():
        if r['id'] == run_id:
            return _ok({k: r[k] for k in ('id', 'task', 'scenario', 'algo', 'label', 'curves',
                                          'importance', 'test')})
    return _err('找不到模型', 404)


@require_POST
def simulate(request):
    try:
        return _ok(evaluate_budget(_json_body(request)))
    except SimulationError as e:
        return _err(str(e))


optimize = simulate


@require_POST
def predict(request):
    try:
        return _ok(predict_single(_json_body(request)))
    except SimulationError as e:
        return _err(str(e))
