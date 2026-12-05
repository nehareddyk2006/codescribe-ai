from collections import OrderedDict

MAX_ANALYSES = 5

_analysis_cache = OrderedDict()


def save_analysis(analysis_id, context):
    _analysis_cache[analysis_id] = context
    _analysis_cache.move_to_end(analysis_id)

    while len(_analysis_cache) > MAX_ANALYSES:
        _analysis_cache.popitem(last=False)


def get_analysis(analysis_id):
    context = _analysis_cache.get(analysis_id)

    if context is not None:
        _analysis_cache.move_to_end(analysis_id)

    return context