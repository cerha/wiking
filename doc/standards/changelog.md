Changelog rules
===============

User visible changes are recorded in [`changelog.md`](../../changelog.md) in
the root of the repository, following the
[changelog rules of Pytis](https://github.com/cerha/pytis/blob/master/doc/standards/changelog.md).
This document only adds or overrides the rules specific to Wiking.

**Audience**

- The users of the sites built on Wiking or Wiking CMS, the administrators of
  Wiking CMS sites and the developers of Wiking applications.

**Subsections**

- Subsections by audience, in this order:
  - `### User interface` -- changes visible to the users of any site built
    on Wiking or Wiking CMS (no matter which of the two),
  - `### Wiking CMS` -- changes visible to the administrators of Wiking CMS
    sites (CMS features, management interface, database migrations),
  - `### Development` -- API, configuration options, deployment and
    dependencies.  The entries are particularly brief.
- The section `### User interface` ends with the subsection
  `#### Accessibility` listing all changes related to accessibility, also
  those of the CMS management interface.  These changes are not repeated
  elsewhere.

**Dependencies**

- LCG and Pytis are developed together with Wiking.  Their changes visible to
  the users of Wiking sites or CMS administrators are recorded in
  `### User interface` or `### Wiking CMS`, marked by "(LCG)" or "(Pytis)".
- Raised minimal versions of LCG and Pytis are recorded in `### Development`
  ("Requires LCG 0.9.0 and Pytis 1.3.1.").
- Pytis is not distributed on PyPI, so its required version can not be
  declared in `pyproject.toml`.  It is still recorded in the changelog.
- Releases go in the order LCG, Pytis, Wiking.
