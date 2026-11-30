"""Test the terminal log sink."""

# Standard Library
import io
import sys

# Third Party
import pytest

# Project
from hyperglass import log as log_module
from hyperglass.log import log, init_logger, _escape_markup

# Text that loguru would read as colour markup or format fields if it reached a format template.
AWKWARD = (
    "syntax error, expecting <command>",
    "unknown {master:0}",
    "empty {}",
    r"C:\path\ and \<b> and \\<b>",
    "</> <red>red</red> <fg #fff>",
    "<{x}> {<b>} <a{b>",
    "[bold]rich markup[/bold]",
    "ends with a backslash \\",
)


@pytest.fixture
def tty_console(monkeypatch):
    """Run `init_logger` as if attached to a terminal and collect what the Rich console prints."""
    output = io.StringIO()
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    # Patch Rich's private attributes: the `file` and `width` properties would be
    # restored to their computed values, pinning the shared console afterwards.
    monkeypatch.setattr(log_module.HyperglassConsole, "_file", output)
    monkeypatch.setattr(log_module.HyperglassConsole, "_width", 1000)
    init_logger()
    yield output
    log.remove()
    log.add(sys.stderr)


@pytest.mark.parametrize("text", AWKWARD)
def test_tty_sink_prints_message_verbatim(tty_console, capsys, text):
    log.info(text)
    log.complete()
    assert text in tty_console.getvalue()
    assert "Logging error in Loguru Handler" not in capsys.readouterr().err


@pytest.mark.parametrize("text", AWKWARD)
def test_tty_sink_prints_bound_extra_verbatim(tty_console, capsys, text):
    log.bind(error=text).error("Device error")
    log.complete()
    printed = tty_console.getvalue()
    assert "Device error" in printed
    assert f"error={text!r}" in printed
    assert "Logging error in Loguru Handler" not in capsys.readouterr().err


@pytest.mark.parametrize("text", AWKWARD)
def test_escaped_text_keeps_template_markup(text):
    """Escaped text comes out verbatim and markup elsewhere in the template is still applied."""
    output = io.StringIO()
    handler = log.add(
        output,
        format=lambda _: "<red>{message}</red> " + _escape_markup(text) + "\n",
        colorize=True,
    )
    try:
        log.info("<b>message</b>")
    finally:
        log.remove(handler)
    assert output.getvalue() == f"\x1b[31m<b>message</b>\x1b[0m {text}\n"
