# Notes on attempting to upgrade to Python and Django

## Initial Premise

I thought we'd be able to go straight to Django 5.2 and Python 3.14,
but we're currently stuck at Django 4.2 and Python 3.12, pending
updates of the Mezzanine dependency.

The steps to success should look like:

1. Have python3.12 available
2. Create a virtual environment
3. Install packages from pyproject.toml
4. `pytest` or `make test`
5. Run the demo site: `python manage.py runserver` (admin login
   demo:demo)

## Post-upgrade cleanups and questions

* The Github action recipe now installs everything (including Django
  and the widgy project itself) from the requirements-test.txt
  file. Because Django is installed from there, the strategy.matrix
  Django version setting is currently a no-op. When we re-add multiple
  Django versions into the matrix the Django dependency may have to be
  broken back out of the requirements file.
* Correlary to the above: tox was originally used to replicate
  Github's multi-version testing in the local environment. Since we
  don't currently support multiple versions, and it could be a while
  before we do, the tox setup has been removed pending future
  re-evaluation.
* This package is supposed to be installable with optional extras
  (like "django-widgy[django-filer]", etc) but I'm not sure that
  actually works right now.
* Mezzanine.generic requires django-contrib-comments, but doesn't
  declare it as a dependency. Neither django-widgy nor
  django-widgy-blog make use of mezzanine.generic, but the
  django-widgy demo site does, so that's why it shows up there.
* Mezzanine/Grapelli have outdated admin templates and styles, so
  there is a bit of stylistic monkeypatching in here that can be
  removed when those packages are updated. Specifically
  widgy_mezzanine/admin_layout.css and references.
* SCSS used to be compiled by pyScss (through django-pyscss), which
  only works on Python 3.12 when installed from its git repository,
  and that can't be a dependency of a released package. It is now
  compiled by the `libsass` Python package, with the Django
  integration (staticfiles imports, the `static()` function, the
  django-compressor filter) coming from `django-libsass`. libsass
  itself is
  deprecated in favor of dart sass, so this is a stopgap for a year or
  so: either until a Python wrapper for dart sass matures, or we move
  sass compilation to the build step with the dart sass npm package
  (that work is in the dart_sass branch).
