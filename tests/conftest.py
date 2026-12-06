from datetime import datetime

import pytest

from stockeval.data.demo import DemoProvider


@pytest.fixture(scope="session")
def provider() -> DemoProvider:
    return DemoProvider(end=datetime(2026, 6, 30))


@pytest.fixture(scope="session")
def macro_us(provider):
    return provider.get_macro("United States")
