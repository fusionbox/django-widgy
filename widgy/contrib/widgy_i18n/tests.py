from unittest import mock

from django.contrib.contenttypes.models import ContentType
from django.template import Context
from django.test import TestCase, override_settings
from django.utils import translation

from widgy.exceptions import ParentChildRejection
from widgy.site import WidgySite

from widgy.contrib.page_builder.models import (
    DefaultLayout, Html, MainContent, Sidebar,
)
from widgy.contrib.widgy_i18n.fields import LanguageCodeField
from widgy.contrib.widgy_i18n.models import I18NLayout, I18NLayoutContainer


widgy_site = WidgySite()

LANGUAGES = [
    ('en', 'English'),
    ('es', 'Spanish'),
    ('pt-br', 'Brazilian Portuguese'),
]


@override_settings(LANGUAGES=LANGUAGES)
class TestI18NLayoutContainer(TestCase):
    def setUp(self):
        self.container = I18NLayoutContainer.add_root(widgy_site)

    def assertRejected(self, parent, child_class, **kwargs):
        # What the shelf offers and what can actually be added must agree.
        with self.assertRaises(ParentChildRejection):
            widgy_site.validate_relationship(parent, child_class)
        child_count = len(parent.get_children())
        with self.assertRaises(ParentChildRejection):
            parent.add_child(widgy_site, child_class, **kwargs)
        self.assertEqual(len(parent.get_children()), child_count)

    def test_has_a_layout_for_each_language(self):
        layouts = self.container.get_children()
        self.assertEqual(
            [(type(layout), layout.language_code) for layout in layouts],
            [(I18NLayout, 'en'), (I18NLayout, 'es'), (I18NLayout, 'pt-br')],
        )

    def test_children_are_named_by_language(self):
        self.assertEqual(sorted(self.container.children), ['en', 'es', 'pt-br'])
        self.assertEqual(self.container.children['es'].language_code, 'es')

    def test_get_child_for_language(self):
        self.assertEqual(self.container.get_child_for_language('es').language_code, 'es')
        with self.assertRaises(IndexError):
            self.container.get_child_for_language('fr')

    def test_layouts_are_fixed(self):
        # The set of layouts is decided by LANGUAGES, not by the editor.
        self.assertFalse(self.container.draggable)
        self.assertFalse(self.container.deletable)
        self.assertFalse(self.container.editable)
        for layout in self.container.get_children():
            self.assertFalse(layout.draggable)
            self.assertFalse(layout.deletable)
        self.assertRejected(self.container, I18NLayout, language_code='en')

    def test_only_layouts_go_in_container(self):
        self.assertRejected(self.container, Html)

    def test_container_is_only_a_root(self):
        self.assertRejected(MainContent.add_root(widgy_site), I18NLayoutContainer)
        self.assertRejected(self.container, I18NLayoutContainer)

    def test_layout_only_goes_in_container(self):
        self.assertRejected(MainContent.add_root(widgy_site), I18NLayout, language_code='en')
        self.assertFalse(I18NLayout.valid_child_of(DefaultLayout()))
        self.assertTrue(I18NLayout.valid_child_of(self.container))

    def test_existing_layouts_are_valid(self):
        # Compatibility is rechecked when a tree is moved or committed.
        for layout in self.container.get_children():
            widgy_site.validate_relationship(self.container, layout)

    def test_editor_shows_layouts_as_tabs(self):
        self.assertEqual(self.container.component_name, 'tabbed')
        self.assertIn('tabbed', self.container.get_css_classes())


class LayoutWithChildren(I18NLayout):
    """
    I18NLayout has no children of its own; projects subclass it to say what
    each language's layout contains.
    """
    class Meta:
        proxy = True
        app_label = 'widgy_i18n'

    default_children = [
        ('main', MainContent, (), {}),
        ('sidebar', Sidebar, (), {}),
    ]


class ContainerWithChildren(I18NLayoutContainer):
    class Meta:
        proxy = True
        app_label = 'widgy_i18n'

    child_class = LayoutWithChildren


@override_settings(LANGUAGES=LANGUAGES)
class TestCustomChildClass(TestCase):
    def setUp(self):
        # The proxy models above have no migration, so their content types
        # are created during the test and rolled back after it.  Don't let
        # the cache remember them.
        self.addCleanup(ContentType.objects.clear_cache)
        self.container = ContainerWithChildren.add_root(widgy_site)

    def test_uses_child_class(self):
        for layout in self.container.get_children():
            self.assertIsInstance(layout, LayoutWithChildren)
            self.assertEqual(
                [type(child) for child in layout.get_children()],
                [MainContent, Sidebar],
            )

    def test_each_language_has_its_own_content(self):
        self.container.children['es'].children['main'].add_child(
            widgy_site, Html, content='<p>Hola</p>')

        container = ContainerWithChildren.objects.get(pk=self.container.pk)
        self.assertEqual(len(container.children['es'].children['main'].get_children()), 1)
        self.assertEqual(len(container.children['en'].children['main'].get_children()), 0)


@override_settings(LANGUAGES=LANGUAGES)
class TestI18NRendering(TestCase):
    """
    The container renders only the layout for the active language.  The
    layout's own template is left to the project, so it is replaced here.
    """
    def setUp(self):
        self.container = I18NLayoutContainer.add_root(widgy_site)
        patcher = mock.patch.object(
            I18NLayout, 'render', autospec=True,
            side_effect=lambda layout, *args, **kwargs: 'layout for ' + layout.language_code,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def render(self, language):
        with translation.override(language):
            return self.container.render(Context({}))

    def test_renders_layout_for_current_language(self):
        self.assertEqual(self.render('en'), 'layout for en')
        self.assertEqual(self.render('es'), 'layout for es')
        self.assertEqual(self.render('pt-br'), 'layout for pt-br')

    def test_regional_language_falls_back_to_base_language(self):
        self.assertEqual(self.render('es-mx'), 'layout for es')

    def test_passes_context_through(self):
        context = Context({'something': 1})
        with translation.override('es'):
            self.container.render(context)
        layout, passed_context = I18NLayout.render.call_args[0]
        self.assertEqual(layout.language_code, 'es')
        self.assertIs(passed_context, context)


class TestI18NChild(TestCase):
    def test_language_name(self):
        layout = I18NLayout(language_code='es')
        self.assertEqual(layout.language_name, 'Spanish')
        self.assertEqual(layout.display_name, 'Spanish')

    def test_language_name_is_translated(self):
        layout = I18NLayout(language_code='es')
        with translation.override('fr'):
            self.assertEqual(layout.language_name, 'Espagnol')


class TestLanguageCodeField(TestCase):
    def test_choices_are_the_languages(self):
        with override_settings(LANGUAGES=LANGUAGES):
            field = LanguageCodeField()
        self.assertEqual(list(field.choices), LANGUAGES)

    def test_deconstructs_as_plain_charfield(self):
        # Migrations must not depend on a project's LANGUAGES.
        with override_settings(LANGUAGES=LANGUAGES):
            name, path, args, kwargs = LanguageCodeField(verbose_name='Layout').deconstruct()
        self.assertEqual(path, 'django.db.models.CharField')
        self.assertEqual(args, [])
        self.assertEqual(kwargs, {'max_length': 10, 'verbose_name': 'Layout'})
