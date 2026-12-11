"""Easel's conversation list survives several tabs saving it (issue 266).

Seam: the chat page's own code, built from web/frontend and run in real headless Chromium tabs that share one
browser storage (one browser context), against a stand-in for Easel's backend. The stand-in is the one in
test_chat_turn_closes_once.py: it speaks the live send stream and the catch-up stream of a turn's event log. The list is
read back from `easel_sessions`, the page's own browser storage, which is where the page keeps its conversations.

A "tab that loaded earlier" is a real tab that opened before the other tab's work; nothing inside the page is replaced.
The one stand-in for another tab's save is a direct storage write, where a test has to land it inside a fresh tab's
250 ms wait.

Expected texts are literals made here from the pieces the stand-in sends, never read back from the page.

Skipped when this machine cannot start Chromium, cannot build the page, or has no Playwright.
"""

from __future__ import annotations

import json
import time

import pytest

from tests.test_chat_turn_closes_once import (
    FIRST, FIRST_TEXT, SECOND_TEXT, Backend, Turn, _build, two_turn_script, until,
)

OLD = [{"role": "user", "content": "旧问"}, {"role": "assistant", "content": "旧答"}]


def convo(id, title, created, messages=OLD, **extra):
    return {"id": id, "title": title, "created": created, "messages": [dict(m) for m in messages], **extra}


def seed(*chats, active=None):
    stored = {"easel_sessions": json.dumps(list(chats), ensure_ascii=False)}
    if active:
        stored["easel_active_session"] = active
    return stored


# --- the page, built once, and the stand-in backend ----------------------------------------------------------

@pytest.fixture(scope="module")
def built_page(tmp_path_factory):
    out = tmp_path_factory.mktemp("easel-page")
    if not _build(out):
        pytest.skip("the chat page cannot be built here (needs its packages installed and a working node)")
    return out


@pytest.fixture(scope="module")
def built_development_page(tmp_path_factory):
    out = tmp_path_factory.mktemp("easel-page-development")
    if not _build(out, development=True):
        pytest.skip("the development build of the chat page cannot be made here")
    return out


def _backend(page_dir):
    backend = Backend(page_dir)
    backend.script = two_turn_script
    return backend


@pytest.fixture
def backend(built_page):
    backend = _backend(built_page)
    yield backend
    backend.close()


@pytest.fixture
def development_backend(built_development_page):
    backend = _backend(built_development_page)
    yield backend
    backend.close()


@pytest.fixture
def browser(chromium):
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


PERSONAS = [{"name": "甲", "description": ""}, {"name": "乙", "description": ""}]


@pytest.fixture
def new_browser_storage(browser, backend):
    """A browser profile: every tab opened from it shares one storage. `stored` is written once, before any tab runs."""

    def make(stored=None, backend=backend):
        context = browser.new_context()
        context.route("**/api/status", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"gateway": True, "runtime": "openclaw", "skills": [], "personas": PERSONAS})))
        if stored:
            context.add_init_script(
                "if (!localStorage.getItem('seeded')) { localStorage.setItem('seeded', '1');"
                f" for (const [k, v] of Object.entries({json.dumps(stored)})) localStorage.setItem(k, v); }}")
        context.backend = backend
        return context

    return make


def open_tab(context, init_script=None):
    page = context.new_page()
    if init_script:
        page.add_init_script(init_script)
    page.goto(context.backend.url + "/")
    page.get_by_text("对话", exact=True).first.click()
    page.wait_for_selector("textarea.chat-input")
    return page


# --- helpers ------------------------------------------------------------------------------------------------

def stored(page):
    return json.loads(page.evaluate("localStorage.getItem('easel_sessions')") or "[]")


def chat(page, id):
    return next((c for c in stored(page) if c["id"] == id), None)


def said(chat):
    return [(m["role"], m["content"]) for m in chat["messages"]] if chat else None


def send(page, text):
    page.fill("textarea.chat-input", text)
    page.press("textarea.chat-input", "Enter")


def item(page, title):
    return page.locator(".session-item", has_text=title)


def act(page, title, button):
    """Press one of a sidebar conversation's own buttons (they show while the pointer is over it)."""
    row = item(page, title)
    row.hover()
    row.locator(f'[title="{button}"]').click()


def by_first_message(page, text):
    return next((c for c in stored(page) if c["messages"] and c["messages"][0]["content"] == text), None)


def made_a_conversation_and_closed(context, text="first"):
    """A second tab opens, makes a conversation (its first message and the whole reply) and closes. Returns its id."""
    tab = open_tab(context)
    send(tab, text)
    assert until(lambda: len((by_first_message(tab, text) or {"messages": []})["messages"]) == 2, 15)
    id = by_first_message(tab, text)["id"]
    tab.close()
    return id


# --- one tab's save keeps what other tabs added --------------------------------------------------------------

def test_a_message_sent_in_a_tab_that_loaded_earlier_keeps_the_conversation_a_closed_tab_made(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题", 100), active="c1"))
    tab_a = open_tab(context)                                  # loads before the other tab does anything
    made = made_a_conversation_and_closed(context)
    send(tab_a, "second")
    assert until(lambda: len((chat(tab_a, "c1") or {"messages": []})["messages"]) == 4, 15)
    assert said(chat(tab_a, "c1")) == [("user", "旧问"), ("assistant", "旧答"), ("user", "second"), ("assistant", SECOND_TEXT)]
    assert said(chat(tab_a, made)) == [("user", "first"), ("assistant", FIRST_TEXT)]


@pytest.mark.parametrize("change", ["new chat", "rename", "archive", "delete"])
def test_a_list_change_in_a_tab_that_loaded_earlier_keeps_the_conversation_a_closed_tab_made(new_browser_storage, change):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), convo("c2", "旧话题乙", 50), active="c1"))
    tab_a = open_tab(context)
    made = made_a_conversation_and_closed(context)
    if change == "new chat":
        tab_a.locator(".new-chat-btn").click()
    elif change == "rename":
        act(tab_a, "旧话题乙", "重命名")
        tab_a.fill(".session-rename-input", "改了名")
        tab_a.press(".session-rename-input", "Enter")
    elif change == "archive":
        act(tab_a, "旧话题乙", "归档")
    else:
        tab_a.once("dialog", lambda dialog: dialog.accept())
        act(tab_a, "旧话题乙", "删除")
    expected = {"new chat": lambda c: c["c2"]["title"] == "旧话题乙",
                "rename": lambda c: c["c2"]["title"] == "改了名",
                "archive": lambda c: c["c2"].get("archived") is True,
                "delete": lambda c: "c2" not in c}
    by_id = lambda: {c["id"]: c for c in stored(tab_a)}
    assert until(lambda: expected[change](by_id()), 8), by_id()
    assert made in by_id(), "the conversation the closed tab made is gone from the stored list"
    assert said(by_id()[made]) == [("user", "first"), ("assistant", FIRST_TEXT)]
    assert said(by_id()["c1"]) == [("user", "旧问"), ("assistant", "旧答")]


# --- a conversation another tab added to ----------------------------------------------------------------------

def waiting_turn_stored_as_unanswered():
    """c2 as a tab that loaded earlier sees it: the user's message sent, its turn still running (turn t-c2)."""
    return convo("c2", "旧话题乙", 50, [{"role": "user", "content": "first"}], pendingTurnId="t-c2")


def a_second_tab_gets_the_reply_to_c2(context):
    """The turn t-c2 has finished on the backend. A second tab opens c2 from its sidebar, catches up on it and closes."""
    turn = context.backend.turns["t-c2"] = Turn()
    for piece in FIRST:
        turn.add("token", piece)
    turn.add("done", {"sessionKey": "web:test"})
    tab_b = open_tab(context)
    item(tab_b, "旧话题乙").click()
    assert until(lambda: len((chat(tab_b, "c2") or {"messages": []})["messages"]) == 2, 15), chat(tab_b, "c2")
    tab_b.close()


def test_messages_another_tab_added_to_a_conversation_stay_when_a_tab_that_loaded_earlier_saves_another_one(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), waiting_turn_stored_as_unanswered(), active="c1"))
    tab_a = open_tab(context)
    a_second_tab_gets_the_reply_to_c2(context)
    send(tab_a, "second")
    assert until(lambda: len((chat(tab_a, "c1") or {"messages": []})["messages"]) == 4, 15)
    assert said(chat(tab_a, "c2")) == [("user", "first"), ("assistant", FIRST_TEXT)]


def test_opening_a_conversation_another_tab_added_to_shows_those_messages_and_the_next_message_follows_them(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), waiting_turn_stored_as_unanswered(), active="c1"))
    tab_a = open_tab(context)
    a_second_tab_gets_the_reply_to_c2(context)                 # this tab has not saved anything since
    item(tab_a, "旧话题乙").click()
    tab_a.get_by_text("第一轮199段。").first.wait_for()        # the other tab's reply is on the page
    tab_a.wait_for_timeout(1500)                               # time for a reply to be fetched a second time
    assert said(chat(tab_a, "c2")) == [("user", "first"), ("assistant", FIRST_TEXT)]
    send(tab_a, "second")
    assert until(lambda: len((chat(tab_a, "c2") or {"messages": []})["messages"]) == 4, 15)
    tab_a.wait_for_timeout(700)
    assert said(chat(tab_a, "c2")) == [
        ("user", "first"), ("assistant", FIRST_TEXT), ("user", "second"), ("assistant", SECOND_TEXT)]


# --- a conversation deleted on purpose stays deleted ----------------------------------------------------------

def test_a_conversation_deleted_in_one_tab_stays_deleted_when_a_tab_that_loaded_earlier_saves_another_one(new_browser_storage):
    context = new_browser_storage(seed(
        convo("c1", "旧话题甲", 100), convo("c2", "旧话题乙", 50), convo("c3", "旧话题丙", 20), active="c1"))
    tab_a = open_tab(context)
    tab_b = open_tab(context)
    tab_b.once("dialog", lambda dialog: dialog.accept())
    act(tab_b, "旧话题丙", "删除")
    assert until(lambda: chat(tab_b, "c3") is None, 8), "the delete button did not remove the conversation"
    send(tab_a, "second")
    assert until(lambda: len((chat(tab_a, "c1") or {"messages": []})["messages"]) == 4, 15)
    assert sorted(c["id"] for c in stored(tab_a) if c["messages"]) == ["c1", "c2"]


# --- two tabs each start a conversation ----------------------------------------------------------------------

def test_two_tabs_each_start_a_new_chat_and_send_a_first_message_under_the_profile_each_chose(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), active="c1"))
    tab_a = open_tab(context)
    tab_b = open_tab(context)
    tab_a.select_option(".persona-select", "甲")
    tab_b.select_option(".persona-select", "乙")
    tab_a.locator(".new-chat-btn").click()
    tab_b.locator(".new-chat-btn").click()
    send(tab_a, "first")
    assert until(lambda: len((by_first_message(tab_a, "first") or {"messages": []})["messages"]) == 2, 15)
    send(tab_b, "second")
    assert until(lambda: len((by_first_message(tab_b, "second") or {"messages": []})["messages"]) == 2, 15)
    assert by_first_message(tab_a, "first").get("persona") == "甲"
    assert by_first_message(tab_a, "second").get("persona") == "乙"
    assert said(by_first_message(tab_a, "first")) == [("user", "first"), ("assistant", FIRST_TEXT)]
    assert said(by_first_message(tab_a, "second")) == [("user", "second"), ("assistant", SECOND_TEXT)]


def test_two_tabs_each_press_new_chat_then_pick_a_profile_then_send_under_the_profile_each_chose(new_browser_storage):
    """The new-chat helper's order: 新对话 first, the profile second. The second tab's new chat pushes the first tab's
    empty chat out of the stored list before the first tab has chosen its profile."""
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), active="c1"))
    tab_a = open_tab(context)
    tab_b = open_tab(context)
    tab_a.locator(".new-chat-btn").click()
    tab_b.locator(".new-chat-btn").click()
    tab_a.select_option(".persona-select", "甲")
    tab_b.select_option(".persona-select", "乙")
    send(tab_a, "first")
    assert until(lambda: len((by_first_message(tab_a, "first") or {"messages": []})["messages"]) == 2, 15)
    send(tab_b, "second")
    assert until(lambda: len((by_first_message(tab_b, "second") or {"messages": []})["messages"]) == 2, 15)
    assert by_first_message(tab_a, "first").get("persona") == "甲"
    assert by_first_message(tab_a, "second").get("persona") == "乙"
    assert said(by_first_message(tab_a, "first")) == [("user", "first"), ("assistant", FIRST_TEXT)]
    assert said(by_first_message(tab_a, "second")) == [("user", "second"), ("assistant", SECOND_TEXT)]


# A fresh tab asks the others whether one of them is using the last conversation, and waits 250 ms for an answer.
# `easel_sessions` gets a conversation from another tab inside that wait, as the tab's query goes out.
ANOTHER_TAB_SAVES_DURING_THE_WAIT = """
(() => {
  const send = BroadcastChannel.prototype.postMessage;
  BroadcastChannel.prototype.postMessage = function (message) {
    if (message && message.type === 'query') {
      const list = JSON.parse(localStorage.getItem('easel_sessions') || '[]');
      list.unshift({ id: 'made-meanwhile', title: '期间新建', created: 5000,
                     messages: [{ role: 'user', content: '期间' }, { role: 'assistant', content: '期间答' }] });
      localStorage.setItem('easel_sessions', JSON.stringify(list));
    }
    return send.call(this, message);
  };
})();
"""


def test_a_conversation_another_tab_makes_while_a_fresh_tab_waits_is_still_stored_after_the_fresh_tab_makes_its_own(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), active="c1"))
    open_tab(context)                                          # a tab using c1, so the fresh tab opens a new chat
    fresh = open_tab(context, ANOTHER_TAB_SAVES_DURING_THE_WAIT)
    ids = [c["id"] for c in stored(fresh)]
    assert "made-meanwhile" in ids, ids
    assert "c1" in ids and len(ids) == 3, ids                  # and the fresh tab's own empty chat


# --- the cap and the one empty chat ---------------------------------------------------------------------------

def test_a_new_conversation_with_100_stored_drops_only_the_oldest(new_browser_storage):
    hundred = [convo(f"s{n:03d}", f"话题{n:03d}", 10_000 - n) for n in range(100)]
    context = new_browser_storage(seed(*hundred, active="s000"))
    tab = open_tab(context)
    tab.locator(".new-chat-btn").click()
    assert until(lambda: len(stored(tab)) == 100 and stored(tab)[0]["messages"] == [], 8), len(stored(tab))
    assert [c["id"] for c in stored(tab)][1:] == [f"s{n:03d}" for n in range(99)]


def test_a_second_new_chat_leaves_one_empty_conversation_in_the_list(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), active="c1"))
    tab = open_tab(context)
    tab.locator(".new-chat-btn").click()
    tab.locator(".new-chat-btn").click()
    assert until(lambda: [c["id"] for c in stored(tab) if not c["messages"]] != [], 8)
    tab.wait_for_timeout(300)
    assert len([c for c in stored(tab) if not c["messages"]]) == 1
    assert [c["id"] for c in stored(tab)][-1] == "c1"


# --- a conversation the stored list lost is written back when its tab changes it -------------------------------

def test_a_conversation_another_page_removed_is_written_back_when_its_tab_sends_a_message(new_browser_storage):
    context = new_browser_storage(seed(convo("c1", "旧话题甲", 100), active="c1"))
    tab = open_tab(context)
    tab.evaluate("localStorage.setItem('easel_sessions', '[]')")   # a page running older code saved a list without c1
    send(tab, "second")
    assert until(lambda: len((chat(tab, "c1") or {"messages": []})["messages"]) == 4, 15), stored(tab)
    assert said(chat(tab, "c1")) == [("user", "旧问"), ("assistant", "旧答"), ("user", "second"), ("assistant", SECOND_TEXT)]


# --- every message and reply is stored once ----------------------------------------------------------------

def one_exchange_is_stored_once(tab):
    send(tab, "first")
    assert until(lambda: any(len(c["messages"]) >= 2 for c in stored(tab)), 15)
    tab.wait_for_timeout(700)
    chats = [c for c in stored(tab) if c["messages"]]
    assert [said(c) for c in chats] == [[("user", "first"), ("assistant", FIRST_TEXT)]]


def test_a_message_and_its_reply_are_stored_once(new_browser_storage):
    one_exchange_is_stored_once(open_tab(new_browser_storage()))


def test_a_message_and_its_reply_are_stored_once_when_react_runs_every_state_update_twice(
        new_browser_storage, development_backend, built_development_page):
    assert any("Download the React DevTools" in f.read_text(encoding="utf-8", errors="replace")
               for f in (built_development_page / "assets").glob("*.js")), "this is not React's development build"
    one_exchange_is_stored_once(open_tab(new_browser_storage(backend=development_backend)))
