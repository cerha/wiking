Testing rules
=============

The tests follow the
[testing rules of Pytis](https://github.com/cerha/pytis/blob/master/doc/standards/testing.md):
each behavior is tested at the lowest level where it is implemented and each
fix adds a test which fails without it.  This document describes the levels
of the web stack: LCG, Pytis web forms, Wiking and the applications built on
top of it (such as Biblio).

**Where to test**

- **LCG** (`lcg/test.py`, `make test`) -- content elements, exporters, the
  exported HTML of widgets and their JavaScript behavior (see the browser
  tests below).
- **Pytis web forms** (`pytis/web/test.py`) -- tested without a database:
  the form is exported over `MemData` and the resulting HTML is inspected by
  BeautifulSoup (see `TestBrowseForm`).  This covers the form controls
  (paging, index search, text search), messages, field editors and
  validation errors.
- **Wiking** -- the framework (`wiking/test.py`) and Wiking CMS
  (`wiking/cms/test.py`, `make test`).  The application runs in process
  through its WSGI interface (`webtest`), the CMS tests need the database
  `wiking-test` (`make db`).  This covers request handling, modules, the
  page structure, authentication and the CMS scenarios common to all
  applications (login, registration, password reset, user management).  The
  class `CMSTest` serves as the base of application tests.
- **Applications** (such as Biblio `tests/`, `make test`) -- only the
  scenarios specific to the application: its specifications, menus, the
  forms and texts of its own modules.  They run against a copy of the
  production database, so they must not depend on its particular contents
  and must clean up after themselves.

**Browser tests**

- The behavior of JavaScript and the accessibility as presented to assistive
  technologies (focus, keyboard control, ARIA attributes set by the scripts)
  are tested in a headless browser through Playwright.  LCG provides the
  pytest plugin `lcg.testing` (enabled by `pytest_plugins = ['lcg.testing']`
  in `conftest.py`) with the fixture `load_content`, which loads an exported
  LCG content into the browser and fails the test on JavaScript errors.
- Browser tests are marked by `pytest.mark.browser`.  They are skipped when
  Playwright or the browser are not installed:

      pip install -e . --group browser
      playwright install chromium webkit

- CI runs them in a separate job with `PYTEST_REQUIRE_BROWSER` set, which
  turns the skipping into an error, and in both Chromium and WebKit (the
  engine of Safari): `pytest -m browser --browser chromium --browser webkit`.
- Prefer the server side test (the exported HTML) when it is sufficient.
  Use a browser test only for what the scripts do.
- Keyboard focus moved by the scripts may be delayed (`lcg.KeyHandler`
  moves it asynchronously), so wait for it by
  `playwright.sync_api.expect(...).to_be_focused()` after each key press
  instead of pressing several keys at once.
- Don't rely on Tab moving to links: WebKit on macOS skips them as Safari
  does by default.

**What can't be tested automatically**

- What a screen reader actually announces (such as VoiceOver in Safari
  ignoring a live region during page load) is verified manually.  The
  automated tests check everything the announcement depends on (focus, ARIA
  attributes and relations), the manual test is described step by step
  together with the fix (in the issue or in a manual test page, such as
  `javascript/test/landing.html` in LCG).
