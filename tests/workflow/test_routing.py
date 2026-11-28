import pytest

from code_agent.workflow.routing import Intent, classify


@pytest.mark.parametrize("task, intent", [
    ("run the test cases", Intent.RUN_TESTS),
    ("run test_users.py", Intent.RUN_TESTS),
    ("execute pytest", Intent.RUN_TESTS),
    ("rerun the tests for login", Intent.RUN_TESTS),
    ("fix the errors and run the tests", Intent.FIX_TESTS),
    ("run tests and debug the failures", Intent.FIX_TESTS),
    ("add a /status endpoint", Intent.EDIT),
    ("fix the typo in main.py", Intent.EDIT),      # fix without running tests
    ("write tests for the users router", Intent.EDIT),
])
def test_classify(task, intent):
    assert classify(task) is intent
