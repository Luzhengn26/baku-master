# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.state import BakuState


def test_baku_state():
    state = BakuState(999, "TEST_STATE", "TEST_GROUP")
    assert state.code == 999
    assert state.name == "TEST_STATE"
    assert state.group == "TEST_GROUP"


def test_default_group():
    state = BakuState(998, "TEST_STATE", None)
    assert state.group == "TEST_STATE"


def test_uniqueness():
    BakuState(997, "TEST_STATE", None)

    with pytest.raises(exceptions.DuplicatedBakuStateError):
        BakuState(997, "TEST_STATE_2", None)
