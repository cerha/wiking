/* -*- coding: utf-8 -*-
 *
 * Copyright (C) 2008-2018 OUI Technology Ltd.
 * Copyright (C) 2019-2026 Tomáš Cerha <cerha@truecode.cz>
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

/* eslint no-unused-vars: 0 */
/* global $, lcg, wiking */

"use strict"

window.wiking = {
    handler: null,
    _: lcg.gettext('wiking'),
}

wiking.Handler = class extends lcg.KeyHandler {
    // This class is instantiated within the page onload handler.  It is the
    // main javascript interface of a Wiking application.  It creates
    // instances of other javascript classes to handle menus etc if the
    // relevant HTML objects exist..

    constructor() {
        // Constructor (called on page load).
        super()

        // Set up global key handler.
        $(document).on('keydown', this._on_key_down.bind(this))

        // Update the information about browser's timezone in the cookie to let
        // the server know what is the user's time zone.  The problem is that
        // this information will not be available on the very first request, so
        // the times will show in UTC on the first request and in the users
        // time zone on upcomming request, which may be confusing.  It is also
        // not 100% accurate as we don't detect the DST change dates and let
        // the server decide what the DST change dates most likely are.
        // TODO: Maybe use http://www.pageloom.com/automatic-timezone-detection-with-javascript
        let summer_date = new Date(Date.UTC(2005, 6, 30, 0, 0, 0, 0))
        let summer_offset = -summer_date.getTimezoneOffset()
        let winter_date = new Date(Date.UTC(2005, 12, 30, 0, 0, 0, 0))
        let winter_offset = -winter_date.getTimezoneOffset()
        lcg.cookies.set('wiking_tz_offsets', summer_offset + ';' + winter_offset)

        // Move the focus to the main heading, so that screen reader users start at
        // the page content instead of having to pass the parts repeated on every
        // page (see the Navigation chapter of the user documentation).  Messages
        // follow right after the heading, so they are not skipped by this.  Don't
        // do it when the URL points to an anchor within the page or when the page
        // wants to focus another element itself (such as a form control which
        // reloaded the page, see lcg.initial_focus()).
        //
        // Neither is it done when the browser restored a scroll position (on
        // reload or when returning back to the page), because the user continues
        // where they left off rather than starting to read the page.
        //
        // The heading doesn't appear focused until the user starts navigating by
        // keyboard (see lcg.initial_focus()).
        //
        // The page may designate the element to be focused by the 'autofocus'
        // attribute instead of the heading, such as the login name field of the
        // login dialog or the confirmation button of a confirmation dialog.  The
        // browser focuses it already when loading the page, so it is focused once
        // more (unless the user moved the focus meanwhile) for the screen reader
        // to announce it (see below).
        //
        // The focus is moved with a delay, because VoiceOver in Safari ignores
        // the focus moved before it finishes processing the loaded page and
        // starts at the beginning of the page.  The conditions are evaluated
        // after the delay, as the focus may have been moved meanwhile.
        setTimeout(() => {
            let autofocus = document.querySelector('[autofocus]')
            let heading = document.getElementById('main-heading')
            let unfocused = !document.activeElement || document.activeElement === document.body
            if (autofocus) {
                if (document.activeElement === autofocus) {
                    autofocus.blur()
                    lcg.initial_focus(autofocus)
                } else if (unfocused) {
                    lcg.initial_focus(autofocus)
                }
            } else if (heading && window.scrollY === 0 && !self.location.hash && unfocused) {
                lcg.initial_focus(heading)
            }
        }, 500)

        // Use smooth scrolling for in-page links.
        $('a[href*="#"]').each((i, element) => {
            let link = $(element)
            if (link.closest('.foldable-tree-widget').length == 0) {
                let href = $(element).attr('href')
                let uri = href.substr(0, href.indexOf('#'))
                if (uri === '' || uri === self.location.pathname) {
                    let anchor = href.substr(href.indexOf('#') + 1)
                    if (anchor) {
                        let target = $('#' + anchor.replace(/\./g, '\\.'))
                    if (!target.length) {
                        target = $('a[name=' + anchor + ']')
                    }
                        if (target.length && !target.hasClass('notebook-page')) {
                            link.on('click', function(event) {
                                $('html,body').animate({scrollTop: target.offset().top}, 300);
                                return false
                            })
                        }
                    }
                }
            }
        })

        // These links have role='button' so they should behave like buttons (invoke on Space).
        $('a.login-button, .maximized-mode-control a').on('keydown', event => {
            if (this._event_key(event) === 'Space') {
                self.location = $(event.target).attr('href')
                return false
            }
        })

        $('.login-control .password-expiration-warning, .login-control .ctrl-icon')
            .on('click', event => {
                let info = $(event.target).closest('.login-control').find('.password-expiration-warning .info')
                if (!info.is(':visible')) {
                    info.show()
                    this._dismiss_handler = e => {
                        info.hide()
                        $(document).off('click', this._dismiss_handler)
                        return false
                    }
                    $(document).on('click', this._dismiss_handler)
                }
                return false
            })

        wiking.handler = this
    }

    _define_keymap() {
        // None of the shortcuts defined here are essential.  Most users
        // will not know about them, but they may improve the experience
        // for "expert" screen reader users.
        return {
            'Ctrl-Shift-m': this._cmd_menu,
            // These shortcuts (up/down) don't work on Windows, but make
            // a pleasant convenience on Linux and Mac OS.
            'Ctrl-Shift-Up': this._cmd_top_controls,
            'Ctrl-Shift-Down': this._cmd_notebook,
        }
    }

    _cmd_menu(event, element) {
        // Move focus to the current item of the main menu.  Not to the submenu,
        // which is hidden from assistive technologies (it only duplicates the
        // dropdown of the current main menu item).
        let menu = $('#menu .foldable-tree-widget')
        if (menu.length) {
            lcg.widget_instance(menu).focus()
        }
    }

    _cmd_top_controls(event, element) {
        // Move focus to the top bar.
        let controls = $('#top-controls')
        if (controls.length) {
            let item = controls.find('a, [tabindex=0]').first()
            if (item.length) {
                item.focus()
            }
        }
    }

    _cmd_notebook(event, element) {
        // Move focus to the first Notebook widget on the page.
        let nb = $('div.notebook-widget').first()
        if (nb.length) {
            let item = $('#' + nb.attr('aria-activedescendant'))
            this._set_focus(item)
        }
    }

}


wiking.MainMenu = class extends lcg.FoldableTree {
    /* The Wiking main menu behaves as a horizontal menu bar on wide screens
     * and degrades to a vertical foldable tree on narrow screens.  The
     * parent class behavior applies in vertical mode, while different rules
     * apply in horizontal mode for the top level menu items (the submenus
     * appear as dropdowns with separate foldable trees inside them).
     */

    // The top level items are plain links presented as a horizontal menu bar, so
    // they are left in the tab order as they are (the items of their dropdowns are
    // not displayed until the dropdown is open).
    static _MANAGE_TABINDEX = false

    constructor(element_id, toggle_button_tooltip) {
        super(element_id, toggle_button_tooltip)
        this._menu_button = this.element.parent().find('.menu-button')
            .attr('role', 'button')
            .attr('aria-expanded', 'false')
            .on('click', this._on_toggle_main_menu.bind(this))
            .on('keydown', event => {
                // A div with the role 'button' doesn't fire 'click' on its own.
                let key = this._event_key(event)
                if (key === 'Enter' || key === 'Space') {
                    event.preventDefault()
                    event.stopPropagation()
                    this._on_toggle_main_menu(event)
                }
            })
        this.element.addClass('collapsed')
            .attr('role', 'presentation')
    }

    _init_item(item, prev, parent) {
        super._init_item(item, prev, parent)
        let li = item.closest('li')
        if (li.parent().hasClass('level-1')) {
            // The attribute 'aria-selected' is not allowed on a pure link element
            // (see _init_items() for a reason why we are using pure links), so we
            // unset 'aria-selected' to be standards compliant (the attribute is
            // allowed only for certain ARIA roles).  The question is how to announce
            // the current main menu item to the screen reader user.
            item.attr('role', null)
            item.attr('aria-selected', null)
            if (li.hasClass('foldable')) {
                this._update_item(item, false)
            }
        }
    }

    _init_items(ul, parent) {
        let items = super._init_items(ul, parent)
        if (ul.hasClass('level-1')) {
            // By setting the role to 'menubar', the menubar becomes an "item"
            // in the surrounding 'navigation' element.  This disturbs VoiceOver
            // presentation and requires the user to go through two elements
            // (first "navigation, one item" and second "menubar n items")
            // where the first is redundant and misleading.  When the role is
            // left unset, the menu items become items of the 'navigation'.
            // Their number is announced correctly and they can be navigated
            // easily.
            ul.attr('role', 'presentation')
        } else if (ul.hasClass('level-2')) {
            ul.attr('role', 'group')
            ul.attr('aria-hidden', 'true')
        }
        return items
    }

    _on_toggle_main_menu(event) {
        if (!this.element.hasClass('expanded')) {
            this._open_main_menu(this.items[0])
        } else {
            this._close_main_menu()
        }
    }

    _open_main_menu(item) {
        // Open the menu hidden behind the menu button and focus given item.
        let menu = this.element
        menu.css({display: 'none'})
        menu.addClass('expanded')
        menu.slideDown({
            duration: 300,
            complete: () => {
                this._menu_button.attr('aria-expanded', 'true')
                this._set_focus(item)
            }
        })
    }

    _close_main_menu() {
        let menu = this.element
        menu.slideUp({
            duration: 300,
            complete: () => {
                menu.removeClass('expanded')
                menu.attr('style', null)
                this._menu_button.attr('aria-expanded', 'false')
            },
        })
    }

    _collapsed_to_button() {
        // Return true if the menu is hidden behind the menu button (narrow screen).
        return this._menu_button.css('display') !== 'none'
    }

    _horizontal(item) {
        /* Return true if given item is a top level item and the menu is currently
         * in the horizontal menu bar mode (see class documentation for details). */
        return item.closest('ul').hasClass('level-1') && !this._collapsed_to_button()
    }

    focus() {
        // Expand the path to the current item, including the dropdown of its top
        // level item (wide screen) or the whole menu (narrow screen) and move the
        // focus to it.  The focus is moved after the menu finishes opening.
        let item = this._selected_item()
        if (item) {
            this._expand_item(item)
            if (this._collapsed_to_button() && !this.element.hasClass('expanded')) {
                this._open_main_menu(item)
            } else {
                this._set_focus(item)
            }
        }
    }

    _on_item_click(event, item) {
        if (this._horizontal(item)) {
            this._cmd_activate(event, item)
            return false
        } else {
            return super._on_item_click(event, item)
        }
    }

    _cmd_activate(event, item) {
        let li = item.closest('li')
        //console.log('--', this._horizontal(item), li.hasClass('foldable'))
        if (this._horizontal(item) && li.hasClass('foldable')) {
            let dropdown = li.children('ul')
            if (dropdown.length && dropdown.css('display') === 'none') {
                this._expand_item(item)
                return
            }
        }
        super._cmd_activate(event, item)
    }

    _expand_item(item, recourse) {
        let li = item.closest('li')
        if (this._horizontal(item) && !li.hasClass('expanded')) {
            this.items.forEach(x => {
                if (x.closest('li').hasClass('expanded')) {
                    this._collapse_item(x)
                }
            })
            let dropdown = li.children('ul')
            // Setting min-width solves two problems.  A. the dropdown looks visually
            // odd when narrower than the item.  B. the dropdown width flickers when
            // hovering over its widest item.  The dropdown is either exactly as wide
            // as the item (with a square top right corner aligned with the item's
            // edge) or noticeably wider (its rounded corner would otherwise make a
            // small notch under the item).
            // Also resetting the style here prevents messy final state when
            // clicking too fast so that the slideDown effects overlap.
            dropdown.css({minWidth: ''})
            let itemWidth = item.outerWidth()
            let dropdownWidth = dropdown.width() + 10
            let flush = dropdownWidth <= itemWidth
            li.toggleClass('flush-dropdown', flush)
            dropdown.css({
                minWidth: (flush ? itemWidth : Math.max(itemWidth + 10, dropdownWidth)) + 'px',
                borderTopRightRadius: flush ? 0 : '',
                boxSizing: 'border-box',
                display: 'none'
            })
            li.removeClass('collapsed')
            li.addClass('expanded')
            /* The current item has the class 'expanded' to work well in vertical mode
               (on narrow screen), but it must be hidden even in the expanded state by
               the CSS when in horizontal mode (on a wide screen) because the submenu
               is a drop-down there.  The class
               'script-expanded' works around this.
             */
            li.addClass('script-expanded')
            this._update_item(item, true)
            dropdown.slideDown({duration: 250})
            this._on_touchstart = function (event) { this._touch_moved = false }.bind(this)
            this._on_touchmove = function (event) { this._touch_moved = true }.bind(this)
            this._on_touchend = function (event) {
                if (!this._touch_moved) {
                    this._on_click(event)
                }
            }.bind(this)
            this._on_click = event => {
                let element = $(event.target);
                if (!element.closest('ul.level-2').is(dropdown) &&
                    !element.closest('ul.level-1 > li').is(li)) {
                    this._collapse_item(item)
                    return false
                }
            }
            $(document)
                .on('click', this._on_click)
                .on('touchstart', this._on_touchstart)
                .on('touchmove', this._on_touchmove)
                .on('touchend', this._on_touchend)
            return true
        }
        return super._expand_item(item, recourse)
    }

    _collapse_item(item) {
        if (item.closest('ul').hasClass('level-1')) {
            $(document)
                .off('click', this._on_click)
                .off('touchstart', this._on_touchstart)
                .off('touchmove', this._on_touchmove)
                .off('touchend', this._on_touchend)
        }
        super._collapse_item(item)
        item.closest('li').removeClass('script-expanded')
    }

    _cmd_quit(event, item) {
        // Leave the menu to the main content of the page.  Collapse the expanded
        // top level items (the dropdowns on a wide screen) and close the menu on
        // a narrow screen, so that it appears as before entering it.
        this.items.forEach(x => {
            if (x.closest('li').hasClass('expanded')) {
                this._collapse_item(x)
            }
        })
        if (this._collapsed_to_button() && this.element.hasClass('expanded')) {
            this._close_main_menu()
        }
        this._set_focus($('#main-heading'))
    }

}

wiking.ViewerFrame = class {
    /* Iframe displaying the content of a binding (see 'PytisModule._viewer_content()').
     *
     * The iframe is only created once the element is displayed (when the
     * notebook tab containing it is activated for the first time), so that the
     * document is not loaded until needed.  If 'fit' is true, the iframe
     * height follows the height of the displayed document (only possible for
     * documents of the same origin).
     */
    constructor(element_id, uri, title, fit) {
        const element = $('#' + element_id)
        const load = () => {
            const iframe = $('<iframe>', {src: uri, title: title})
            if (fit) {
                iframe.on('load', () => this._fit(iframe[0]))
            }
            element.empty().append(iframe)
        }
        const page = element.closest('.notebook-widget > section')
        if (page.length) {
            lcg.Notebook.on_activation(page, load)
        } else {
            load()
        }
    }

    _fit(iframe) {
        const doc = iframe.contentDocument // Null for documents of other origins.
        if (doc && doc.documentElement) {
            const fit = () => {
                iframe.style.height = doc.documentElement.offsetHeight + 'px'
            }
            new ResizeObserver(fit).observe(doc.documentElement)
            fit()
        }
    }
}
