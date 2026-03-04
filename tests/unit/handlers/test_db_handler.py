# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import DBHandlerFactory


@pytest.mark.parametrize("driver", ["PostgreSQL", "Redshift"])
def test_db_handler_factory(driver):
    kwargs = {"test_1": 1, "test_2": 2}

    handler = DBHandlerFactory.get_handler(driver, **kwargs)

    assert handler.kwargs == kwargs
    assert handler.driver == driver

    with pytest.raises(exceptions.IllegalArgumentError):
        _ = DBHandlerFactory.get_handler("invalid", **kwargs)
