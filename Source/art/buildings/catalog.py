import inspect, sys, importlib
from kit import Model
MODELS = {}
for name in ("house", "smithy", "watchtower", "town", "grand", "small", "defences", "centres", "people", "beasts", "beasts_wild", "beasts_tall", "riders", "labyrinth"):
    try: mod = importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name != name: raise
        continue
    for k, f in vars(mod).items():
        if inspect.isfunction(f) and f.__module__ == name and not inspect.signature(f).parameters and not k.startswith("_"): MODELS[k] = f
