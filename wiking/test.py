# -*- coding: utf-8 -*-
#
# Copyright (C) 2012-2017 OUI Technology Ltd.
# Copyright (C) 2019-2026 Tomáš Cerha <cerha@truecode.cz>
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

"""Base classes for testing Wiking applications.

The tests defined here only excercise the framework itself, so they don't need
a database.  The tests of Wiking CMS (and of the applications built on top of
it) live in 'wiking.cms.test', which adds the database fixtures they need.

Applications are tested through their WSGI interface within the test process
(using webtest), so no web server is involved.

"""

import copy
import doctest
import os
import pytest
import random
import re
import sys
import time
import types
import webtest

import lcg

import pytis.presentation
import pytis.util
import wiking
import wiking.wsgi_interface


_configured = None
"""Configuration file of the application currently initialized in this process.

See 'Test._reset_application()'.

"""

import http.cookiejar
import urllib.parse


class _TestBase:
    """Base class of Wiking application tests.

    Derived classes define the tested application by the class attributes
    below -- 'config_file' (or 'config_options') and 'host' at least.  The
    setup is done by autouse fixtures, so the test cases only define their
    tests.

    """
    config_file = None
    """Configuration file of the tested application.

    When None, a temporary configuration file is created from 'config_options'.

    """
    config_options = dict(search_modules=('wiking.test',),
                          # Authentication requires a database (see 'wiking.cms.test').
                          authentication_providers=())
    """Wiking configuration of the tested application as a dictionary.

    Only used when 'config_file' is not defined.  Only options with values
    which can be written as their Python representation may be defined this
    way.

    """
    host = 'localhost'
    language = None
    user = None
    password = None
    profile = None
    verbose = False

    _OPTIONS = ('language', 'profile', 'user', 'password')
    """Names of the options which may be overriden from the command line.

    The remaining attributes above may only be set by the derived classes
    ('verbose' can not be a command line option, because pytest has its own).

    """

    class _Visited(set):

        def __call__(self, url):
            if url in self:
                visited = True
            else:
                self.add(url)
                visited = False
            return visited

    class _RandomlyVisited:

        def __init__(self, transform=None):
            self._visited = dict()
            if transform is None:
                def transform(url):
                    return None
            self._transform = transform

        def __call__(self, url):
            transformed_url = self._transform(url)
            if transformed_url == url:
                visited = transformed_url in self._visited
                self._visited[transformed_url] = True
            else:
                n = self._visited.get(transformed_url, 0) + 1
                self._visited[transformed_url] = n
                if n == 1:
                    visited = False
                else:
                    visited = random.random() > 1.0 / n
            return visited

        def add(self, url):
            url = self._transform(url)
            self._visited[url] = self._visited.get(url, 0) + 1

        _numeric_suffix_regexp = re.compile('^(.*/)[0-9]+$')

        @classmethod
        def numeric_suffix_transformer(cls, url):
            match = cls._numeric_suffix_regexp.match(url)
            if match is not None:
                url = url[:match.end(1)] + '*'
            return url

    @pytest.fixture(scope='class', autouse=True)
    def configuration(self, request, tmp_path_factory):
        """Create the configuration file of the tested application when needed.

        The file is not removed when the test case is done -- the
        configuration objects of the application re-read their file whenever
        it changes, so it must exist as long as the process runs.

        """
        cls = request.cls
        if not cls.config_file:
            path = tmp_path_factory.mktemp('wiking') / 'config.py'
            path.write_text(''.join('%s = %r\n' % item
                                    for item in cls._config_options().items()))
            cls.config_file = str(path)
        return cls.config_file

    @pytest.fixture(autouse=True)
    def options(self, request, configuration):
        """Make the test options available as 'self._options'.

        The command line options (see 'conftest.py' in the root directory of
        the source tree) take precedence over the class attributes of the same
        names.

        """
        options = types.SimpleNamespace()
        for name in self._OPTIONS:
            value = request.config.getoption(name, default=None)
            setattr(options, name, getattr(self, name) if value is None else value)
        self._options = options
        self._config_file = configuration
        self._host = self.host
        return options

    @classmethod
    def _config_options(cls):
        """Return the configuration of the tested application as a dictionary."""
        return dict(cls.config_options, server_hostname=cls.host)

    def _credentials(self, index=0):
        user_string = self._options.user
        if user_string is None:
            return None, None
        users = user_string.split(':')
        try:
            the_user = users[index]
        except IndexError:
            the_user = users[0]
        password_string = self._options.password
        if password_string is None:
            return the_user, None
        passwords = password_string.split(':')
        try:
            the_password = passwords[index]
        except IndexError:
            the_password = passwords[0]
        return the_user, the_password

    def _find_link(self, browser, description=None, index=None, verbose=False):
        if description is None:
            content_matcher = None
        else:
            content_matcher = re.compile(description).search
        links = []
        for element in self._find_all_links(browser):
            href = self._attribute(element, 'href')
            self._info("Element: %s" % (href,))
            if not href:
                self._info("  Skipped: no href")
                continue
            if href.startswith('#'):
                self._info("  Skipped: internal link")
                continue
            if href.startswith('javascript:'):
                self._info("  Skipped: JavaScript link")
                continue
            if href.startswith('mailto:'):
                self._info("  Skipped: mail link")
                continue
            if content_matcher is not None and content_matcher(self._element_text(element)) is None:
                self._info("  Skipped: doesn't match")
                continue
            self._info("  Accepted")
            url = urllib.parse.urljoin(self._current_url(browser), href)
            links.append(url)

        def exception_args():
            return (description, browser,) if self.verbose else ()
        if not links:
            raise IndexError("No matching link found", *exception_args())
        if index is None:
            if len(links) > 1:
                raise IndexError("Multiple matching links", *exception_args())
            index = 0
        if index is True:
            return links
        return links[index]

    def _login(self, login=None, password=None, path='/'):
        """Log in through the Wiking login form and return the resulting page.

        Arguments:
          login, password -- the credentials to use.  The credentials passed
            through the command line options (see '_credentials()') are used
            when None.
          path -- path of the page to log in at.  Wiking displays the login
            form on any page when the request contains the 'command=login'
            parameter, so any existing path may be used.

        """
        if login is None:
            login, password = self._credentials()
        uri = path + ('&' if '?' in path else '?') + 'command=login'
        # Wiking returns the login form with the status 401 on protected pages.
        response = self._get(uri, status='*')
        form = self._find_form(response, fields=('login', 'password'))
        self._set_field(form, 'login', login)
        self._set_field(form, 'password', password)
        # The status is not checked -- the login form is returned with the
        # status 401 when the credentials are invalid and also when the target
        # page is not accessible to the logged in user.
        return self._submit_form(form, status='*')

    def _logged_in(self, response):
        """Return true if given page belongs to a logged in user's session."""
        # The logout control is only present when a user is logged in.
        return self._contains(response, 'command=logout')

    def _filter_form(self, browser, options):
        form_fields = [o[0] for o in options]
        for field, text in options:
            form = self._find_form(browser, fields=form_fields)
            self._set_select_field(form, field, text=text)
            self._ajax_delay()
        form = self._find_form(browser, fields=form_fields)
        return self._submit_form(form, {'class': 'apply-filters'})

    def _click(self, browser, description=None, index=None, status=None, verbose=False,
               follow=False):
        url = self._find_link(browser, description=description, index=index, verbose=verbose)
        if follow:
            browser = self._get_follow(url)
        else:
            browser = self._get(url, status=status)
        return browser

    def _click_all(self, browser, visited=None, status=None, verbose=False, ignored=None):
        host = self._host
        all_responses = []
        for url in self._find_link(browser, index=True):
            hostname = urllib.parse.urlparse(url).hostname
            if hostname and hostname != host:
                continue
            if ignored is not None and ignored(url):
                continue
            if visited is None or not visited(url):
                all_responses.append(self._get(url, status=status))
        return all_responses

    def _info(self, message):
        if self.verbose:
            sys.stdout.write('%s\n' % (message,))

    def _warning(self, message):
        sys.stderr.write('WARNING: %s\n' % (message,))


class Mail:
    """An e-mail message sent by the tested application.

    The arguments of 'wiking.send_mail()' are available as the instance
    attributes of the same names.  See 'Test.mail'.

    """
    def __init__(self, addr, subject, text, **kwargs):
        self.addr = addr
        self.subject = subject
        self.text = text
        for name, value in kwargs.items():
            setattr(self, name, value)

    def __repr__(self):
        return '<%s for %r: %r>' % (self.__class__.__name__, self.addr, self.subject)


class Test(_TestBase):
    """Test of a Wiking application running in process through its WSGI interface."""

    mail = ()
    """The e-mail messages sent so far as a list of 'Mail' instances.

    The application's e-mails are captured during the test instead of being
    sent, so that the tests can check them (and so that they never leave the
    test process).

    """

    @pytest.fixture(autouse=True)
    def application(self, options):
        """Set up the tested application and the client used by this test."""
        self._reset_application()
        self._headers = self._make_headers()
        self._environment = self._make_environment()
        self._cookies = http.cookiejar.CookieJar()
        self._application = webtest.TestApp(wiking.wsgi_interface.application,
                                            cookiejar=self._cookies)
        self._set_language()
        self._capture_mail()
        yield self._application
        for module in self._mail_patched_modules:
            module.send_mail = wiking.send_mail

    def _reset_application(self):
        """Make the WSGI entry point use the configuration of this test.

        The Wiking configuration is a process global and the WSGI entry point
        only initializes the application once, so the application must be
        thrown away when another test runs against another configuration (the
        framework tests here and the tests of Wiking CMS run in the same
        process).

        """
        global _configured
        if _configured != self._config_file:
            wiking.cfg = wiking.Configuration()
            # The module instances are cached by the resolver of the new
            # configuration, but the cache below lives in a class, so it would
            # survive into the new application if it was not reset here.  The
            # data caches of all modules are invalidated according to the
            # table versions kept by the cached tables module, so the modules
            # of the new application would keep consulting the version
            # information of the old one, which is never reloaded again, and
            # would thus never notice a change of the data.
            wiking.CachingPytisModule._cached_tables_module = None
            wiking.wsgi_interface.application._handler = None
            _configured = self._config_file


    def _capture_mail(self):
        self.mail = []

        def send_mail(addr, subject, text, **kwargs):
            self.mail.append(Mail(addr, subject, text, **kwargs))
            return None  # The real function returns an error message or None.

        # The function is imported into the modules which use it, so the name
        # must be replaced in each of them, not just in 'wiking'.
        self._mail_patched_modules = [module for module in list(sys.modules.values())
                                      if getattr(module, 'send_mail', None) is wiking.send_mail]
        for module in self._mail_patched_modules:
            module.send_mail = send_mail

    def _probe(self, probe, path='/', method='GET', **kwargs):
        """Return the value returned by 'probe(req)' called while handling a request.

        Arguments:
          probe -- callable of one argument, the 'wiking.Request' instance of
            the request performed by this method.
          path -- path of the request as a string.
          method -- HTTP method of the request, 'GET' or 'POST'.
          kwargs -- passed to '_get()' or '_post()' according to 'method'.

        This gives the tests direct access to the request instance of a real
        request, so that the API of 'wiking.Request' can be tested as the
        applications use it.  Only works with the application defined in this
        module (see 'Application').

        """
        _probe_state.function = probe
        _probe_state.result = _probe_state.exception = None
        try:
            if method == 'POST':
                self._post(path, status='*', **kwargs)
            else:
                assert method == 'GET', method
                self._get(path, status='*', **kwargs)
            if _probe_state.exception:
                raise _probe_state.exception
            return _probe_state.result
        finally:
            _probe_state.function = None

    def _make_headers(self):
        headers = {'Host': self._host,
                   'User-Agent': 'Wiking Tester'}
        return headers

    def _make_environment(self):
        # Pretend HTTPS -- Wiking marks the session cookie as secure, so the
        # cookie jar would not send it back over a plain HTTP connection.  The
        # port matters too -- 'Request.server_uri()' derives the scheme from it.
        return {'wiking.config_file': self._config_file,
                'wsgi.url_scheme': 'https',
                'SERVER_PORT': '443'}

    def _set_language(self):
        language = self._options.language
        if language is not None:
            self._headers['Accept-Language'] = language

    def _default_request_kwargs(self):
        return dict(headers=self._headers, extra_environ=self._environment)

    def _current_url(self, response):
        return response.request.url

    def _get(self, path, status=None):
        if self.verbose:
            self._info('GET: %s' % (path,))
        return self._application.get(path, status=status, **self._default_request_kwargs())

    def _post(self, path, params=None, status=None, **kwargs):
        """Perform a POST request and return the response.

        Arguments:
          path -- path of the request as a string.
          params -- request parameters as a dictionary or a sequence of
            (NAME, VALUE) pairs.
          status -- expected response status (see '_get()').
          kwargs -- passed to the underlying webtest call, such as
            'upload_files' to send multipart file uploads (a sequence of
            (FIELD, FILENAME, CONTENT) tuples) or 'content_type'.

        """
        if self.verbose:
            self._info('POST: %s' % (path,))
        return self._application.post(path, params or {}, status=status,
                                      **dict(self._default_request_kwargs(), **kwargs))

    def _get_follow(self, path):
        response = self._get(path)
        return self._follow(response, path=path)

    def _follow(self, response, path=None):
        for i in range(10):
            if response.status_int != 302:
                return response
            response = response.follow(**self._default_request_kwargs())
        raise Exception("Too many redirections", path)

    def _find_all_links(self, response):
        return response.html.find_all('a')

    def _find_form(self, response, fields=(), check_found=True):
        for form_id in response.forms:
            form = response.forms[form_id]
            for f in fields:
                if isinstance(f, tuple):
                    name, value = f
                else:
                    name, value = f, None
                form_field = form.get(name, index=0, default=None)
                if form_field is None:
                    break
                if value is not None and form_field.value != value:
                    break
            else:
                return form
        assert not check_found, ("No form found", fields)
        return None

    def _find_elements(self, response, tag, attributes=None):
        if attributes is None:
            attributes = {}
        obj = response.html if isinstance(response, webtest.response.TestResponse) else response
        return obj.find_all(tag, **attributes)

    def _attribute(self, element, name):
        return element.get(name)

    def _element_text(self, element):
        return element.decode_contents()

    def _set_field(self, form, field, value):
        fields = form.fields[field]
        if len(fields) > 1:
            # Password fields are present twice -- for the confirmation.
            for f in fields:
                f.value = value
        else:
            form[field] = value

    def _set_select_field(self, form, field, value=None, text=None):
        kwargs = dict(text=text) if text is not None else dict(value=value)
        form[field].select(**kwargs)

    def _submit_form(self, form, follow=True, **kwargs):
        form_kwargs = copy.copy(self._default_request_kwargs())
        form_kwargs.update(kwargs)
        response = form.submit(**form_kwargs)
        if follow and response:
            response = response.maybe_follow(**self._default_request_kwargs())
        return response

    def _contains(self, response, text):
        return text in response

    def _search(self, response, regexp):
        if isinstance(regexp, str):
            regexp = re.compile(regexp)
        return regexp.search(response.text)


class BrowserTest(_TestBase):

    @pytest.fixture(autouse=True)
    def browser(self, options):
        """Set up the web browser used by this test."""
        profile = self._options.profile
        kwargs = {}
        if profile:
            profile_dir = os.path.expanduser('~/.mozilla/firefox')
            profile_candidates = [os.path.join(profile_dir, d) for d in os.listdir(profile_dir)
                                  if d.endswith('.' + profile)]
            if not profile_candidates:
                raise Exception("Profile %s not found" % (profile,))
            elif len(profile_candidates) > 1:
                raise Exception("Multiple directories matching profile %s:" % (profile,),
                                profile_candidates)
            kwargs['profile'] = profile_candidates[0]
        import splinter
        self._browser = splinter.Browser(**kwargs)
        self._set_language()
        self._ajax_delay_seconds = 1
        self._ajax_timeout_seconds = 10
        yield self._browser
        self._browser.quit()

    def _set_language(self):
        # Not possible in a general way
        pass

    def _current_url(self, browser):
        return browser.url

    def _get(self, path, status=None):
        browser = self._browser
        if path.startswith('/'):
            url = 'http://%s%s' % (self._host, path,)
        else:
            url = path
        browser.visit(url)
        status_code = browser.status_code
        if status is None:
            assert status_code.is_success(), status_code
        else:
            assert status_code == status
        return browser

    def _get_follow(self, path):
        return self._get(path)

    def _find_elements(self, browser, tag, attributes=None):
        xpath = 'descendant::' + tag
        if attributes:
            equations = ['attribute::%s="%s"' % (k, v.replace('"', '\\"'),)
                         for k, v in attributes.items()]
            xpath += '[%s]' % (' and '.join(equations),)
        return browser.find_by_xpath(xpath)

    def _find_all_links(self, browser):
        return browser.find_link_by_partial_text('')

    def _find_form(self, browser, fields=(), check_found=True):
        for form in browser.find_by_tag('form'):
            if not form.visible:
                continue
            for f in fields:
                if isinstance(f, tuple):
                    name, value = f
                else:
                    name, value = f, None
                form_fields = form.find_by_name(name)
                if not form_fields:
                    break
                if value is not None and all([f.value != value for f in form_fields]):
                    break
            else:
                return form
        assert not check_found, ("No form found", fields)
        return None

    def _attribute(self, element, name):
        return element[name]

    def _element_text(self, element):
        return element.text

    def _set_field(self, form, field, value):
        form.find_by_name(field)[0].fill(value)

    def _set_select_field(self, form, field, value=None, text=None):
        select_field = form.find_by_name(field)[0]
        if text is not None:
            for element in select_field.find_by_xpath('descendant::option[@value]'):
                if element.text == text:
                    value = element['value']
                    break
            else:
                raise KeyError(field, text)
        select_field.select(value)

    def _ajax_delay(self, seconds=None, text=None):
        if text is None:
            time.sleep(seconds or self._ajax_delay_seconds)
        else:
            if seconds is None:
                seconds = self._ajax_timeout_seconds
            return self._browser.is_text_present(text, wait_time=seconds)

    def _attach_file(self, form, field, filename):
        form.attach_file(field, filename)

    def _click_element(self, element):
        element.click()

    def _submit_form(self, form, attributes=None, follow=None):
        if attributes is None:
            attributes = {}
        if 'type' not in attributes:
            attributes['type'] = 'submit'
        buttons = self._find_elements(form, 'button', attributes)
        if not buttons:
            raise Exception("No button found")
        buttons[0].click()
        return self._browser

    def _contains(self, browser, text):
        return browser.is_text_present(text)

    def _search(self, browser, regexp):
        if isinstance(regexp, str):
            regexp = re.compile(regexp)
        return regexp.search(browser.html)


_probe_state = types.SimpleNamespace(function=None, result=None, exception=None)
"""State of the currently running request probe (see 'Test._probe()')."""


class Application(wiking.Application):
    """Minimal application used by the tests of the framework below.

    It is the application which the tests derived from 'Test' run against
    unless they define their own (see 'config_options').

    """
    def handle(self, req):
        if _probe_state.function:
            try:
                _probe_state.result = _probe_state.function(req)
            except Exception as e:
                _probe_state.exception = e
            return wiking.Document('Probe', lcg.p("Probed."))
        elif req.unresolved_path == ['hello']:
            return wiking.Document(
                'Hello', lcg.p("Hello, %s!" % (req.param('name') or 'world')),
            )
        elif req.unresolved_path == ['secret']:
            raise wiking.Forbidden()
        else:
            raise wiking.NotFound()


class TestRequest(Test):
    """Test the API of 'wiking.Request'.

    The request instance is probed within a real request (see '_probe()'), so
    the tests excercise the same code path as the applications do.

    """
    @pytest.mark.parametrize('path, value', (
        ('/?a=x', 'x'),
        ('/?a=', ''),
        ('/?b=x', None),
        # Repeated parameters are returned as a tuple.
        ('/?a=1&a=2', ('1', '2')),
    ))
    def test_param(self, path, value):
        assert self._probe(lambda req: req.param('a'), path) == value

    def test_param_default(self):
        assert self._probe(lambda req: req.param('a', 'dflt'), '/?b=x') == 'dflt'

    @pytest.mark.parametrize('path, value', (
        ('/?a=x', True),
        ('/?a=', True),
        ('/?b=x', False),
    ))
    def test_has_param(self, path, value):
        assert self._probe(lambda req: req.has_param('a'), path) is value

    def test_params(self):
        assert sorted(self._probe(lambda req: req.params(), '/?a=x&b=y')) == ['a', 'b']
        assert list(self._probe(lambda req: req.params(), '/')) == []

    def test_set_param(self):
        def probe(req):
            req.set_param('a', 'y')
            req.set_param('b', 'z')
            return req.param('a'), req.param('b')
        assert self._probe(probe, '/?a=x') == ('y', 'z')

    def test_pop_param(self):
        def probe(req):
            return (req.pop_param('a'), req.pop_param('a'), req.pop_param('c', 'default'),
                    req.has_param('a'), req.param('a'), sorted(req.params()))
        assert self._probe(probe, '/?a=x&b=y') == ('x', None, 'default', False, None, ['b'])
        assert self._probe(probe, '/?b=q', 'POST', params={'a': 'p'}) == \
            ('p', None, 'default', False, None, ['b'])

    def test_vars(self):
        def probe(req):
            assert not hasattr(req.vars, 'a')
            req.vars.a = 5
            return req.vars.a, req.has_param('a')
        assert self._probe(probe, '/?a=x') == (5, True)

    def test_method(self):
        assert self._probe(lambda req: req.method()) == 'GET'
        assert self._probe(lambda req: req.method(), method='POST') == 'POST'

    def test_post_param(self):
        assert self._probe(lambda req: req.param('a'), method='POST',
                           params={'a': 'x'}) == 'x'
        # Repeated parameters are returned as a tuple, the same as in the query.
        assert self._probe(lambda req: req.param('a'), method='POST',
                           params=[('a', '1'), ('a', '2')]) == ('1', '2')
        # The query parameters are available in a POST request as well.
        assert sorted(self._probe(lambda req: req.params(), '/?b=q', 'POST',
                                  params={'a': 'p'})) == ['a', 'b']
        # The values of the same name are combined, the posted one first.
        assert self._probe(lambda req: req.param('a'), '/?a=q', 'POST',
                           params={'a': 'p'}) == ('p', 'q')

    def test_file_upload(self):
        def probe(req):
            upload = req.param('f')
            return upload.filename(), upload.mime_type(), upload.file().read()
        assert self._probe(probe, method='POST',
                           upload_files=[('f', 'note.txt', b'file content')]) == (
            'note.txt', 'text/plain', b'file content')

    def test_header(self):
        self._headers['X-Wiking-Test'] = 'value'
        assert self._probe(lambda req: req.header('X-Wiking-Test')) == 'value'
        assert self._probe(lambda req: req.header('X-Nonexistent')) is None
        assert self._probe(lambda req: req.header('X-Nonexistent', 'dflt')) == 'dflt'
        # WSGI passes the header bytes decoded as latin-1, but the clients
        # send non-ASCII characters as UTF-8.
        self._headers['X-Wiking-Test'] = 'kačer'.encode('utf-8').decode('latin-1')
        assert self._probe(lambda req: req.header('X-Wiking-Test')) == 'kačer'

    def test_cookie(self):
        value = 'kačer á; "x" %41'
        self._probe(lambda req: req.set_cookie('wiking_test', value))
        # The value is URL encoded, so that the cookie only contains ASCII
        # characters (browsers, such as Safari, garble the other ones).
        assert [c.value for c in self._cookies if c.name == 'wiking_test'] == [
            'ka%C4%8Der%20%C3%A1%3B%20%22x%22%20%2541']
        assert self._probe(lambda req: req.cookie('wiking_test')) == value
        assert self._probe(lambda req: req.cookie('wiking_nonexistent', 'dflt')) == 'dflt'
        # The cookies set by JavaScript (lcg.Cookies) are URL encoded too.
        self._headers['Cookie'] = 'wiking_test=ka%C4%8Der%3B60'
        assert self._probe(lambda req: req.cookie('wiking_test')) == 'kačer;60'

    def test_uri(self):
        assert self._probe(lambda req: req.uri(), '/x/y?a=1') == '/x/y'
        assert self._probe(lambda req: req.unresolved_path, '/x/y') == ['x', 'y']
        # The URI is decoded, unlike the unparsed one, which also has the query.
        assert self._probe(lambda req: req.uri(), '/a%20b?x=1') == '/a b'
        assert self._probe(lambda req: req.unparsed_uri(), '/a%20b?x=1') == '/a%20b?x=1'

    def test_make_uri(self):
        assert self._probe(lambda req: req.make_uri('/x', a=1, b=2)) == '/x?a=1&b=2'
        # The URI is encoded, the arguments with None values are omitted.
        assert self._probe(lambda req: req.make_uri('/x y')) == '/x%20y'
        assert self._probe(lambda req: req.make_uri('/x', a='a b', b=None)) == '/x?a=a+b'
        # The first positional argument may be an anchor.
        assert self._probe(lambda req: req.make_uri('/x', 'anchor', ('a', 1))) == '/x?a=1#anchor'

    def test_server_uri(self):
        # The test requests pretend HTTPS on the standard port, see
        # '_make_environment()'.  The scheme of the returned URI is derived
        # from the port, not from the scheme of the request.
        assert self._probe(lambda req: (req.https(), req.port())) == (True, 443)
        assert self._probe(lambda req: req.server_uri()) == 'https://localhost'


class TestApplication(Test):
    """Test the basic request handling of the framework.

    The application (see 'Application' above) is as simple as it gets, so what
    is actually tested here is the framework -- request handling, error
    handling and the export of the resulting document.  No database is
    involved.

    """
    def test_document(self):
        response = self._get('/hello')
        assert 'Hello, world!' in response
        assert '<title>Hello' in response

    def test_request_parameters(self):
        assert 'Hello, Wiking!' in self._get('/hello?name=Wiking')

    def test_not_found(self):
        response = self._get('/nonexistent', status=404)
        assert 'Item Not Found' in response
        assert "The item '/nonexistent' does not exist on this server" in response

    def test_forbidden(self):
        assert 'Access Denied' in self._get('/secret', status=403)


def _define_module(name: str, source: str = '') -> types.ModuleType:
    """Define a Python module `name` from `source` for the resolver tests.

    The module is put into `sys.modules` (and into the namespace of its parent
    module, which becomes a package), so that it may be found by the resolver
    as if it was imported from a file.  Returns the module.

    """
    module = types.ModuleType(name)
    sys.modules[name] = module
    if '.' in name:
        parent_name, attribute = name.rsplit('.', 1)
        parent = sys.modules[parent_name]
        if not hasattr(parent, '__path__'):
            parent.__path__ = []
        setattr(parent, attribute, module)
    exec(source, module.__dict__)
    return module


def _resolver_examples():
    """Examples of naming Wiking modules (see `wiking.WikingResolver`).

    Let's have an e-shop with its web modules in the package 'eshop.web' -- the
    module `Cart` in its top level namespace and `Sales` in its module
    'reports'.  The modules get their names according to their location
    within the package:

    >>> _ = _define_module('eshop')
    >>> _ = _define_module('eshop.web', '''
    ... import wiking
    ... class Cart(wiking.Module):
    ...     pass
    ... ''')
    >>> _ = _define_module('eshop.web.reports', '''
    ... import wiking
    ... class Sales(wiking.Module):
    ...     pass
    ... ''')
    >>> resolver = wiking.cfg.resolver = wiking.WikingResolver(('eshop.web',))
    >>> resolver.name('Cart')
    'Cart'
    >>> resolver.name('reports.Sales')
    'reports.Sales'

    The name is the identity of the module returned by `Module.name`.  The
    full Python name of the class leads to the same module (and instance):

    >>> resolver.name('eshop.web.reports.Sales')
    'reports.Sales'
    >>> resolver.module('eshop.web.Cart') is resolver.module('Cart')
    True
    >>> resolver.module('Cart').name()
    'Cart'

    An extension (say for gift cards) providing an unrelated module of the
    same name is a conflict (the order of packages in `search_modules` doesn't
    matter):

    >>> _ = _define_module('giftcards', '''
    ... import wiking
    ... class Cart(wiking.Module):
    ...     pass
    ... ''')
    >>> resolver = wiking.cfg.resolver = wiking.WikingResolver(('eshop.web', 'giftcards'))
    >>> try:
    ...     resolver.name('Cart')
    ... except pytis.util.ResolverError as e:
    ...     print(e)
    Conflicting modules 'Cart': eshop.web.Cart, giftcards.Cart (use ...).

    A module replaces another module only explicitly.  An extension adding
    payments to the cart takes over its name, no matter where the replacing
    class is defined and what its class name is:

    >>> payments = _define_module('payments', '''
    ... import wiking, eshop.web
    ... @wiking.overrides(eshop.web.Cart)
    ... class PaymentCart(eshop.web.Cart):
    ...     pass
    ... ''')
    >>> resolver = wiking.cfg.resolver = wiking.WikingResolver(('eshop.web', 'payments'))
    >>> resolver.module_class('Cart') is payments.PaymentCart
    True
    >>> payments.PaymentCart.name()
    'Cart'
    >>> resolver.module('eshop.web.Cart') is resolver.module('payments.PaymentCart')
    True

    A Wiking module is created automatically for a Pytis specification, such
    as a specification of the back office of the e-shop (a Pytis wx
    application).  Its name is the name of the specification:

    >>> _ = _define_module('eshop.defs')
    >>> _ = _define_module('eshop.defs.billing', '''
    ... import pytis.presentation
    ... class Invoices(pytis.presentation.Specification):
    ...     title = 'Invoices'
    ... ''')
    >>> resolver = wiking.cfg.resolver = wiking.WikingResolver(('eshop.web', 'eshop.defs'))
    >>> invoices = resolver.module_class('billing.Invoices')
    >>> issubclass(invoices, wiking.DefaultModule), invoices.name()
    (True, 'billing.Invoices')

    Importing a class elsewhere doesn't change its name.  The name is given
    by the package where the class is defined:

    >>> _ = _define_module('eshop.web.checkout', 'from eshop.defs.billing import Invoices')
    >>> resolver = wiking.cfg.resolver = wiking.WikingResolver(('eshop.web', 'eshop.defs'))
    >>> resolver.name('checkout.Invoices')
    Traceback (most recent call last):
    ...
    pytis.util.resolver.ResolverError: Module 'checkout.Invoices' not found within eshop.web, ...
    >>> resolver.name('eshop.defs.billing.Invoices')
    'billing.Invoices'

    Wiking modules outside `search_modules` are only available by their full
    names, which are also their names:

    >>> resolver = wiking.cfg.resolver = wiking.WikingResolver(('eshop.defs',))
    >>> resolver.name('eshop.web.reports.Sales')
    'eshop.web.reports.Sales'
    >>> resolver.module('eshop.web.reports.Sales').name()
    'eshop.web.reports.Sales'

    """


@pytest.fixture
def _resolver_modules():
    # Remove the modules defined by '_define_module()' and the resolver after
    # the test, so that they don't affect other tests.
    modules = set(sys.modules)
    resolver = wiking.cfg.resolver
    yield
    wiking.cfg.resolver = resolver
    for name in set(sys.modules) - modules:
        del sys.modules[name]


class TestResolver:
    """Test naming and resolution of Wiking modules (see `wiking.WikingResolver`)."""

    @pytest.fixture(autouse=True)
    def modules(self, _resolver_modules):
        pass

    def _resolver(self, *search: str) -> wiking.WikingResolver:
        resolver = wiking.cfg.resolver = wiking.WikingResolver(search)
        return resolver

    def test_examples(self):
        finder = doctest.DocTestFinder()
        runner = doctest.DocTestRunner(optionflags=doctest.ELLIPSIS)
        for test in finder.find(_resolver_examples, globs=dict(globals())):
            runner.run(test)
        assert runner.failures == 0

    def test_names(self):
        _define_module('app', '''
import wiking
class Products(wiking.Module):
    pass
class _Helper(wiking.Module):
    pass
''')
        _define_module('app.admin', '''
import wiking
class Reports(wiking.Module):
    pass
''')
        _define_module('app.sub', '')
        _define_module('app.sub.inner', '''
import wiking
class Hidden(wiking.Module):
    pass
''')
        sys.modules['app.sub'].__path__ = []
        resolver = self._resolver('app')
        assert resolver.name('Products') == 'Products'
        assert resolver.name('admin.Reports') == 'admin.Reports'
        assert resolver.name('app.admin.Reports') == 'admin.Reports'
        # Private names and subpackages are not scanned (subpackages are
        # only available by full names unless named in 'search_modules').
        with pytest.raises(pytis.util.ResolverError):
            resolver.name('_Helper')
        assert resolver.name('app.sub.inner.Hidden') == 'app.sub.inner.Hidden'
        resolver = self._resolver('app', 'app.sub')
        assert resolver.name('inner.Hidden') == 'inner.Hidden'

    def test_unknown(self):
        _define_module('app', 'import wiking')
        resolver = self._resolver('app')
        for name in ('Unknown', 'app.Unknown', 'nonexistent.Module', 'app.wiking'):
            with pytest.raises(pytis.util.ResolverError):
                resolver.name(name)

    def test_instances(self):
        _define_module('app', '''
import wiking
class Products(wiking.Module):
    pass
''')
        app = sys.modules['app']
        resolver = self._resolver('app')
        products = resolver.module('Products')
        assert resolver.module('app.Products') is products
        assert resolver.module(app.Products) is products
        assert resolver.module_class(app.Products) is app.Products
        assert resolver.name(app.Products) == 'Products'
        resolver.clear()
        assert resolver.module('Products') is not products

    def test_override_chain(self):
        _define_module('base', '''
import wiking
class Users(wiking.Module):
    pass
''')
        _define_module('ext', '''
import wiking, base
@wiking.overrides(base.Users)
class Users(base.Users):
    pass
''')
        _define_module('app', '''
import wiking, ext
@wiking.overrides(ext.Users)
class AppUsers(wiking.Module):
    pass
''')
        app = sys.modules['app']
        for search in (('base', 'ext', 'app'), ('app', 'ext', 'base')):
            resolver = self._resolver(*search)
            assert resolver.module_class('Users') is app.AppUsers
            assert resolver.module_class('base.Users') is app.AppUsers
            assert resolver.module_class('ext.Users') is app.AppUsers
            assert app.AppUsers.name() == 'Users'
            assert sys.modules['base'].Users.name() == 'Users'
        # The replacement doesn't take effect when its package is not searched.
        resolver = self._resolver('base', 'ext')
        assert resolver.module_class('Users') is sys.modules['ext'].Users

    def test_override_errors(self):
        _define_module('base', '''
import wiking
class Users(wiking.Module):
    pass
''')
        _define_module('one', '''
import wiking, base
@wiking.overrides(base.Users)
class Users(base.Users):
    pass
''')
        _define_module('two', '''
import wiking, base
@wiking.overrides(base.Users)
class Users(base.Users):
    pass
''')
        # Two independent replacements of the same module.
        with pytest.raises(pytis.util.ResolverError):
            self._resolver('base', 'one', 'two').name('Users')
        # The replaced module is not available.
        with pytest.raises(pytis.util.ResolverError):
            self._resolver('one').name('Users')
        # Deriving without the decorator replaces nothing.
        _define_module('three', '''
import base
class Users(base.Users):
    pass
''')
        resolver = self._resolver('base', 'three')
        for name in ('Users', 'base.Users', 'three.Users'):
            with pytest.raises(pytis.util.ResolverError):
                resolver.name(name)

    def test_specifications(self):
        _define_module('specs', '')
        _define_module('specs.billing', '''
import pytis.presentation
class Invoices(pytis.presentation.Specification):
    title = 'Invoices'
class Customers(pytis.presentation.Specification):
    title = 'Customers'
''')
        _define_module('web', '''
import wiking, specs.billing
@wiking.overrides(wiking.DefaultModule)
class DefaultModule(wiking.DefaultModule):
    pass
@wiking.overrides(specs.billing.Customers)
class Customers(DefaultModule):
    class Spec(wiking.Specification, specs.billing.Customers):
        pass
''')
        web = sys.modules['web']
        resolver = self._resolver('wiking', 'specs', 'web')
        invoices = resolver.module_class('billing.Invoices')
        assert issubclass(invoices, web.DefaultModule)
        assert issubclass(invoices.Spec, sys.modules['specs.billing'].Invoices)
        assert invoices.name() == 'billing.Invoices'
        assert resolver.module_class('specs.billing.Invoices') is invoices
        assert resolver.module_class('billing.Customers') is web.Customers
        assert web.Customers.name() == 'billing.Customers'
        # Specifications outside 'search_modules' are not published.
        resolver = self._resolver('wiking')
        with pytest.raises(pytis.util.ResolverError):
            resolver.name('specs.billing.Invoices')

    def test_modules(self):
        _define_module('one', '''
import wiking
class Products(wiking.Module):
    pass
class Orders(wiking.Module):
    pass
''')
        _define_module('two', '''
import wiking
class Products(wiking.Module):
    pass
''')
        resolver = self._resolver('one', 'two')
        assert resolver.modules() == [sys.modules['one'].Orders]
