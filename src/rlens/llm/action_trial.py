"""Action denemesi: bilerek eşiği aşan bir fonksiyon. Birleştirilmeyecek."""


def trial_label(name, model, provider, target, attempt, calls, tokens, cached):
    """Bir çağrıyı tek satırda anlatır; parametre sayısı bilerek fazla."""
    return f"{name} {model} {provider} {target} {attempt} {calls} {tokens} {cached}"
