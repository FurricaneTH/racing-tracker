import importlib

import pytest


@pytest.mark.parametrize("module", ["common", "fetcher", "database", "filtering", "ui"])
def test_modules_importable(module):
    importlib.import_module(module)
