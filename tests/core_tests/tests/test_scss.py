import re

from django.contrib.staticfiles import finders
from django.template import Context, Template
from django.test import TestCase
from django.test.utils import override_settings

from django_libsass import compile as sass_compile

from widgy.contrib.page_builder.forms import scss_compile


def compile_static(path):
    return sass_compile(filename=finders.find(path))


class TestScssCompilation(TestCase):
    def test_import_from_static_root(self):
        css = sass_compile(
            string='@import "widgy/css/widgy_common"; a { color: $blue; }')
        self.assertIn('#309BBF', css)

    def test_icons_use_static_url(self):
        css = compile_static('widgy/css/widgy.scss')
        self.assertIn('.widgy', css)
        # %loading
        self.assertIn('url(/static/widgy/image/loading.gif)', css)

    def test_widgy_stylesheets_compile(self):
        stylesheets = [
            'widgy/css/widgy.scss',
            'widgy/css/history.scss',
            'widgy/css/layout_select.scss',
            'widgy/css/popup.scss',
            'widgy/css/unapproved_commits.scss',
            'widgy/mixins/tabbed.admin.scss',
        ]
        for stylesheet in stylesheets:
            with self.subTest(stylesheet):
                self.assertTrue(compile_static(stylesheet).strip())

    def test_widget_stylesheets_compile(self):
        from tests.core_tests.widgy_config import widgy_site

        stylesheets = widgy_site.scss_files + widgy_site.admin_scss_files
        self.assertTrue(stylesheets)
        for stylesheet in stylesheets:
            with self.subTest(stylesheet):
                self.assertTrue(finders.find(stylesheet))
                css = compile_static(stylesheet)
                # every icon exists
                for url in re.findall(r'url\(/static/([^)]+)\)', css):
                    self.assertTrue(finders.find(url), url)

    def test_ckeditor_contents_css(self):
        self.assertTrue(scss_compile('/widgy/page_builder/html.scss').strip())
        with self.assertRaises(FileNotFoundError):
            scss_compile('/widgy/css/does_not_exist.scss')


@override_settings(
    COMPRESS_ENABLED=True,
    COMPRESS_PRECOMPILERS=(('text/x-scss', 'django_libsass.SassCompiler'),),
)
class TestSassCompiler(TestCase):
    def render(self, template):
        return Template('{% load compress static %}' + template).render(Context())

    def test_link(self):
        html = self.render('''
            {% compress css inline %}
            <link type="text/x-scss" rel="stylesheet" href="{% static 'widgy/css/popup.scss' %}">
            {% endcompress %}
        ''')
        # popup.scss has a relative import of widgy_common.scss, and uses its
        # variables.
        self.assertIn('<style', html)
        self.assertNotIn('@import', html)
        self.assertNotIn('$', html)

    def test_inline(self):
        html = self.render('''
            {% compress css inline %}
            <style type="text/x-scss">
              @import "widgy/css/widgy_common";
              a { color: $blue; }
            </style>
            {% endcompress %}
        ''')
        self.assertIn('#309BBF', html)

    def test_empty(self):
        html = self.render('''
            {% compress css inline %}
            <link type="text/x-scss" rel="stylesheet" href="{% static 'widgy/core_tests/admin.scss' %}">
            {% endcompress %}
        ''')
        self.assertNotIn('<link', html)
