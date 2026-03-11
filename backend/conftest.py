"""
Root conftest for pytest-django.
"""
import pytest


@pytest.fixture(autouse=True)
def enable_db_access_for_all_tests(db):
    """Give all tests access to the database by default."""
    pass
