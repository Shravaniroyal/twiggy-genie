from app.agent import Session, gate_open


def test_yes_without_preview_does_not_open_gate():
    st = Session(user_id=1)
    assert not gate_open(st, "yes")


def test_yes_after_preview_opens_gate():
    st = Session(user_id=1, awaiting_yes=True, confirmation_id="cnf_x")
    assert gate_open(st, "yes please")


def test_yes_after_stale_preview_does_not_open_gate():
    st = Session(user_id=1, awaiting_yes=False, confirmation_id="cnf_x")
    assert not gate_open(st, "yes")


def test_non_yes_text_never_opens_gate():
    st = Session(user_id=1, awaiting_yes=True, confirmation_id="cnf_x")
    assert not gate_open(st, "make it two")
    assert not gate_open(st, "yes but change the paneer")