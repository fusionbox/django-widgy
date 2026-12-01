import sass

from django.contrib.staticfiles import finders
from django.template import Context, Template
from django.test import TestCase
from django.test.utils import override_settings

from widgy import scss


class TestScssCompilation(TestCase):
    def test_absolute_import_is_resolved_from_static_root(self):
        css = scss.compile_string(
            '@import "/widgy/css/widgy_common.scss"; a { color: $blue; }')
        self.assertIn('#309BBF', css)

    def test_import_without_extension(self):
        css = scss.compile_string(
            '@import "/widgy/css/widgy_common"; a { color: $blue; }')
        self.assertIn('#309BBF', css)

    def test_relative_import_is_resolved_from_the_importing_file(self):
        source = '@import "widgy_common.scss"; a { color: $blue; }'
        css = scss.compile_string(source, filename='widgy/css/test.scss')
        self.assertIn('#309BBF', css)
        # widgy_common.scss is not in widgy/mixins/
        with self.assertRaises(sass.CompileError):
            scss.compile_string(source, filename='widgy/mixins/test.scss')

    def test_nested_relative_import(self):
        # tabbed.admin.scss imports its sibling tabbed-theme.admin.scss
        css = scss.compile_string('@import "/widgy/mixins/tabbed.admin.scss";',
                                  filename='somewhere/else.scss')
        self.assertIn('.tabbed', css)

    def test_missing_import(self):
        with self.assertRaises(sass.CompileError):
            scss.compile_string('@import "/widgy/css/does_not_exist.scss";')

    def test_inline_image(self):
        css = scss.compile_string(
            'a { background: inline-image("widgy/image/loading.gif"); }')
        self.assertIn('url(data:image/gif;base64,R0lGOD', css)

    def test_inline_image_missing_file(self):
        with self.assertLogs('widgy.scss', level='WARNING'):
            css = scss.compile_string(
                'a { background: inline-image("widgy/image/nope.png"); }')
        self.assertIn('url("/static/widgy/image/nope.png")', css)

    def test_empty_source(self):
        self.assertEqual(scss.compile_string(''), '')
        self.assertEqual(scss.compile_file('/widgy/core_tests/admin.scss'), '')

    def test_compile_file(self):
        css = scss.compile_file('/widgy/css/widgy.scss')
        self.assertIn('.widgy', css)
        # %loading inlines the spinner
        self.assertIn('url(data:image/gif;base64,', css)
        self.assertNotIn('inline-image', css)

    def test_compile_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            scss.compile_file('/widgy/css/does_not_exist.scss')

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
                self.assertTrue(scss.compile_file(stylesheet).strip())

    def test_widget_stylesheets_compile(self):
        from tests.core_tests.widgy_config import widgy_site

        stylesheets = widgy_site.scss_files + widgy_site.admin_scss_files
        self.assertTrue(stylesheets)
        for stylesheet in stylesheets:
            with self.subTest(stylesheet):
                self.assertTrue(finders.find(stylesheet))
                css = scss.compile_file(stylesheet)
                self.assertNotIn('inline-image', css)
                # every icon exists
                self.assertNotIn('url("/static/widgy/image/', css)


@override_settings(
    COMPRESS_ENABLED=True,
    COMPRESS_PRECOMPILERS=(('text/x-scss', 'widgy.scss.ScssFilter'),),
)
class TestScssFilter(TestCase):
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
              @import "/widgy/css/widgy_common.scss";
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
