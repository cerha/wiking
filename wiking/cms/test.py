# -*- coding: utf-8 -*-

# Copyright (C) 2026 Tomáš Cerha <cerha@truecode.cz>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""Tests of Wiking CMS and base classes for tests of applications based on it.

Wiking CMS is an application built on top of the Wiking framework, so unlike
the framework tests in 'wiking.test' (which these classes derive from), the
tests here need the application's database -- a PostgreSQL database containing
the Wiking CMS schema (see the 'db' target in the Makefile).  The database name
may be changed through the environment variable 'WIKING_TEST_DB'.

The class 'CMSTest' also serves as the base class of the tests of applications
built on top of Wiking CMS, as they share its database schema (and thus the
fixtures defined here).

"""

import itertools
import os
import pytest
import re
import subprocess
import urllib.parse

import psycopg2
import webtest

import wiking
import wiking.cms.bulkmailer
import wiking.test


class CMSTest(wiking.test.Test):
    """Base class of tests of Wiking CMS applications.

    Creates a temporary user of the roles given by 'ROLES' and removes it, with
    everything it created in the database, when done.  The tests thus neither
    depend on the contents of the database nor leave anything behind.

    Applications based on Wiking CMS may derive their tests from this class.
    They will typically define their own 'config_file' (the configuration of
    this class only enables the plain CMS), 'database', 'host' and 'ROLES'.

    """
    host = 'localhost'
    language = 'en'
    config_options = dict(search_modules=('wiking.cms',))

    database = os.environ.get('WIKING_TEST_DB', 'wiking-test')
    """Name of the tested application's database."""

    LOGIN = 'wiking-test@example.com'
    PASSWORD = 'W1king-t3st'
    ROLES = ()
    """Identifiers of the roles assigned to the test user (strings)."""

    @classmethod
    def _config_options(cls):
        return dict(super()._config_options(), dbname=cls.database)

    @pytest.fixture(scope='class', autouse=True)
    def test_user(self, request):
        """Create the user account of the tests and remove it when they are done."""
        cls = request.cls
        cls._connection = psycopg2.connect(database=cls.database)
        if not cls.query("select site from cms_config where site = %s", (cls.host,)):
            # The application renames the initial '*' configuration row to the
            # actual site name itself, but only on the first request, while the
            # pages created by the tests need the site to exist already.
            cls.query("update cms_config set site = %s where site = '*'", (cls.host,))
        cls.delete_user(cls.LOGIN)
        cls.uid = cls.create_user(cls.LOGIN, cls.PASSWORD)
        for role_id in cls.ROLES:
            cls.query("insert into role_members (role_id, uid) values (%s, %s)",
                         (role_id, cls.uid))
        yield cls.uid
        cls.delete_user(cls.LOGIN)
        cls._connection.close()

    _MAIL_URI_MATCHER = re.compile(r'https?://\S+')

    def _mail_uri(self, mail, index=0):
        """Return the URI of the application found in given e-mail message.

        Only the path and the query are returned, so that the result may be
        passed directly to '_get()'.  'index' selects among the URIs when the
        message contains more than one (the URIs pointing to the server root,
        such as the site name in the message text, are not counted).

        """
        uris = [urllib.parse.urlsplit(uri.rstrip('.,;'))._replace(scheme='', netloc='').geturl()
                for uri in self._MAIL_URI_MATCHER.findall(str(mail.text))]
        return [uri for uri in uris if uri.startswith('/')][index]

    @classmethod
    def create_user(cls, login, password, state='enabled'):
        """Create a user account of given state and return its uid."""
        return cls.query(
            "insert into users (login, password, firstname, surname, user_, email, "
            "last_password_change, state) "
            "values (%s, %s, 'Wiking', 'Test', 'Wiking Test', %s, now(), %s) returning uid",
            (login, wiking.UniversalPasswordStorage().stored_password(password),
             login if '@' in login else login + '@example.com', state),
        )[0][0]

    @classmethod
    def create_page(cls, identifier, content, read_role_id='anyone'):
        """Create a published page owned by the test user."""
        cls.query(
            # Both the production version of the text ('content') and the
            # concept the editors work on ('_content') must be set -- a page
            # which only has a concept is invisible outside the preview mode.
            "insert into cms_v_pages (site, kind, identifier, lang, title, content, _content, "
            "published, parents_published, creator, created, menu_visibility, "
            "read_role_id, write_role_id, ord) "
            "values (%s, 'page', %s, %s, 'Wiking Test Page', %s, %s, true, true, %s, now(), "
            "'always', %s, 'cms-content-admin', "
            # The pages are ordered as created, so that the first one created
            # by the test case is the one the site root leads to.
            "(select coalesce(max(ord), 0) + 1 from cms_pages where site = %s))",
            (cls.host, identifier, cls.language, content, content, cls.uid,
             read_role_id, cls.host))

    @classmethod
    def query(cls, query, args=()):
        """Perform given SQL query and return its result as a list of tuples (or None)."""
        cursor = cls._connection.cursor()
        cursor.execute(query, args)
        result = cursor.fetchall() if cursor.description else None
        cls._connection.commit()
        return result

    @classmethod
    def delete_user(cls, login):
        """Delete given user account and everything it created in the database."""
        rows = cls.query("select uid from users where login = %s", (login,))
        if not rows:
            return
        uid = rows[0][0]
        # Delete the rows referring to the user from the tables which don't
        # cascade the deletion themselves (pages, the access log etc.).
        for table, column in cls.query(
                "select c.conrelid::regclass::text, a.attname from pg_constraint c "
                "join pg_attribute a on a.attrelid = c.conrelid and a.attnum = c.conkey[1] "
                "where c.contype = 'f' and c.confrelid = 'users'::regclass "
                "and c.confdeltype = 'a'"):
            cls.query("delete from %s where %s = %%s" % (table, column), (uid,))
        cls.query("delete from users where uid = %s", (uid,))


class _SiteTest(CMSTest):
    """Base class of the tests of Wiking CMS itself.

    The plain CMS database contains no pages at all, so a publicly readable
    page is created here to make the site behave as a real site does.  The
    applications tested against their own database have their pages already,
    so they derive their tests from 'CMSTest' directly.

    """
    PAGE_IDENTIFIER_PREFIX = 'wiking-test-'
    """Identifier prefix of the pages created by the tests.

    All pages with this prefix are deleted when the test case is done.

    """
    PAGE_CONTENT = 'The content of the page created by the test suite.'

    @pytest.fixture(scope='class', autouse=True)
    def test_pages(self, request, test_user):
        """Create a publicly readable page and delete the pages when done."""
        cls = request.cls
        # The pages are also deleted here, not just when done, so that the
        # tests are not blocked by what a previous interrupted run left behind.
        cls._delete_pages()
        cls.create_page(cls.PAGE_IDENTIFIER_PREFIX + 'home', cls.PAGE_CONTENT)
        yield
        cls._delete_pages()

    @classmethod
    def _delete_pages(cls):
        cls.query("delete from cms_pages where identifier like %s",
                     (cls.PAGE_IDENTIFIER_PREFIX + '%',))


# UNPADDED-HEX: Remove (see 'wiking.Pbkdf2PasswordStorage.updated_password()').
def _unpadded_hex_password(password):
    """Return 'password' stored as by Wiking under Python 3 before 2.5.1."""
    storage = wiking.Pbkdf2PasswordStorage()
    for i in itertools.count():
        # Find a salt giving a hash with a byte below 0x10 (which makes a difference).
        salt = '%032x' % i
        output_bytes = storage._pbkdf2_bytes(password, salt, 1000, 32)
        unpadded = wiking.util._unpadded_hex(output_bytes)[:32]
        if unpadded != output_bytes.hex()[:32]:
            return 'pbkdf2:1000:' + salt + ':' + unpadded


class TestLogin(_SiteTest):
    """Test logging in and out through the login form."""

    def test_login(self):
        response = self._login(self.LOGIN, self.PASSWORD)
        assert self._logged_in(response)
        assert 'Wiking Test' in response

    def test_login_redirect(self):
        # The login redirects to the requested URI with its parameters, so that
        # reloading the page doesn't send the login form again.
        response = self._get('/?command=login&foo=bar', status='*')
        form = self._find_form(response, fields=('login', 'password', '__log_in_redirect'))
        self._set_field(form, 'login', self.LOGIN)
        self._set_field(form, 'password', self.PASSWORD)
        response = self._submit_form(form, follow=False, status=302)
        location = urllib.parse.urlparse(response.headers['Location'])
        assert location.path == '/'
        assert urllib.parse.parse_qsl(location.query) == [('foo', 'bar')]
        assert self._logged_in(self._follow(response))

    def test_login_after_post(self):
        # The login form displayed for a POST request (such as a form submission
        # after the session expired) passes the submitted data and doesn't
        # redirect, as the data would be lost.
        response = self._post('/_registration', dict(action='passwd'), status='*')
        form = self._find_form(response, fields=('login', 'password', ('action', 'passwd')))
        assert '__log_in_redirect' not in form.fields
        self._set_field(form, 'login', self.LOGIN)
        self._set_field(form, 'password', self.PASSWORD)
        response = self._submit_form(form, follow=False)
        assert self._logged_in(response)
        assert self._find_form(response, fields=('new_password',))

    def test_invalid_password(self):
        response = self._login(self.LOGIN, 'invalid password')
        assert response.status_int == 401
        assert not self._logged_in(response)
        # The message has no ARIA role, as some screen readers announce alerts
        # present on page load on their own.  It is announced together with
        # the login field, which is focused (see lcg.Landing in JavaScript).
        message = response.html.select_one('#messages .message')
        assert message.get_text(strip=True) == 'Invalid login!'
        assert 'error' in message['class']
        assert not response.html.select('#messages [role]')
        login, = _inputs(self, response, 'login')
        assert self._attribute(login, 'autofocus') is not None

    @pytest.mark.parametrize('prefix', ('plain', 'md5u', 'pbkdf2/md5', 'unpadded-hex'))
    def test_stored_password_conversion(self, prefix):
        # The passwords stored by an outdated method are converted on login.
        if prefix == 'unpadded-hex':  # UNPADDED-HEX: Remove (with the parameter).
            stored = _unpadded_hex_password(self.PASSWORD)
        else:
            storage = wiking.UniversalPasswordStorage()._storage[prefix]
            stored = prefix + ':' + storage.stored_password(self.PASSWORD)
        self.query("update users set password = %s where uid = %s", (stored, self.uid))
        query = "select password, last_password_change from users where uid = %s"
        last_change = self.query(query, (self.uid,))[0][1]
        assert self._logged_in(self._login(self.LOGIN, self.PASSWORD))
        updated, updated_last_change = self.query(query, (self.uid,))[0]
        assert updated.startswith('pbkdf2:') and updated != stored
        storage = wiking.UniversalPasswordStorage()
        assert storage.check_password(self.PASSWORD, updated)
        assert storage.updated_password(self.PASSWORD, updated) is None
        # The password itself didn't change.
        assert updated_last_change == last_change

    def test_logout(self):
        self._login(self.LOGIN, self.PASSWORD)
        # The logout redirects to remove the command from the URI (reload must not
        # repeat it).
        response = self._get('/?command=logout', status=302)
        assert 'command' not in response.headers['Location']
        assert not self._logged_in(self._follow(response))


class TestPages(_SiteTest):
    """Test creating a page in the CMS and reading it as an anonymous user."""

    ROLES = ('cms-admin',)
    IDENTIFIER = _SiteTest.PAGE_IDENTIFIER_PREFIX + 'created'
    CONTENT = 'The content of the page created through the CMS user interface.'

    def test_create_page(self):
        self._login(self.LOGIN, self.PASSWORD)
        form = self._find_form(self._get_follow('/?action=insert'),
                               fields=('title', 'identifier', '_content'))
        self._set_field(form, 'title', 'Created Page')
        self._set_field(form, 'identifier', self.IDENTIFIER)
        self._set_field(form, '_content', self.CONTENT)
        self._set_field(form, 'published', True)
        response = self._submit_form(form)
        assert self.CONTENT in response
        # The page must be readable by anonymous users as well.
        self._get_follow('/?command=logout')
        response = self._get_follow('/' + self.IDENTIFIER)
        assert self.CONTENT in response


def _inputs(test, response, name):
    """Return the input elements of given name found in the response."""
    return [e for e in test._find_elements(response, 'input')
            if test._attribute(e, 'name') == name]


class TestRegistration(_SiteTest):
    """Test the registration of a new user account and its approval."""

    ROLES = ('cms-admin',)
    """The test user approves the newly registered account."""

    NEW_LOGIN = 'wiking-test-new'
    NEW_EMAIL = 'wiking-test-new@example.com'
    NEW_PASSWORD = 'W1king-n3w'

    @pytest.fixture(autouse=True)
    def new_user(self, test_pages):
        """Remove the registered account before and after each test."""
        self.delete_user(self.NEW_LOGIN)
        yield
        self.delete_user(self.NEW_LOGIN)

    def _register(self):
        """Submit the registration form and return the activation URI from the e-mail."""
        response = self._get_follow('/_registration?action=insert')
        # The browsers may fill the user's own data in the registration form.
        for field, autofill in (('firstname', 'given-name'),
                                ('surname', 'family-name'),
                                ('email', 'email'),
                                ('login', 'username'),
                                ('initial_password', 'new-password')):
            elements = _inputs(self, response, field)
            assert elements, field
            for element in elements:
                assert self._attribute(element, 'autocomplete') == autofill, field
        form = self._find_form(response, fields=('firstname', 'surname', 'email', 'login'))
        for field, value in (('firstname', 'New'),
                             ('surname', 'User'),
                             ('email', self.NEW_EMAIL),
                             ('login', self.NEW_LOGIN),
                             ('initial_password', self.NEW_PASSWORD)):
            self._set_field(form, field, value)
        self._submit_form(form)
        assert self.mail[0].addr == self.NEW_EMAIL
        return self._mail_uri(self.mail[0])

    def _state(self):
        return self.query("select state from users where login = %s", (self.NEW_LOGIN,))[0][0]

    def test_validation_errors(self):
        form = self._find_form(self._get_follow('/_registration?action=insert'),
                               fields=('firstname', 'surname', 'email', 'login'))
        response = self._submit_form(form, status='*')
        html = response.html
        # The summary of errors has no ARIA role (see 'test_invalid_password'),
        # it is announced together with the focused element.
        summary = html.select_one('.errors')
        assert summary.get('data-lcg-announce') == 'alert'
        assert summary.get('role') is None
        errors = summary.select('a')
        assert errors
        for link in errors:
            # Each error is one link with the field label and the message, so
            # that screen readers read it as one item.
            assert link.get_text().startswith(link.strong.get_text() + ': ')
            message = link.select_one('span[id]')
            # The invalid field is described by the error message.
            field = html.find(id=link['href'][1:])
            assert field.get('aria-invalid') == 'true'
            assert field.get('aria-describedby').split()[0] == message['id']
        messages = [link.select_one('span[id]').get_text() for link in errors]
        assert 'Empty value (this field is mandatory)' in messages

    def test_registration(self):
        uri = self._register()
        # The registration is only finished when the activation code is confirmed.
        assert self._state() == 'new'
        assert 'Invalid activation code' in self._get(uri.replace('regcode=', 'regcode=x'),
                                                     status='*')
        assert self._state() == 'new'
        # The correct code confirms the e-mail address, but the account still
        # awaits the administrator's approval.
        self._get_follow(uri)
        assert self._state() == 'unapproved'
        # The administrators are notified about the new account.
        assert self.LOGIN in [mail.addr for mail in self.mail[1:]]

    def test_approval(self):
        self._get_follow(self._register())
        # A confirmed, but unapproved account has no rights beyond the
        # anonymous ones, so it can not read a page restricted to the users.
        page = self.PAGE_IDENTIFIER_PREFIX + 'restricted'
        self.create_page(page, self.PAGE_CONTENT, read_role_id='user')
        self._login(self.NEW_LOGIN, self.NEW_PASSWORD)
        self._get('/' + page, status=403)
        self._get_follow('/?command=logout')
        # The administrator approves the account.
        self._login(self.LOGIN, self.PASSWORD)
        self._get_follow('/_wmi/users/Users/%s?action=enable' % self.NEW_LOGIN)
        assert self._state() == 'enabled'
        assert self.mail[-1].addr == self.NEW_EMAIL
        # Now the user can log in and the rights take effect immediately.
        self._get_follow('/?command=logout')
        assert self._logged_in(self._login(self.NEW_LOGIN, self.NEW_PASSWORD))
        assert self.PAGE_CONTENT in self._get_follow('/' + page)

    def test_rejection(self):
        self._get_follow(self._register())
        self._login(self.LOGIN, self.PASSWORD)
        self._get_follow('/_wmi/users/Users/%s?action=reject' % self.NEW_LOGIN)
        assert self._state() == 'rejected'


class TestUserRoles(_SiteTest):
    """Test assigning a role to a user through the administration interface."""

    ROLES = ('cms-admin',)
    ASSIGNED_ROLE = 'cms-style-admin'

    def test_assign_role(self):
        assert self._logged_in(self._login(self.LOGIN, self.PASSWORD))
        uri = '/_wmi/users/Users/%s/roles' % self.LOGIN
        form = self._find_form(self._get_follow(uri + '?action=insert'), fields=('role_id',))
        self._set_select_field(form, 'role_id', value=self.ASSIGNED_ROLE)
        self._submit_form(form)
        assert self.query("select role_id from role_members where uid = %s and role_id = %s",
                          (self.uid, self.ASSIGNED_ROLE)) == [(self.ASSIGNED_ROLE,)]
        assert self.ASSIGNED_ROLE in self._get_follow(uri)

    def test_missing_record(self):
        # An action working with a record requested without referring to a
        # record is not an internal error, but a missing page.  The page title
        # names the error, not the menu item of the requested URI.
        assert self._logged_in(self._login(self.LOGIN, self.PASSWORD))
        response = self._get('/_wmi/users/Users?action=view&id=-1', status=404)
        assert self._search(response, r'<title>Item Not Found - ')


class TestExport(_SiteTest):
    """Test the export of a table (action 'export')."""

    ROLES = ('cms-admin',)

    def test_export_users(self):
        # The WSGI checks of webtest fail when the exported data is not bytes.
        assert self._logged_in(self._login(self.LOGIN, self.PASSWORD))
        response = self._get('/_wmi/users/Users?action=export')
        assert response.content_type == 'text/plain'
        assert any(self.LOGIN in line.split('\t') for line in response.text.splitlines())


class TestPasswordReset(_SiteTest):
    """Test the reset of a forgotten password."""

    NEW_PASSWORD = 'W1king-r3set'

    def test_password_reset(self):
        form = self._find_form(self._get_follow('/_registration?action=reset_password'),
                               fields=('query',))
        self._set_field(form, 'query', self.LOGIN)
        # The redirection prevents sending the e-mail again on reload.
        response = self._submit_form(form, follow=False, status=302)
        assert 'E-mail with a security code has been sent' in self._follow(response)
        # The security code is sent by e-mail.
        assert len(self.mail) == 1
        assert self.mail[0].addr == self.LOGIN
        uri = self._mail_uri(self.mail[0])
        self._get(uri.replace('passcode=', 'passcode=x'), status=400)
        # The valid code leads to the form for setting a new password.
        response = self._get_follow(uri)
        assert 'Security code verified' in response
        # The read-only login name lets password managers recognize the account.
        login, = _inputs(self, response, 'login')
        assert self._attribute(login, 'readonly') is not None
        assert self._attribute(login, 'autocomplete') == 'username'
        assert self._attribute(login, 'value') == self.LOGIN
        new_password = _inputs(self, response, 'new_password')
        assert len(new_password) == 2  # The password and its confirmation.
        for element in new_password:
            assert self._attribute(element, 'autocomplete') == 'new-password'
        # The read-only login name is submitted with the form, but ignored.
        form = self._find_form(response, fields=('new_password', 'passcode'))
        self._set_field(form, 'new_password', self.NEW_PASSWORD)
        # The redirect leads to the login page, which is returned with 401.
        self._submit_form(form, follow=False)
        # The old password stops working and the new one logs the user in.
        assert not self._logged_in(self._login(self.LOGIN, self.PASSWORD))
        assert self._logged_in(self._login(self.LOGIN, self.NEW_PASSWORD))

    @pytest.mark.parametrize(('query', 'message'), (
        ('', 'Enter your login name or e-mail address.'),
        ('wiking-test-nonexistent', 'No user account for your query.'),
    ))
    def test_invalid_query(self, query, message):
        response = self._get_follow('/_registration?action=reset_password')
        query_field, = _inputs(self, response, 'query')
        assert self._attribute(query_field, 'aria-invalid') is None
        form = self._find_form(response, fields=('query',))
        self._set_field(form, 'query', query)
        response = self._submit_form(form)
        assert message in response
        assert not self.mail
        # The field is focused to be announced together with the message.
        query_field, = _inputs(self, response, 'query')
        assert self._attribute(query_field, 'aria-invalid') == 'true'
        assert self._attribute(query_field, 'autofocus') is not None


class TestAuthorization(_SiteTest):
    """Test that the state of the account controls the access to the site."""

    UNAPPROVED_LOGIN = 'wiking-test-unapproved'
    UNAPPROVED_PASSWORD = 'W1king-unappr'

    @pytest.fixture(scope='class', autouse=True)
    def unapproved_user(self, request, test_pages):
        """Create an unapproved account and a page restricted to the approved users."""
        cls = request.cls
        cls.delete_user(cls.UNAPPROVED_LOGIN)
        cls.create_user(cls.UNAPPROVED_LOGIN, cls.UNAPPROVED_PASSWORD,
                           state='unapproved')
        cls.page = cls.PAGE_IDENTIFIER_PREFIX + 'restricted'
        cls.create_page(cls.page, cls.PAGE_CONTENT, read_role_id='user')
        yield
        cls.delete_user(cls.UNAPPROVED_LOGIN)

    def test_anonymous_user(self):
        self._get('/' + self.page, status=401)

    def test_enabled_user(self):
        self._login(self.LOGIN, self.PASSWORD)
        assert self.PAGE_CONTENT in self._get_follow('/' + self.page)

    def test_unapproved_user(self):
        # An unapproved account may log in, but it has no rights beyond the
        # anonymous ones until the administrator approves it.
        response = self._login(self.UNAPPROVED_LOGIN, self.UNAPPROVED_PASSWORD)
        assert self._logged_in(response)
        self._get('/' + self.page, status=403)

    def test_login_form_parameters(self):
        # The login form passes the request parameters on, except for those
        # consumed by the current request, such as the language selection.
        response = self._get('/%s?setlang=%s&x=y' % (self.page, self.language), status=401)
        form = self._find_form(response, fields=('login',))
        assert form['x'].value == 'y'
        assert 'setlang' not in form.fields


class TestPageRss(_SiteTest):
    """Test the RSS channel of a page embedding a module."""

    IDENTIFIER = _SiteTest.PAGE_IDENTIFIER_PREFIX + 'news'

    @pytest.fixture(scope='class', autouse=True)
    def news_page(self, request, test_pages):
        """Create a page embedding the 'News' module."""
        cls = request.cls
        cls.create_page(cls.IDENTIFIER, cls.PAGE_CONTENT)
        cls.query("update cms_pages set modname = 'News' where identifier = %s",
                     (cls.IDENTIFIER,))

    def test_rss(self):
        response = self._get('/%s.%s.rss' % (self.IDENTIFIER, self.language))
        assert response.content_type == 'application/xml'
        assert '<rss' in response


class TestAttachments(_SiteTest):
    """Test managing page attachments."""

    ROLES = ('cms-admin',)

    def test_upload_archive_of_unknown_type(self):
        self._login(self.LOGIN, self.PASSWORD)
        uri = '/%shome/attachments-management?action=upload_archive' % self.PAGE_IDENTIFIER_PREFIX
        form = self._find_form(self._get_follow(uri), fields=('archive',))
        form['archive'] = webtest.Upload('attachments.rar', b'Not an archive.')
        response = self._submit_form(form)
        assert 'Unknown archive file type: attachments.rar' in response
        # The form is displayed again for another attempt without trying to
        # process it as a regular insertion.
        assert self._find_form(response, fields=('archive',))
        assert not self._find_elements(response, 'div', {'class': 'errors'})


class TestPageTranslation(_SiteTest):
    """Test translating a page from another language through the CMS user interface."""

    ROLES = ('cms-admin',)
    LANGUAGE = 'cs'
    """The language the page is translated to (the page exists in 'language')."""
    TITLE = 'Translated Page'
    CONTENT = 'The translated content of the page.'

    @pytest.fixture(scope='class', autouse=True)
    def target_language(self, request, test_pages):
        """Add the target language of the translation to the site languages."""
        cls = request.cls
        cls.query("delete from cms_languages where lang = %s", (cls.LANGUAGE,))
        cls.query("insert into cms_languages (lang) values (%s)", (cls.LANGUAGE,))
        yield
        # The page texts of the language must be removed before the language.
        cls._delete_pages()
        cls.query("delete from cms_languages where lang = %s", (cls.LANGUAGE,))

    def test_translate(self):
        self._login(self.LOGIN, self.PASSWORD)
        uri = '/' + self.PAGE_IDENTIFIER_PREFIX + 'home'
        # The untranslated language variant is only accessible in the preview mode.
        self._get_follow(uri + '?_wiking_cms_preview_mode=1')
        response = self._get_follow(uri + '?setlang=' + self.LANGUAGE)
        response = self._submit_form(self._find_form(response, fields=(('action', 'translate'),)))
        form = self._find_form(response, fields=('src_lang',))
        self._set_select_field(form, 'src_lang', value=self.language)
        response = self._submit_form(form)
        # The edit form of the new language variant is prefilled by the texts
        # of the source language.
        form = self._find_form(response, fields=('title', '_content'))
        assert form['title'].value == 'Wiking Test Page'
        assert form['_content'].value == self.PAGE_CONTENT
        self._set_field(form, 'title', self.TITLE)
        self._set_field(form, '_content', self.CONTENT)
        self._submit_form(form)
        assert self.query("select title, _content from cms_page_texts join cms_pages "
                          "using (page_id) where identifier = %s and lang = %s",
                          (self.PAGE_IDENTIFIER_PREFIX + 'home', self.LANGUAGE)) == \
            [(self.TITLE, self.CONTENT)]


class TestThemes(_SiteTest):
    """Test activating a color theme."""

    ROLES = ('cms-style-admin',)

    @pytest.fixture(autouse=True)
    def active_theme(self, test_pages):
        """Restore the originally active theme when done."""
        theme_id = self.query("select theme_id from cms_config where site = %s", (self.host,))
        yield
        self.query("update cms_config set theme_id = %s where site = %s",
                   (theme_id[0][0], self.host))

    def test_activate(self):
        theme_id, name = self.query("select theme_id, name from cms_themes order by theme_id")[-1]
        self._login(self.LOGIN, self.PASSWORD)
        response = self._get_follow('/_wmi/style/Themes/%d?action=activate' % theme_id)
        assert 'The color theme "%s" has been activated.' % name in response
        assert self.query("select theme_id from cms_config where site = %s",
                          (self.host,)) == [(theme_id,)]
        # The activated theme is highlighted in the listing.
        found = self._find_elements(response, 'div', dict(id='found-record'))
        assert len(found) == 1 and name in found[0].get_text()


class TestCryptoKeys(_SiteTest):
    """Test managing the keys of an encryption area."""

    ROLES = ('cms-crypto-admin', 'cms-user-admin')
    NAME = 'wiking-test'
    """Name of the encryption area created by the tests."""

    @pytest.fixture(scope='class', autouse=True)
    def crypto_name(self, request, test_user):
        """Create the encryption area and remove it (with its keys) when done."""
        cls = request.cls
        cls.query("delete from cms_crypto_names where name = %s", (cls.NAME,))
        cls.query("insert into cms_crypto_names (name, description) values (%s, 'Test')",
                     (cls.NAME,))
        yield
        cls.query("delete from cms_crypto_names where name = %s", (cls.NAME,))

    def test_keys(self):
        self._login(self.LOGIN, self.PASSWORD)
        uri = '/_wmi/users/CryptoNames/' + self.NAME
        response = self._get_follow(uri)
        assert 'Create key' in response
        assert 'Remove' not in response
        # The initial key may only be created once.  The keys (encrypted by
        # the users' passwords) are not inspected by the listing, so any value
        # will do here.
        self.query("insert into cms_crypto_keys (name, uid, key) values (%s, %s, 'x')",
                   (self.NAME, self.uid))
        response = self._get_follow(uri)
        assert 'Create key' not in response
        assert 'Remove' in response


class TestBulkMailer(CMSTest):
    """Test sending the bulk e-mails by the command 'bulkmailer'."""

    ROLES = ('cms-mail-admin',)
    SENDER = 'wiking-test-sender@example.com'

    @pytest.fixture
    def email(self):
        """Store a bulk e-mail to the test user's role, return its id and remove it when done."""
        email_id = self.query(
            "insert into cms_email_spool (sender_address, role_id, subject, content) "
            "values (%s, %s, 'Wiking Test', 'Hello') returning id",
            (self.SENDER, self.ROLES[0]),
        )[0][0]
        yield email_id
        self.query("delete from cms_email_spool where id = %s", (email_id,))

    def _run(self, monkeypatch, failing=()):
        # Return the e-mails sent by one run of the command.  They are
        # captured by the test (see 'Test.mail'), the addresses in 'failing'
        # are refused as by the SMTP server.
        del self.mail[:]
        captured = wiking.send_mail

        def send_mail(addr, subject, text, **kwargs):
            captured(addr, subject, text, **kwargs)
            return 'Recipient refused' if addr in failing else None

        monkeypatch.setattr(wiking, 'send_mail', send_mail)
        wiking.cms.bulkmailer.run(self.database)
        return [mail for mail in self.mail if mail.subject == 'Wiking Test']

    def _recipients(self):
        return {email for email, in self.query(
            "select email from users join role_members using (uid) "
            "where state = 'enabled' and role_id = %s", (self.ROLES[0],))}

    def _reports(self):
        return [str(mail.text) for mail in self.mail if mail.addr == self.SENDER]

    def test_send(self, monkeypatch, email):
        mails = self._run(monkeypatch)
        assert {mail.addr for mail in mails} == self._recipients()
        assert self.LOGIN in self._recipients()
        assert self._reports() == ['%d e-mails sent.' % len(mails)]
        assert self.query("select pid, finished from cms_email_spool where id = %s",
                          (email,)) == [(None, True)]
        # Sent only once.
        assert not self._run(monkeypatch)

    def test_failure(self, monkeypatch, email):
        self._run(monkeypatch, failing=(self.LOGIN,))
        report, = self._reports()
        assert report.startswith('%d e-mails sent.' % (len(self._recipients()) - 1))
        assert report.endswith('Failures:\n\n%s: Recipient refused\n' % self.LOGIN)

    def test_abandoned(self, monkeypatch, email):
        # The e-mail marked by a command which didn't finish is sent again.
        process = subprocess.Popen(['true'])
        process.wait()
        self.query("update cms_email_spool set pid = %s where id = %s", (process.pid, email))
        assert {mail.addr for mail in self._run(monkeypatch)} == self._recipients()
        # The e-mail marked by a running command is left to it.
        self.query("update cms_email_spool set pid = %s, finished = false where id = %s",
                   (os.getppid(), email))
        assert not self._run(monkeypatch)
