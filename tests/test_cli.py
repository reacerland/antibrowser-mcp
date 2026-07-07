import pytest

from antibrowser import cli


def test_no_subcommand_returns_zero_and_does_not_launch(capsys, monkeypatch):
    """`antibrowser` with no subcommand prints help and exits 0."""
    called = {"launch": False}

    async def fake_launch(*a, **kw):
        called["launch"] = True
        return None

    monkeypatch.setattr(cli, "_launch_context", fake_launch)

    code = cli.main([])
    out = capsys.readouterr().out
    assert code == 0
    assert "usage:" in out.lower() or "antibrowser" in out.lower()
    assert called["launch"] is False


def test_open_with_no_urls_calls_open_command(monkeypatch):
    """`antibrowser open` dispatches to open_command with empty URL list."""
    captured = {"urls": None, "humanize": None, "called": False}

    async def fake_open(urls, humanize=False):
        captured["urls"] = urls
        captured["humanize"] = humanize
        captured["called"] = True
        return 0

    monkeypatch.setattr(cli, "open_command", fake_open)
    code = cli.main(["open"])
    assert code == 0
    assert captured["called"] is True
    assert captured["urls"] == []
    assert captured["humanize"] is False


def test_open_with_urls_passes_them(monkeypatch):
    """`antibrowser open https://a https://b` dispatches with the URL list."""
    captured = {"urls": None, "humanize": None}

    async def fake_open(urls, humanize=False):
        captured["urls"] = urls
        captured["humanize"] = humanize
        return 0

    monkeypatch.setattr(cli, "open_command", fake_open)
    code = cli.main(["open", "https://a.com", "https://b.com"])
    assert code == 0
    assert captured["urls"] == ["https://a.com", "https://b.com"]
    assert captured["humanize"] is False


def test_open_humanize_flag_forwarded(monkeypatch):
    """`antibrowser open --humanize URL` dispatches with humanize=True."""
    captured = {"humanize": None}

    async def fake_open(urls, humanize=False):
        captured["urls"] = urls
        captured["humanize"] = humanize
        return 0

    monkeypatch.setattr(cli, "open_command", fake_open)
    code = cli.main(["open", "--humanize", "https://a.com"])
    assert code == 0
    assert captured["humanize"] is True
    assert captured["urls"] == ["https://a.com"]


def test_unknown_subcommand_returns_nonzero(capsys):
    """`antibrowser bogus` should error via argparse."""
    with pytest.raises(SystemExit) as exc:
        cli.main(["bogus"])
    assert exc.value.code != 0
