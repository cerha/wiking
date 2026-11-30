# Changelog

All notable user visible changes to Wiking.  The entries are brief, see the
documentation of the linked code for details.  The rules for maintaining this
file are described in [doc/standards/changelog.md](doc/standards/changelog.md).

## 2.5.1 (2026-11-30)

### User interface
- Fixed the export of table data (such as the list of users), which failed
  under WSGI servers checking the response data (such as gunicorn).

### Wiking CMS
- Fixed login with the passwords stored by Wiking under Python 2.  Under
  Python 3, most of them were refused as wrong.  New passwords are stored in
  the format of Python 2 again and the passwords stored by the previous
  versions under Python 3 are still accepted and converted on the next login.
- The passwords stored in the outdated formats (plain text, unsalted MD5) are
  converted to PBKDF2 on the next successful login.

## 2.5.0 (2026-11-26)

### User interface
- Fixed the background of documents displayed in an iframe (the frame
  layout), which had the color of the area around the page.
- Fixed validation of dates and numbers in forms when none of the languages
  preferred by the user is supported by the application.  The values were
  validated in a different format than they were displayed in.
- An action working with a record requested without referring to an existing
  record (such as `?action=view` without the key) results in "Item Not Found"
  (404) instead of an internal server error.  The page title of error pages
  names the error instead of the menu item of the requested URI.
- The forgotten password form submitted empty reports an error instead of
  just being displayed again.

#### Accessibility
- Ctrl+Shift+M moves the focus to the current item of the main menu, opening
  the menu (narrow screen) or the dropdown of the section (wide screen) and
  expanding the path to the item.  The focus went to the submenu, which is
  hidden from screen readers, or nowhere (LCG).  Escape in the main menu
  collapses the open dropdown or closes the menu (narrow screen).
- The messages (errors, warnings, confirmations) are announced together with
  the element focused on page load (the main heading, the field with
  `autofocus` or the form control which reloaded the page), errors first, so
  VoiceOver in Safari announces them also without reading the page
  automatically.  They no longer have the roles `alert` and `status`, which
  some screen readers announce on page load on their own (LCG).
- Escape in the main menu on a narrow screen closes the menu and returns the
  focus to the menu button, which opened it (it went to the main heading).
- The field of the forgotten password form is focused and marked as invalid
  when the submitted query is empty or doesn't match any account, so that
  screen readers announce it together with the error message.

### Wiking CMS
- The report of a bulk e-mail sent to its sender lists the recipients whose
  e-mail couldn't be sent, together with the error.  The failures were not
  detected.

### Development
- **Incompatible:** The bulk e-mails of Wiking CMS are sent by the command
  `bulkmailer` installed together with the package
  ([`wiking.cms.bulkmailer`](wiking/cms/bulkmailer.py)) instead of the script
  `bin/bulkmailer`, so the cron jobs running the script must be updated.  The
  new option `--config` gives the configuration file of the site, which
  determines how the e-mails are sent (`smtp_*`).  See "Sending bulk
  e-mails" in the deployment documentation.
- Requires LCG 0.9.5 (`lcg.landing`) and Pytis 1.4.0 (`WebContent.inline()`).
- **Incompatible:** The configuration option `modules` is renamed to
  `search_modules` (the old name still works, but it is deprecated).  The
  order of the packages no longer decides which module is used under a name.
  A module replacing a module of Wiking CMS (or of another package), including
  `Application`, must be declared by the new decorator
  [`wiking.overrides`](wiking/util.py), otherwise the two modules of the same
  name are reported as a conflict.  See the new chapter "Module Names" of the
  developer documentation.
- Modules are named according to their location within the packages of
  `search_modules`, so the classes available only in a module of the package
  are available as well, such as `billing.Invoices`.  The name is the identity
  of the module ([`Module.name()`](wiking/modules.py)) and the full Python name
  of the class (such as `wiking.cms.Users`) leads to the same module, including
  its replacement ([`WikingResolver`](wiking/util.py)).
- Pytis specifications in the packages of `search_modules` are published as
  Wiking modules automatically, so the specifications of wx applications work
  on the web without changes ([`DefaultModule`](wiking/db.py)).
- **Incompatible:** The methods of [`WikingResolver`](wiking/util.py) are
  renamed: `wiking_module()` to `module()` (without constructor arguments),
  `wiking_module_cls()` to `module_class()` and `available_modules()` to
  `modules()`.  The new method `name()` returns the name of the module given
  by any reference.
- **Incompatible:** `wiking.module('wiking.cms.Users')` leads to the
  replacement of `Users` defined by the application.  Use the new module
  [`CMSUsers`](wiking/cms/users.py) to work with the global users table of
  Wiking CMS.
- **Incompatible:** The `table` of specifications of Wiking modules is no
  longer derived from the module name, it must be defined explicitly
  ([`Specification`](wiking/util.py)).
- Bindings with generated content (`content` of `Binding` in Pytis), such as
  a document preview, are displayed in the tabs below the record as a
  separate document in an iframe or directly within the page (`inline` of
  `WebContent` in Pytis) ([`PytisModule`](wiking/db.py)).
- Fields with nested rows (`nested_rows` in Pytis) are saved together with the
  record within the same transaction on insert and update
  ([`PytisModule`](wiking/db.py)).
- Fixed saving records in applications which use neither Wiking CMS nor
  caching modules and thus don't have the table `cached_tables` in their
  database ([`CachedTables`](wiking/db.py)).
- The database specifications of cached tables in `wiking.dbdefs` are named
  in snake case after their database objects (`cached_tables`,
  `f_update_cached_tables` etc.), as all the other specifications.
- All Wiking CMS specifications define `table` by the database specification
  in [`wiking.dbdefs`](wiking/dbdefs) instead of a table name, so their fields
  are initialized from it.  Specifications derived from them in applications
  customize the inherited fields by `_customize_fields()` instead of
  `_inherited_fields()` and specify the type of their virtual fields.
- All Wiking CMS specifications customize the fields of their database
  specification by `_customize_fields()` instead of defining `fields`, so the
  specifications derived from them in applications must call the inherited
  `_customize_fields()` when they override it.
- Fixed resolving Pytis specifications of Wiking modules which don't define
  any, such as `Application` asked for by `pytis.util.lcg_node()`
  ([`WikingResolver`](wiking/util.py)).

## 2.4.5 (2026-11-05)

### User interface
- Horizontally scrollable content which doesn't fit into the available width
  (tables, preformatted text) fades out at the edges behind which it
  continues, so that the hidden part is noticeable also when the scrollbar is
  not displayed until scrolling (macOS)
  ([#523](https://itsng.oui.technology/its/issues/523)).
- The default theme color for highlighting (used for the found record) is a
  pastel green instead of pink, which is better distinguishable from the
  table headings and fits the usual warm and cool color themes
  ([`Theme`](wiking/util.py)).
- Preformatted text inserted into the page content as plain HTML (not
  through LCG formatting) also scrolls horizontally.
- The dropdown of the main menu is never narrower than its item and the
  expanded item casts a shadow together with the dropdown, so that they
  appear as one continuous shape.
- The arrow of the main menu item doesn't move up when its dropdown expands.
- Times displayed on the first page of a visit, when the user's time zone is
  not known yet, are followed by the name of the default time zone used
  instead (LCG) ([#525](https://itsng.oui.technology/its/issues/525)).
- Fixed the decryption password dialog, which failed to display.

#### Accessibility
- The found record receives the keyboard focus also after returning to the
  list by "Back to list" or after inserting or updating the record, so that
  the user continues from there (Pytis).
- The focus indication of the found record in tables is no longer clipped on
  the left and right side and it appears only after the user starts
  navigating by keyboard, as the record is highlighted anyway (Pytis).
- The confirmation button of the record deletion confirmation receives the
  focus and screen readers read the prompt together with the button (Pytis)
  ([#524](https://itsng.oui.technology/its/issues/524)).
- The element focused on page load by the `autofocus` attribute, such as the
  login name field of the login dialog, is focused once more after the page
  is loaded, so that VoiceOver in Safari announces it instead of starting at
  the beginning of the page.

### Development
- Requires LCG 0.9.3 and Pytis 1.3.3.
- New predefined time zone [`TZInfo.CET`](wiking/util.py) (Central European
  Time) for the configuration option `default_timezone`, named by translated
  abbreviations, such as "SEČ" and "SELČ" in Czech.  Other time zones may be
  named by the new arguments of `TZInfo`.
- [`Request.timezone()`](wiking/request.py) returns None when the user's
  time zone is not known instead of the configured default time zone.
- **Incompatible:** Removed the unused class `wiking.ConfirmationDialog`.
  Use [`pytis.web.ConfirmationDialog`](https://github.com/cerha/pytis)
  instead.
- The tracebacks displayed in the debug mode (on the error page or in place of
  CMS content which failed to process) scroll horizontally instead of
  overflowing the page layout.
- Fixed [`TZInfo.tzname()`](wiking/util.py), which failed.  It now returns
  names such as "UTC+2" or "UTC-4".

## 2.4.4 (2026-11-04)

### User interface
- Reloading the page after entering a decryption password doesn't send the
  password again.
- Reloading the page after requesting a forgotten password reset doesn't send
  another e-mail, which invalidated the security code sent before.
- Reloading the page after logging out doesn't repeat the logout.
- Reloading the page after logging in doesn't send the login form again.  A
  form submitted when the session expired is still processed after logging in.

### Development
- **Incompatible:** Removed the unused module `wiking.Search`.  Applications
  using it must implement their own search.

## 2.4.3 (2026-11-04)

### User interface
- The forgotten password form is prefilled with the login name entered in the
  login form before following the link "Restore forgotten password".
- The title of the forgotten password form "Restore Forgotten Password"
  matches the link which leads to it.
- Password managers recognize the account in the password change and
  forgotten password forms, so they save the new password correctly.  They
  also recognize the new and the current password fields (Pytis).  The login
  name field of the password reset request form may be filled by the browser.
- Browsers may fill the personal data of the user in the registration form and
  in the form for editing their own account, but not in the forms for
  managing other users' accounts.  Encryption key passwords are not confused
  with login passwords by password managers.
- Right click invoking a popup menu (such as the menu of actions of a table
  row) no longer displays also the browser's own context menu (LCG).
- A popup menu invoked by mouse doesn't indicate the keyboard focus of its
  first item until the user starts using the keyboard (LCG).
- Fixed an internal error on login to an account whose stored password has an
  unknown format.  The login is refused as with a wrong password and the
  format is logged ([`UniversalPasswordStorage`](wiking/util.py)).
- Fixed the style of text fields narrower than 80 characters in edit forms,
  which was not consistent with wider text fields (Pytis).

#### Accessibility
- Non-editable form fields can be focused and read by screen readers (Pytis).
- The menu of actions of a list layout item is placed beside the item heading
  rather than inside it, so that screen readers don't read it as a part of the
  heading (Pytis).
- The main menu button on narrow screens has an accessible name and can be
  operated by the keyboard.

### Wiking CMS
- Fixed users of a group contained in several other groups missing in the
  members of the group (such as the recipients of notifications).

### Development
- Requires LCG 0.9.2 and Pytis 1.3.2.

## 2.4.2 (2026-11-04)

### User interface
- The found record (such as after an index search) is highlighted by a
  translucent tint of the theme's highlight color in both the table and list
  layout instead of a thin outline of the table row
  ([#521](https://itsng.oui.technology/its/issues/521)).
- Fixed non-ASCII characters in values stored in cookies, such as the
  remembered search string of a browse form, which were garbled when read
  back in the next request (particularly in Safari).  The cookie values are
  now URL encoded by [`Request.set_cookie()`](wiking/request.py).

#### Accessibility
- The focus stays on the browse form control which reloaded the page (such as
  the search field, the sorting, the number of records per page, the page
  selection or the Previous/Next buttons) instead of returning to the start
  of the page.  The page is not scrolled and the focus is indicated only after
  the user starts navigating by keyboard (Pytis)
  ([#520](https://itsng.oui.technology/its/issues/520)).
- The Tab key leaves the alphabetical index of a browse form instead of
  passing through all its letters, which are traversed by the arrow keys
  (LCG) ([#520](https://itsng.oui.technology/its/issues/520)).
- The panel controls (the RSS channel link and the CMS panel action menu) are
  no longer a part of the panel heading, so screen readers announce just the
  panel title as the heading
  ([#522](https://itsng.oui.technology/its/issues/522)).
- The highlight of the found record no longer hides the focus indication of
  the row focused after an index search
  ([#521](https://itsng.oui.technology/its/issues/521)).
- VoiceOver in Safari starts reading the page at the main heading instead of
  the beginning of the page.  The heading is announced as a heading and the
  page title is not repeated by the name of the main content landmark.
- The summary of validation errors above forms is announced by screen
  readers (Pytis) ([#475](https://itsng.oui.technology/its/issues/475)).
- The results of searching, filtering and paging in browse forms, such as
  the number of found records, are announced by screen readers (Pytis).

### Development
- Requires LCG 0.9.1 and Pytis 1.3.1.
- New dependencies `standard-cgi` and `standard-cgitb` on Python 3.13 and
  newer, where the modules `cgi` and `cgitb` are no longer a part of the
  standard library.

## 2.4.1 (2026-10-21)

### Wiking CMS
- The downloads of page attachments and publication exports are accelerated
  by X-Accel too.  The directories enabled for X-Accel are given by the new
  method [`Application.xaccel_paths()`](wiking/application.py), which the CMS
  extends by its storage directory.

### Development
- The documented Caddy snippet logs the errors of accelerated downloads and
  is imported at the top level of the site.

## 2.4.0 (2026-10-21)

### User interface
- The page is laid out by CSS grid.  Wide content (such as tables or images)
  no longer pushes the panels out of the page or stretches the page on narrow
  screens, the content adapts to the available width in all layout variants
  ([#476](https://itsng.oui.technology/its/issues/476)).
- Wide tables and preformatted text scroll horizontally, images and other
  media are shrunk to the width of the page content.  Browse form tables
  scroll instead of being stacked, the stacked layout is only used where the
  page doesn't have its full width.
- Form controls don't overflow the available width on narrow screens
  ([#476](https://itsng.oui.technology/its/issues/476)).
- The list filters and paging of browse forms are selected by dropdowns
  styled by the color theme, the paging buttons hide their labels on narrow
  screens ([#493](https://itsng.oui.technology/its/issues/493)).
- The generic LCG icons are used instead of the Wiking icon set
  ([#493](https://itsng.oui.technology/its/issues/493)).
- The index search dropdown follows the color theme
  ([#487](https://itsng.oui.technology/its/issues/487)).
- Fixed translations of the texts displayed by JavaScript.
- Fixed RSS feeds.
- Fixed the export of table data and the maintenance mode page.
- Fixed links to URIs with non-ASCII characters in the path, such as file
  names with diacritics.
- Fixed redirection after a form submission when the record key contains
  characters which need encoding (such as user accounts identified by
  e-mail).
- Fixed record deletion in modules which link their records elsewhere
  ([#473](https://itsng.oui.technology/its/issues/473)).

#### Accessibility
- Request messages (such as "Record saved") are announced by screen readers,
  errors as alerts, other messages as status messages
  ([#475](https://itsng.oui.technology/its/issues/475),
  [#489](https://itsng.oui.technology/its/issues/489)).
- The page content reflows on narrow screens (and when zoomed in) without
  scrolling the whole page horizontally
  ([#476](https://itsng.oui.technology/its/issues/476)).
- The login control button keeps the user name in its accessible name on
  narrow screens ([#483](https://itsng.oui.technology/its/issues/483)).
- Fixed the label of the RSS channel link of panels, which contained an
  unsubstituted placeholder
  ([#477](https://itsng.oui.technology/its/issues/477)).

### Wiking CMS
- `$year` in the page footer text is replaced by the current year
  ([#492](https://itsng.oui.technology/its/issues/492)).
- Translating a page from another language is enabled again and the form is
  prefilled with the content in the source language.
- Fixed newly created pages remaining invisible to users who can not see
  unpublished pages until the page was updated.  The database migration
  fixes the existing pages.
- Fixed the newsletter unsubscription link
  ([#472](https://itsng.oui.technology/its/issues/472)).
- Fixed highlighting the activated color theme.
- Database migration `migrate.83.sql`.

### Development
- New configuration options [`smtp_login`](wiking/configuration.py),
  `smtp_password` and `smtp_tls` for sending mail through an authenticated
  SMTP server (smarthost).
- Sent e-mails have a `Message-ID` header and use quoted printable encoding.
  Bug reports are no longer classified as spam.
- X-Accel downloads are enabled by the request header `X-Sendfile-Type:
  X-Accel-Redirect` set by the reverse proxy and apply to all files within
  `resource_path` and `xaccel_paths`, so the proxy configuration is the same
  for all applications (documented for Caddy and NGINX).
- **Incompatible:** The option [`xaccel_paths`](wiking/configuration.py) is a
  plain sequence of directories now.  The option `xsendfile_paths` was
  removed (use X-Accel).
- **Incompatible:** The option `immediate_filters` was removed (filters are
  selected by links in Pytis forms now).
- **Incompatible:** Dates in API responses are returned in ISO 8601 format
  regardless of the request locale, null values as `null` rather than an
  empty string.  List responses report the `total` number of matching rows.
- New method [`PytisModule._dbfunction()`](wiking/db.py) calling DB functions
  through their database specifications.  `_call_db_function()`,
  `_call_rows_db_function()` and `_DB_FUNCTIONS` are deprecated.
- New [`Request.vars`](wiking/request.py) namespace for data passed between
  parts of the application and `Request.pop_param()`.  `Request.set_param()`
  is deprecated.
- New argument `prefill` of [`PytisModule.action_update()`](wiking/db.py).
- New method [`Application.init_request()`](wiking/application.py) called for
  every request before its processing.
- Data rows are read through the Pytis `rows()` iterator.  Fixed `_rows()`
  without a limit hanging the server.
- The modules [`wiking.test`](wiking/test.py) and
  [`wiking.cms.test`](wiking/cms/test.py) can be used by applications to write
  their tests under pytest (install the `test` extra).
- Directory traversal attempts are answered by 403 Forbidden instead of an
  Internal Server Error.
- Non-ASCII characters in the request path are decoded as UTF-8.
- The request port is taken from the `Host` header, so redirects behind a
  reverse proxy don't point to the backend port.
- Wiking depends only on the PDF export support of LCG (`lcg-framework[pdf]`).

## 2.3.3 (2026-07-29)

Packaging and release tooling only, no user visible changes.

## 2.3.2 (2026-07-29)

### User interface
- Fixed an Internal Server Error after every successful insertion or update
  on platforms with strict cookie value checks (such as Debian's Python 3.11).
- Fixed an Internal Server Error in forms based on
  [`InputForm`](wiking/util.py).
- Updated user documentation of RSS feeds and accessibility (English) and
  the Polish versions of the user documentation.

#### Accessibility
- The keyboard focus is indicated consistently on all focusable elements by
  an outline, which is preserved also in the forced colors mode (Windows High
  Contrast).
- The focus is moved to the main heading on page load again, so screen reader
  users start at the page content.  It stays where it is when the URI points
  to an anchor or the browser restores the scroll position.  The focus is
  only indicated once the user starts navigating by keyboard.
- Fixed the main menu not reachable by keyboard.
- Fixed leaving the main menu by Escape, which moves the focus to the main
  heading again.

### Development
- **Incompatible:** The options `resource_path`, `translation_path` and
  `doc_dirs` are derived from the option `modules`.  Application specific
  directories may be added by the new options
  [`extra_resource_path`](wiking/configuration.py), `extra_translation_path`
  and `extra_doc_dirs`.  The runtime data of each component live in its
  `assets` directory and the documentation is included in the wheel.
- The DB migration command is named `cms-migrate`.
- The deployment documentation describes the wheel based installation served
  by Gunicorn under systemd behind Caddy or NGINX.  The uWSGI setup is
  described as legacy.
- Fixed `Configuration.options()` outside a running application and the API
  documentation generator on Python 3.11+.

## 2.3.1 (2026-07-25)

### Development
- The `wiking.*` request options are read from the process environment when
  not present in the WSGI environment (needed for Gunicorn).
- The DB migration script is installed as a console command (`migrate`),
  the migration scripts are bundled with the package.

## 2.3.0 (2026-07-24)

### Wiking CMS
- New user account state "Rejected" for rejected registration requests,
  new user management action "Reject" and profile "Rejected registration
  requests".  Disabled and rejected accounts are struck through in the list.

### Development
- JavaScript rewritten to ES6 and jQuery, minified on build, with
  translations through LCG.
- Request bodies other than forms (such as `application/json`) are left
  unparsed for the application.
- Database specifications migrated to SQLAlchemy 2.0, the DB migration
  scripts moved to the package.
- Fixed [`WsgiRequest.server_hostname()`](wiking/wsgi_interface.py) for a
  `Host` header with a port.

## 2.2.1 (2025-10-02)

The first release since 2.1.0, covering the port to Python 3 and the
transition to a standard Python package.

### User interface
- Redesigned page layout and default styles: the main menu with dropdown
  submenus becomes a foldable menu behind a menu button on narrow screens,
  the maximized mode control moved to the top bar, relative font sizes with
  larger default text and spacing, the footer spans the whole page width.
- The current top level menu item is expandable on wide screens as well and
  the narrow screen menu button is placed inside the menu.
- Images and embedded videos are responsive, embedded videos are centered.
- Restyled form controls, login form and discussions, new icons for the copy,
  mail and disable actions.
- Default maximal page width narrowed to 1024px, improved default color
  theme.
- Privacy policy link in the page footer (`/privacy-policy`).
- Users are warned about their password expiration in the login control and
  redirected to the password change form when the password expired.
- The Internal Server Error page no longer displays the error details.
- The found record is highlighted by an outline.
- Fixed downloads of files with non-ASCII names.

#### Accessibility
- Keyboard navigation of the main menu dropdowns, the narrow screen menu
  button is keyboard accessible and moves the focus into the menu, improved
  menu presentation in VoiceOver.
- The submenu, which duplicates the main menu dropdown, is hidden from screen
  readers.
- Visible focus indication of focusable elements.
- Updated accessibility statement.

### Wiking CMS
- Optional fields of the registration form are configurable by the option
  [`registration_fields`](wiking/cms/configuration.py), only mandatory fields
  are displayed by default.  The note is only editable on registration and
  hidden when empty.
- Personal data management notice in the registration form (customizable
  system text).
- Session history no longer stores the IP address and User-Agent of logged
  users (GDPR), failed login attempts are recorded in a separate history.
  The session uses a single anonymous cookie.  The session history links to
  the users.
- Registration and its approval don't leak personal data, the responses
  after registration and registration code confirmation are improved.
- Dropped the password autogeneration feature.
- The administrator may create user accounts even when sending mail fails.
- CSV export of users is allowed by default, exported values are localized.
- Page attachments are not "listed" by default.  Images are resized to
  1024x1024 by default and their original and resized sizes are stored (run
  `bin/update-thumbnails.py` after upgrade).  New script
  `bin/cleanup-attachments.py`.
- Compact form of configuration options in the management interface.
- Content fields of panel items are formatted, the link to the content
  formatting manual is configurable (`formatting_manual_uri`).
- "Powered by Wiking" removed from the bottom bar.
- Fixed panel management, saving attachments, the configuration module and
  the password reminder.
- Database migrations `upgrade.79.sql` to `upgrade.82.sql`, all timestamp
  columns are with time zone.

### Development
- **Incompatible:** Python 3 only.  Applications running on Python 2 must
  stay with 2.1.0.
- Packaged by Flit with the package `wiking` in the root of the repository
  (`cms` extra for Wiking CMS), dependencies declared in `pyproject.toml`.
- Deployment through uWSGI and NGINX recommended and documented.
- Multiple applications may run on one server under different root paths
  ([`Request.root()`](wiking/request.py)).
- New configuration option [`show_submenu`](wiking/configuration.py).
  `allow_smtp_email_validation` is off by default.
- **Incompatible:** The option `connections` renamed to `dbconnections`.
- Global database encryption keyed by `dbpass`.
- [`Request.set_cookie()`](wiking/request.py) supports `domain` and
  `samesite`.  Blank request parameter values are preserved.
- File fields are downloadable by default (the application only authorizes
  the `download` action), response data may be displayed inline.
- Support for inline editable Pytis forms, deletion confirmed by Pytis
  `DeletionForm`.
- New constants `_BROWSE_FORM_CLASS` and `_BROWSE_FORM_SHOW_SUMMARY` of
  [`PytisModule`](wiking/db.py), new method
  [`WikingDefaultDataClass.insert_many()`](wiking/util.py)
  ([#10221](https://its.oui.technology/its/issues/10221)), new function
  [`wiking.breakpoint()`](wiking/util.py).
- The API supports the `view` action and serializes decimal values.
- Bug reports omit personal data and passwords and share a reference ID with
  the error log entry.  The error log includes the HTTP method.
- CSRF protection accepts any host name of the server, not only
  `server_hostname`, and ignores the URI path.
- HTTP `OPTIONS` requests and requests without the `User-Agent` header are
  handled.
- **Incompatible:** `get_rows()` returns at most `limit` rows (it returned
  one more).
- **Incompatible:** Removed `wiking.make_uri()`, `wiking.util.dbfunction()`,
  `wiking.HtmlRenderer` (use `lcg.HtmlContent`), `wiking.FieldSet`,
  `Module._module()`, the `enabled` attribute of `wiking.Binding`, legacy
  filter sets, `CalendarView`, the role `OWNER`, the constants `_LAYOUT`
  and `_STYLESHEETS`, the support of mod_python and of `RIGHTS_*`
  specifications outside `CMSModule`.

## 2.1.0 (2016-10-07)

### User interface
- Improved contrast and readability of the default styles.
- Worked around an iOS 10 issue preventing media playback when
  authentication is required.
- Rewritten user documentation of the navigation.
- Fixed popup menus on touch devices.
- Fixed the response after login to a blocked account or an account with
  unfinished registration.
- Fixed the Cancel button of update forms in special situations.

#### Accessibility
- Shortened and updated accessibility statement.
- The password field of the login dialog has a label.
- Fixed several formal accessibility violations spotted by the aXe tool,
  such as misspelled `aria-labelledby` and `aria-selected` on main menu
  links.

### Wiking CMS
- Site map added to all CMS based sites.
- User and role management through popup menus, improved membership
  management.
- Improved system texts management, the login dialog content is
  customizable through system texts.
- Minor improvements of the page listing.
- Fixed the structured text manual link.
- Fixed the login history to include all invalid login attempts.
- Fixed a traceback on login name change.

### Development
- New configuration options `show_login_control` and
  `always_show_admin_control`.
- The default viewport setting supports responsive design.
- Filters of Pytis forms converted to profiles.
- Formatted messages in `req.message()`, any result may be returned through
  `wiking.Abort`.
- The REST API supports sorting and overriding the maximal and default limit
  in lists.
- The title column is used for the document title.
- Fixed CSRF protection on non-default ports.
- Fixed ASYNC request handling in side forms.

## 2.0.0 (2016-04-12)

A major release after four years of development (the unreleased version
1.4.0 is included).

### User interface
- Responsive layout usable on phones and tablets: the submenu turns into a
  dropdown menu, panels move below the content on narrow screens, the login
  and language selection controls moved to the top bar.
- Page content maximization (the menu and panels are hidden).
- Redesigned icon theme with icons on form buttons and in menus, icon
  sprites.
- Popup menus of actions (login control, panels, user actions).
- Faster page load: client side caching of resources, merged style sheets,
  HTML 5 export.
- Smooth scrolling of in-page links.
- Distinguished info and success messages.
- Facebook Open Graph support.

#### Accessibility
- ARIA landmarks defined by the exporter, the main content labeled by the
  main heading, panels marked as complementary.
- Improved screen reader presentation of the main and local navigation menu
  and top bar controls (VoiceOver, NVDA).
- Keyboard navigation and basic ARIA support of dropdown menus.
- Ctrl-Shift-Up jumps to the top bar controls.

### Wiking CMS
- Content managed directly on the pages instead of the management interface
  (WMI), with preview and production mode.
- Publications (e-books) managed as pages, exportable to EPUB 3 (with
  metadata, cover image and watermarking), PDF and Braille, with stored
  export versions and per publication access rights.
- WYSIWYG editor (CKEditor) of page texts supporting interactive exercises,
  MathML, figures and an attachment browser.
- Page excerpts, delayed publication of content changes, access rights
  inherited from parent pages.
- New modules Newsletters and Contact form, news archive and expiration.
- Bulk upload of attachments from a ZIP archive, attachment thumbnails in
  lists.
- Passwords hashed by salted PBKDF2 instead of MD5 by default, configurable
  password strength, secure token based password reset.
- Persistent sessions, filters of the session log.
- Robots.txt with Crawl-delay.
- Fixed the maintenance mode.

### Development
- REST API support for modules based on `PytisModule`.
- Cross request caching by `CachingPytisModule`.
- Asynchronous loading of forms and 1:1 bindings.
- Other authentication schemes may be added through `AuthenticationProvider`
  and other password storage schemes through `PasswordStorage`.
- Application specific configuration options defined by
  `ApplicationConfiguration`, Wiking CMS options moved to `wiking.cms.cfg`.
- Database specifications rewritten from SQL to gsql, automatic database
  version handling in `upgrade-db.py`.
- Accelerated file downloads through X-Sendfile and X-Accel, byte range
  requests in `serve_file()`.
- Automated testing of Wiking applications, Travis CI.
- Deployment through nginx and uWSGI documented.
- Improved protection against XSS and CSRF attacks.
- **Incompatible:** The module `Stylesheets` replaced by `Resources`, the
  configuration option `scripts` renamed to `extra_scripts`, Pytis filter
  fields and `PytisModule._filters()` dropped.

## 1.3.2 (2012-03-30)

### Wiking CMS
- The history of page text changes is recorded and visible in WMI.

## 1.3.1 (2012-03-28)

### Wiking CMS
- Hints about role containment displayed directly above side form contents.
- More informative label of the pending spool mail state.
- Bulk mails may have the same subject twice.
- New script for incremental upgrades of the database `bin/upgrade-db.py`.
- Fixed the bulkmailer script, `upgrade.30.sql` for some corner cases (no
  attachments) and time zone conversion of the last password change time.

### Development
- New class `wiking.Response` representing HTTP responses returned by the
  application code.
- **Incompatible:** `Application.handle()`, `RequestHandler.handle()` and
  `ActionHandler.action_*()` must always return a `wiking.Document` or
  `wiking.Response` instance.  `Request.send_file()`,
  `Request.send_response()` and `Request.start_response()` must not be used
  by the application code, `Request.write()` was removed.
- **Incompatible:** `Request.server_file()` replaced by the function
  `wiking.serve_file()`.
- New method `PytisModule._records()` iterating over DB records.
- **Incompatible:** `PytisModule._try_ajax_handler()` replaced by
  `_is_ajax_request()` and `_handle_ajax_request()`.
- **Incompatible:** `PytisModule._condition()` has no keyword arguments,
  `PytisModule._rows()` always adds `self._condition(req)` and the language
  condition when `_LIST_BY_LANGUAGE` is true.
- **Incompatible:** Removed the deprecated `Request` methods
  `send_http_header()`, `done()`, `result()` and `uri_prefix()`, the methods
  `Roles.check()`, `PytisModule.record()`, `PytisModule.Record.module()` and
  `PytisModule.Record.user_roles()`.
- Fixed line height of a show form embedded in an edit form.

## 1.3.0 (2012-03-20)

### User interface
- HTML 4.0 Strict by default.
- Pytis bindings (side forms) displayed as a notebook widget with a keyboard
  shortcut to move to it.
- Automatic time zone conversions of displayed content.
- Fixed the calendar display in certain situations.

#### Accessibility
- Improved ARIA support of the tree menu and main menu notebook.

### Wiking CMS
- Advanced management of user roles, user account states managed separately
  from roles, read/write access to pages granted through roles.
- Panels may have explicit identifiers to simplify styling.
- Style sheet scope may be restricted to WMI or to pages outside WMI.
- Foldable hierarchical menu may be set for any page.
- Image galleries with automatic thumbnails and a JavaScript viewer.
- Menu visibility of pages may follow access rights.
- Multiple sites may be hosted within a single database (sharing all user
  accounts).
- Support for application specific user data and encrypted database columns
  (for extensions and applications), management of encryption keys and their
  users.
- Codebook of countries.
- Tree menu of all pages in WMI.
- Preview of color themes in the listing.

### Development
- Support for the WSGI server interface, Request API separated from the
  server interface.  Python 2.6 support.
- HTML formatting allowed in RSS channel content.
- New configuration options for the SMTP port and disabling HTTP
  authentication.
- All `PytisModule` actions support Post/Redirect/Get.
- New function `wiking.module()` as the only means to retrieve module
  instances.
- New methods `PytisModule._view_form_content()`, `_binding_enabled()`,
  `_insert_enabled()`, `_hidden_fields()`, `Request.localizer()` and
  `Request.localize()`.
- Row level action buttons (off by default), action menus rendered by Pytis
  forms.
- Human readable sender names in `wiking.send_mail()`, gender recognized by
  `wiking.User`, redefinable preferred languages logic.
- Applications may use their own users tables, PDF output of documents by
  `pdf_document()`.
- **Incompatible:** `wiking.Action` removed (use
  `pytis.presentation.Action`), `PytisModule._ACTIONS` deprecated.
- **Incompatible:** The `Done` exception is not supported (return `None`).
  Deprecated `Request` methods `send_http_header()`, `done()`, `result()`,
  `uri_prefix()` and `application()`.
- **Incompatible:** Python `datetime` used instead of `mx.DateTime`, httplib
  constants for HTTP status codes, codebase converted to UTF-8.
- **Incompatible:** Changed arguments of `PytisModule.action_insert()` and
  `Application._auth_hook()`, request passed to `visible` and `enabled`
  functions of actions in GLOBAL context.
- Fixed closing of selects, quoting URIs in request messages stored on
  redirection, `IOError` during `FieldStorage` and quoting the file name in
  the `Content-Disposition` header.
- Requires LCG 0.6.0 and Pytis 1.2.0.

## 1.2.0 (2011-01-17)

### User interface
- Default icon set for browse form navigation buttons, CMS page management
  actions, login/logout control and RSS feed links.
- Simplified default page footer (browser support and standards compliance
  statements removed).

### Wiking CMS
- Panel titles are mandatory.
- Application roles are clickable when referred within a Wiking CMS based
  application.
- **Incompatible:** The module `ConfirmActiveUsersCb` was removed (use a
  validity condition).

### Development
- Styling of the login panel by the current login status, equal division of
  space between the top menu items, page styling by page hierarchy (CSS
  selectors may refer to parent page identifiers) and action specific icons
  of action buttons.
- Experimental support for Pytis Array fields with automatic linking table
  updates (`PytisModule._ARRAY_FIELDS`).
- Editable filter fields (`PytisModule._filter_fields`).
- Requires LCG 0.5.1 and Pytis 1.1.1.

## 1.1.0 (2010-11-22)

### User interface
- Interactive messages displayed also after request redirection.
- HTTP redirect after insert/update/delete operations (Post/Redirect/Get).

### Wiking CMS
- Dynamic user group management (new roles model), account states managed
  separately from user privileges (groups), page access controlled through
  user groups.
- Customizable texts of the registration process.
- User organizations removed.
- New configuration option for automatic approval of new users.
- Optional confirmation checkbox in the registration form with a site
  specific description.
- Improved terminology, consistency and descriptions of the user interface.

### Development
- Table data retrieval in JSON format (sent in the response body, not in the
  `X-Json` header), CSV export of Pytis modules, printable form fields.
- New configuration option `immediate_filters`.
- HTTP Basic authentication, `Last-Modified`/`If-Modified-Since` headers
  when serving files.
- New configuration option `debug` (tracebacks displayed in the browser) and
  `site_title` settable in the configuration file.
- Transactions supported by all relevant `PytisModule` methods, table
  function arguments in Pytis forms, dynamic redefinition of form submit
  buttons, binding descriptions displayed.
- Module authorization may be overridden by `authorized()`, subpath handled
  by `_handle_subpath()`, special exceptions for HTTP redirection and
  finished request processing, `wiking.Document` cloning.
- **Incompatible:** Request passed to `_insert_msg()`, `_update_msg()` and
  `_delete_msg()`, `Request.prefered_language()` renamed to
  `preferred_language()`, changes in RSS request handling.
- `wiking.FieldSet` deprecated (use `pytis.presentation.FieldSet`).
- Requires LCG 0.5.0.

## 1.0.0 (2010-01-21)

### User interface
- Foldable tree menu with an "Expand all" button.
- Built-in Flash player for direct playback of MP3 audio and FLV video.

#### Accessibility
- Redesigned ARIA support and JavaScript navigation, keyboard navigation of
  the tree menu.

### Wiking CMS
- Video and audio attachments embedded into pages (with a media player
  installed).
- The registration code may be entered by hand.
- Account state information displayed after login to blocked accounts or
  accounts with unfinished registration.
- New forum-like module "Discussions".
- More intuitive WMI menu structure.

## 0.4.5 (2009-09-21)

### User interface
- Style sheets for different media types, basic printing style.
- Site icons (favicon).
- New translations (de, es, it, no, sk).

#### Accessibility
- ARIA landmarks and improved JavaScript page navigation.

### Wiking CMS
- Major improvements in user registration, account confirmation and user
  management.
- Session history and a view of successful and unsuccessful login attempts.
- Bulk mailing to all registered users or certain user roles.
- Panels displayed in WMI in the same form as outside, the WMI link moved to
  the login panel, RSS links displayed within panels and announced in page
  meta tags.

### Development
- Online form updates through AJAX (computed fields, dynamic editability,
  runtime codebook filters, runtime validation).
- MD5 passwords (configuration option `password_storage`).
- Configurable default language, also by the server name.
- Application API covering common exporter customizations, major module API
  extensions and cleanup.

## 0.4.4 (2008-10-01)

### User interface
- Action buttons are real HTML buttons, not links.
- More specific labels of actions, such as "New attachment".

#### Accessibility
- Experimental ARIA support, JavaScript keyboard navigation of the page
  structure and automatic focus of the main content or form fields.

### Wiking CMS
- New pages created and published in one step.
- The page order number is generated automatically, menu visibility is
  controlled by the "Hidden" checkbox.
- Hierarchically sorted and indented parent page selection.
- Attachments may be moved between pages.
- Extension modules embedded into page text and managed within the page.
- E-mail notifications after registration and account approval, password
  reminder.
- Multiple simultaneous logins to one account.
- Major improvements in user and access rights management, authentication by
  user certificates.
- Panels managed in "Setup", color theme activated in "Look & Feel".
- Default values of configuration options displayed in WMI.

### Development
- Global and site specific configuration files.

## 0.4.3 (2007-09-17)

### Wiking CMS
- Content management controls outside the management interface.
- Unified management of the main menu and content hierarchy.
- Page owners with individual privileges.
- Browsing long lists.

### Development
- Wiking API separated from the CMS and documented.

## 0.4.2 (2007-04-10)

### Wiking CMS
- Built-in authentication, user registration and management, user roles and
  privileges.
- Page attachments.

## 0.4.1 (2006-11-13)

The first functional version of the new generation of Wiking CMS written in
Python, based on Pytis and LCG.
