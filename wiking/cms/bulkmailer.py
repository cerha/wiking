# -*- coding: utf-8 -*-
#
# Copyright (C) 2009, 2011, 2012 OUI Technology Ltd.
# Copyright (C) 2019-2026 Tomáš Cerha <cerha@truecode.cz>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""Send the bulk e-mails stored in the table 'cms_email_spool'.

The bulk e-mails are written by the CMS administrators (module 'EmailSpool')
and only stored in the database.  They are sent by the command 'bulkmailer',
which is to be run periodically (by cron or by a systemd timer):

  bulkmailer [--config FILE] DATABASE

DATABASE is the name of the Wiking CMS database and FILE is the configuration
file of the site (the same as given to the web server in 'wiking.config_file'),
which determines how the e-mails are sent (the options 'smtp_*').  The
command must run under a user having sufficient permissions to modify the table
(the same as the user of the web server).

Each e-mail is sent to all enabled users (or the members of its recipient role)
and a report listing the failed recipients is sent to its sender.  The e-mails
being sent are marked by the process id of the command, so that they are not
sent twice by commands running concurrently.  The e-mails of a command which
didn't finish (its process no longer exists) are sent again by the next one.

"""

import argparse
import os

import lcg
import psycopg2

import wiking

_ = lcg.TranslatableTextFactory('wiking-cms')


def _process_exists(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # The process exists, but belongs to another user.
        return True
    return True


def _release_abandoned(connection):
    # Unmark the e-mails of the commands which didn't finish.
    cursor = connection.cursor()
    cursor.execute("select distinct pid from cms_email_spool "
                   "where pid is not null and not finished")
    dead = [pid for pid, in cursor.fetchall() if not _process_exists(pid)]
    if dead:
        cursor.execute("update cms_email_spool set pid = null "
                       "where pid = any(%s) and not finished", (dead,))
    connection.commit()


def _send(connection, sender_address, role_id, subject, content):
    cursor = connection.cursor()
    if role_id:
        cursor.execute("select email, lang from users join role_members using (uid) "
                       "where state = 'enabled' and role_id = %s", (role_id,))
    else:
        cursor.execute("select email, lang from users where state = 'enabled'")
    recipients = cursor.fetchall()
    connection.commit()
    failures = []
    for email, lang in recipients:
        try:
            error = wiking.send_mail(email, subject, content, lang=lang, sender=sender_address)
        except Exception as e:
            error = str(e)
        if error:
            failures.append((email, error))
    print("Sent %d of %d e-mails '%s'." % (len(recipients) - len(failures),
                                           len(recipients), subject))
    report = _("%d e-mails sent.", len(recipients) - len(failures))
    if failures:
        report += ('\n\n' + _("Failures:") + '\n\n' +
                   ''.join('%s: %s\n' % failure for failure in failures))
    wiking.send_mail(sender_address, _("Bulk mail report: %s", subject), report,
                     sender=sender_address)


def run(database, config_file=None):
    """Send the pending bulk e-mails stored in given database.

    Arguments:
      database -- name of the Wiking CMS database as a string.
      config_file -- path to the Wiking configuration file as a string or
        None to use the default configuration.

    """
    if config_file:
        wiking.cfg.user_config_file = config_file
    connection = psycopg2.connect(database=database)
    try:
        _release_abandoned(connection)
        pid = os.getpid()
        cursor = connection.cursor()
        cursor.execute("update cms_email_spool set pid = %s "
                       "where pid is null and not finished "
                       "returning id, sender_address, role_id, subject, content", (pid,))
        emails = sorted(cursor.fetchall())
        connection.commit()
        for id, sender_address, role_id, subject, content in emails:
            _send(connection, sender_address, role_id, subject, content)
            cursor.execute("update cms_email_spool set pid = null, finished = true "
                           "where id = %s", (id,))
            connection.commit()
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(
        prog='bulkmailer',
        description="Send the bulk e-mails stored in a Wiking CMS database.",
    )
    parser.add_argument('--config', metavar='FILE',
                        help="Wiking configuration file of the site")
    parser.add_argument('database', help="name of the Wiking CMS database")
    args = parser.parse_args()
    run(args.database, config_file=args.config)


if __name__ == '__main__':
    main()
