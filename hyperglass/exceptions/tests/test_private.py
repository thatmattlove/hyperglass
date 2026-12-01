"""Test formatting of private error messages."""

# Third Party
import pytest
from pydantic import BaseModel, ValidationError

# Local
from .._common import PublicHyperglassError, PrivateHyperglassError
from ..private import ConfigError, ParsingError, ConfigInvalid


class _Model(BaseModel):
    name: str
    port: int


def test_config_invalid_lists_pydantic_errors():
    """ConfigInvalid formats exactly the errors of a real ValidationError (#449)."""
    with pytest.raises(ValidationError) as exc:
        _Model(name=None, port="not-a-port")

    errors = exc.value.errors()
    assert len(errors) == 2

    message = ConfigInvalid(errors=errors).message

    assert message.count("Field: ") == len(errors)
    assert f"Field: name\n  Error: {errors[0]['msg']}" in message
    assert f"Field: port\n  Error: {errors[1]['msg']}" in message


def test_private_error_level_keyword():
    """`level` sets the instance level instead of being formatted into the message (#547)."""
    err = ConfigError("Command '{c}' is missing '{k}'", level="danger", c="cmd", k="attr")

    assert err.level == "danger"
    assert err.status_code == 500
    assert err.message == "Command 'cmd' is missing 'attr'"
    assert sorted(err.keywords) == ["attr", "cmd"]


def test_private_error_default_level():
    """A private error keeps its class level when no level is passed."""
    assert ConfigError("boom").level == "warning"
    assert ConfigError("boom").status_code == 400


def test_validation_error_message_matches_config_invalid():
    """A ValidationError passed as a message uses the ConfigInvalid format (#457)."""
    with pytest.raises(ValidationError) as exc:
        _Model(name=None, port="not-a-port")

    message = ParsingError(exc.value).message

    assert message == ConfigInvalid(errors=exc.value.errors()).message
    assert message.count("Field: ") == 2


@pytest.mark.parametrize("base", (PublicHyperglassError, PrivateHyperglassError))
def test_subclass_level(base):
    """Both error bases take the class level from the subclass definition (#457)."""

    class Default(base):
        pass

    class Danger(base, level="danger"):
        pass

    class Inherited(Danger):
        pass

    assert Default._level == "warning"
    assert Danger._level == "danger"
    assert Inherited._level == "danger"
    assert base._level == "warning"
