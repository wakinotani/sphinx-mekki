========================================================================
sphinx-mekki
========================================================================

A `Sphinx <https://www.sphinx-doc.org>`_ extension to embed images, download files, CSSs, and JSs into a single HTML file.

Installation
========================================================================

You are able to install ``sphinx-mekki`` with ``pip``.

.. code-block:: shell

   pip install sphinx-mekki

Usage
========================================================================

You must add ``sphinx_mekki`` to your extensions list in your ``conf.py``.

.. code-block:: python

   extensions = [... , "sphinx_mekki", ...]

You are optionally able to change the html_theme to ``mekki`` in the ``conf.py`` to generate simple HTML files with minimal dependency on other pages. (Hopefully, this extension should work with any HTML theme that complies with Sphinx.)

.. code-block:: python

   html_theme = "mekki"

Since version 0.10.0, the ``mekki`` theme is provided by the separate `mekki <https://github.com/wakinotani/mekki>`_ package, which is installed automatically as a dependency of ``sphinx-mekki``. The theme can also be used on its own without this extension.

Sidebar
========================================================================

Each page is meant to be used on its own, without links to the other pages.
So, since version 0.10.0, the sidebar holds only the table of
contents of the page itself, and it is shown on every page, even on a page
with only its title. The global table of contents, the previous/next links,
the source link and the search box are not shown.

This is done by setting ``html_sidebars`` to:

.. code-block:: python

   html_sidebars = {"**": ["mekki_localtoc.html"]}

``mekki_localtoc.html`` comes with ``sphinx-mekki``. It is Sphinx's
``localtoc.html`` without the "Table of Contents" heading, which links to the
root document. If your ``conf.py`` sets ``html_sidebars``, that is used
instead.

With the ``mekki`` theme, only the logo is shown at the top of the sidebar,
without the project title, and it links to the top of the page; there are
no related (navigation) bars. This is done by setting these theme options,
unless your ``html_theme_options`` sets them:

.. code-block:: python

   html_theme_options = {"logo_link": "top", "show_sidebar_title": "false", "relbar": "false"}

With other themes, the logo and the title are left as the theme shows them,
and still link to the root document.

The logo of the dark color scheme of ``mekki`` (its ``logo_dark`` option) is
embedded as well.

Enjoy writing docs!
