import pytest
from app.cloner.models import SnapshotMetadata
from app.bot.keyboards import (
    get_clone_options_keyboard,
    get_projects_list_keyboard,
    get_project_detail_keyboard,
)
from app.bot.bot import parse_clone_callback


def test_project_selection_hosting_options():
    """
    Verify that the hosting option is specifically and exclusively
    available in the project detail view when a user selects a project.
    """
    # 1. In general projects list keyboard, individual hosting toggle is NOT shown directly
    p1 = SnapshotMetadata(
        project_id="proj_1",
        original_url="https://site1.com",
        canonical_domain="site1.com",
    )
    p2 = SnapshotMetadata(
        project_id="proj_2",
        original_url="https://site2.com",
        canonical_domain="site2.com",
    )
    list_kb = get_projects_list_keyboard([p1, p2])

    all_list_callbacks = [
        btn.callback_data
        for row in list_kb.inline_keyboard
        for btn in row
        if btn.callback_data
    ]
    # In list keyboard, clicking selects the project
    assert "select_project:proj_1" in all_list_callbacks
    assert "select_project:proj_2" in all_list_callbacks
    # Directly toggling host is not on the list view
    assert not any(cb.startswith("action:host:") for cb in all_list_callbacks)

    # 2. When the user SELECTS a project, get_project_detail_keyboard is used:
    unhosted_detail_kb = get_project_detail_keyboard(p1)
    detail_callbacks = [
        btn.callback_data
        for row in unhosted_detail_kb.inline_keyboard
        for btn in row
        if btn.callback_data
    ]
    detail_texts = [
        btn.text
        for row in unhosted_detail_kb.inline_keyboard
        for btn in row
    ]

    # HOST THIS SITE button MUST be available here on project selection!
    assert "action:host:proj_1" in detail_callbacks
    assert any("Host This Site" in t for t in detail_texts)

    # 3. When project is already hosted, it displays "Stop Hosting"
    p1.is_hosted = True
    p1.hosted_url = "http://localhost:8000/archive/proj_1/index.html"
    hosted_detail_kb = get_project_detail_keyboard(p1)
    hosted_callbacks = [
        btn.callback_data
        for row in hosted_detail_kb.inline_keyboard
        for btn in row
        if btn.callback_data
    ]
    assert "action:unhost:proj_1" in hosted_callbacks


def test_telegram_callback_data_within_64_bytes():
    """
    Telegram Bot API strictly enforces:
    'Data to be sent in a callback query to the bot when button is pressed, 1-64 bytes'
    Ensure NO button ever exceeds 64 bytes even with long project IDs and long URLs.
    """
    long_project_id = "20261022_141615_bijzlitestseries_netlify_app"
    meta = SnapshotMetadata(
        project_id=long_project_id,
        original_url="https://bijzlitestseries.netlify.app/",
        canonical_domain="bijzlitestseries.netlify.app",
        is_hosted=True,
        hosted_url="https://app.github.dev/archive/20261022_141615_bijzlitestseries_netlify_app/index.html",
    )

    # 1. Detail Keyboard
    detail_kb = get_project_detail_keyboard(meta)
    for row in detail_kb.inline_keyboard:
        for btn in row:
            if btn.callback_data:
                assert len(btn.callback_data.encode("utf-8")) <= 64, (
                    f"Button callback exceeds 64 bytes: '{btn.callback_data}'"
                )

    # 2. Clone Options Keyboard with long URL
    long_url = "https://very-long-subdomain.example.com/deep/path/to/archive?query=value&session=123456789"
    clone_kb = get_clone_options_keyboard(long_url)
    for row in clone_kb.inline_keyboard:
        for btn in row:
            if btn.callback_data:
                assert len(btn.callback_data.encode("utf-8")) <= 64, (
                    f"Clone callback exceeds 64 bytes: '{btn.callback_data}'"
                )


def test_clone_callback_preserves_url_colons():
    url = "https://example.com/path?next=https://other.example"
    callback = get_clone_options_keyboard(url).inline_keyboard[1][0].callback_data

    assert callback == f"do_clone:1:{url}"
    assert parse_clone_callback(callback) == (1, url)


def test_clone_callback_uses_pending_url_when_url_does_not_fit():
    pending_url = "https://example.com/a"
    callback = get_clone_options_keyboard(
        "https://example.com/" + "a" * 100
    ).inline_keyboard[1][0].callback_data

    assert callback == "do_clone:1"
    assert parse_clone_callback(callback, pending_url) == (1, pending_url)
