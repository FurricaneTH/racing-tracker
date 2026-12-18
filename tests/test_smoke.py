import importlib

import pytest


@pytest.mark.parametrize("module", ["fetcher", "database", "filtering", "ui"])
def test_modules_importable(module):
    importlib.import_module(module)
