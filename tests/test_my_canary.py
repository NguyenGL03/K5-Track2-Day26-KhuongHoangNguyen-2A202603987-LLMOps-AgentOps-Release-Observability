from lab.canary import StickyRouter


def test_session_keeps_cohort_when_percent_changes():
    router = StickyRouter(salt="test")
    router.set_percent(100)
    assert router.assign("open-ticket") == "canary"

    router.set_percent(0)
    assert router.assign("open-ticket") == "canary"
    assert router.assign("new-ticket") == "stable"


def test_abort_drains_canary_and_routes_new_sessions_to_stable():
    router = StickyRouter(salt="test")
    router.set_percent(100)
    assert router.assign("a") == "canary"
    assert router.assign("b") == "canary"

    assert router.abort() == ["a", "b"]
    assert router.assign("a") == "canary"
    assert router.assign("new-ticket") == "stable"


def test_end_session_allows_reassignment_under_current_policy():
    router = StickyRouter(salt="test")
    router.set_percent(100)
    assert router.assign("ticket") == "canary"
    router.end_session("ticket")
    router.set_percent(0)
    assert router.assign("ticket") == "stable"
