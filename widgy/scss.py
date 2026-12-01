"""
SCSS compilation for Widgy, built on libsass.

This replaces django-pyscss.  It keeps the conventions Widgy's stylesheets
(and stylesheets written against Widgy) rely on:

* ``@import`` is resolved through Django's staticfiles.  A leading slash means
  "relative to the static root" (``@import "/widgy/css/widgy_common.scss"``),
  anything else is relative to the importing file.
* ``inline-image("path/in/static.png")`` embeds a static file as a data URI.

To use it with django-compressor::

    COMPRESS_PRECOMPILERS = (
        ('text/x-scss', 'widgy.scss.ScssFilter'),
    )
"""
import base64
import logging
import mimetypes
import posixpath

import sass

from compressor.filters import FilterBase
from django.conf import settings
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage


logger = logging.getLogger(__name__)

# The name libsass gives to source that was passed in as a string.
STDIN = 'stdin'


def read_static_file(path):
    """
    Returns the bytes of a static file, or None if there is no such file.

    The staticfiles finders are consulted first.  If they come up empty (for
    example when the code is deployed without its package data),
    collectstatic is assumed to have been run, and the staticfiles storage is
    used.
    """
    path = posixpath.normpath(path).lstrip('/')
    if path.startswith('..'):
        return None

    found = finders.find(path)
    if found:
        with open(found, 'rb') as f:
            return f.read()

    try:
        if staticfiles_storage.exists(path):
            with staticfiles_storage.open(path) as f:
                return f.read()
    except (OSError, ValueError):
        # ValueError is what ManifestStaticFilesStorage raises for files
        # missing from its manifest.
        pass
    return None


def _import_candidates(path):
    directory, name = posixpath.split(path)
    if name.endswith('.scss'):
        names = [name, '_' + name]
    else:
        names = [name + '.scss', '_' + name + '.scss', name]
    return [posixpath.join(directory, n) for n in names]


def _make_importer(filename):
    """
    Builds a libsass importer that looks imports up in staticfiles.
    `filename` is the static path of the stylesheet being compiled, used to
    resolve its relative imports.
    """
    def importer(path, prev):
        if '://' in path or path.startswith('//') or path.endswith('.css'):
            # Not ours, libsass turns these into plain CSS @imports.
            return None

        if path.startswith('/'):
            target = path
        else:
            origin = (filename or '') if prev == STDIN else prev
            target = posixpath.join(posixpath.dirname(origin), path)
        target = posixpath.normpath(target).lstrip('/')

        for candidate in _import_candidates(target):
            content = read_static_file(candidate)
            if content is not None:
                # The name returned here is what libsass passes back as
                # `prev` for the imports of the imported file.
                return [(candidate, content.decode('utf-8-sig'))]
        # Let libsass report the missing import.
        return None
    return importer


def inline_image(path):
    """
    The Compass ``inline-image`` function: embeds a static file as a data URI.
    """
    path = str(path).lstrip('/')
    content = read_static_file(path)
    if content is None:
        # Like Compass/pyScss, don't fail the whole stylesheet for a missing
        # image.
        logger.warning("inline-image: static file not found: %s", path)
        return 'url("%s")' % posixpath.join(settings.STATIC_URL, path)
    mime_type = mimetypes.guess_type(path)[0] or 'application/octet-stream'
    return 'url(data:%s;base64,%s)' % (
        mime_type, base64.b64encode(content).decode('ascii'))


CUSTOM_FUNCTIONS = {
    'inline-image': inline_image,
}


def compile_string(source, filename=None):
    """
    Compiles SCSS source to CSS.  `filename` is the path of the source inside
    the static files (``widgy/css/widgy.scss``), it is needed to resolve
    relative imports.
    """
    if filename:
        filename = filename.lstrip('/')
    if not source.strip():
        # libsass refuses to compile an empty string.
        return ''
    return sass.compile(
        string=source,
        importers=[(0, _make_importer(filename))],
        custom_functions=CUSTOM_FUNCTIONS,
    )


def compile_file(filename):
    """
    Compiles an SCSS static file, like ``/widgy/page_builder/html.scss``, to
    CSS.
    """
    content = read_static_file(filename)
    if content is None:
        raise FileNotFoundError("SCSS file not found in static files: %s" % filename)
    return compile_string(content.decode('utf-8-sig'), filename=filename)


class ScssFilter(FilterBase):
    """
    django-compressor precompiler for ``text/x-scss``.
    """
    def __init__(self, content, attrs=None, filter_type=None, filename=None, **kwargs):
        super().__init__(content, attrs=attrs, filter_type=filter_type,
                         filename=filename, **kwargs)
        # A <link> tag has an href, which tells where in the static files the
        # stylesheet lives.  A <style> tag is inline SCSS, its relative
        # imports are resolved from the static root.
        href = (attrs or {}).get('href')
        if href and href.startswith(settings.STATIC_URL):
            self.static_path = href[len(settings.STATIC_URL):].split('?')[0]
        else:
            self.static_path = None

    def input(self, **kwargs):
        return compile_string(self.content, filename=self.static_path)
