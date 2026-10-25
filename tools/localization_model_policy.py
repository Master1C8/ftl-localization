"""Fail closed before localization model requests; no provider/model probes."""

APPROVED_MODELS = frozenset({'gpt-6.1-sol'})


def require_localization_model(model, reasoning):
    if not isinstance(model, str) or not model.strip():
        raise ValueError('An explicitly verified localization model is required')
    if 'astra' in model.casefold():
        raise ValueError('Owner prohibition: NEVER use Astra for any localization task')
    if model not in APPROVED_MODELS:
        raise ValueError('Unverified or unapproved localization model/alias: ' + model)
    if reasoning not in {'low', 'medium', 'high', 'xhigh', 'max', 'ultra'}:
        raise ValueError('An explicit supported reasoning level is required')
    return model, reasoning
