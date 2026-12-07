import json
import unittest

from django.contrib.auth import get_user_model
from django.template import Context, engines
from django.test import RequestFactory, TestCase, override_settings
from django.urls import get_resolver, include, re_path

import widgy
from widgy.site import WidgySite
from widgy.models import Node
from widgy.exceptions import ParentChildRejection

from widgy.contrib.page_builder.models import (
    Table, TableRow, TableHeaderData, TableHeader, TableBody,
    Accordion, Tabs, Video, MainContent, Sidebar, DefaultLayout,
    Markdown, Html, UnsafeHtml, Image, Figure, Button, GoogleMap, Callout,
    CalloutBucket, CalloutWidget,
)
from widgy.contrib.page_builder.forms import CKEditorField


widgy_site = WidgySite()

# The editor's views have to be routable for TestEveryWidget, which uses this
# module as its urlconf.
urlpatterns = get_resolver(None).url_patterns + [
    re_path('^page_builder_site/', include(widgy_site.urls)),
]


def refetch(c):
    return Node.objects.get(pk=c.node.pk).content


class TestTableWidget(TestCase):
    def setUp(self):
        self.table = Table.add_root(widgy_site)

    def test_add_column(self):
        self.table.body.add_child(widgy_site, TableRow)
        self.table.body.add_child(widgy_site, TableRow)
        self.assertEqual(len(self.table.body.get_children()[0].get_children()), 0)
        self.assertEqual(len(self.table.body.get_children()[1].get_children()), 0)

        self.table.header.add_child(widgy_site, TableHeaderData)

        self.assertEqual(len(self.table.body.get_children()[0].get_children()), 1)
        self.assertEqual(len(self.table.body.get_children()[1].get_children()), 1)

    def test_add_column_front(self):
        row_1 = self.table.body.add_child(widgy_site, TableRow)
        row_2 = self.table.body.add_child(widgy_site, TableRow)

        th1 = self.table.header.add_child(widgy_site, TableHeaderData)

        cell_1 = row_1.get_children()[0]
        cell_2 = row_2.get_children()[0]

        th2 = th1.add_sibling(widgy_site, TableHeaderData)

        self.assertEqual(len(self.table.body.get_children()[0].get_children()), 2)
        self.assertEqual(len(self.table.body.get_children()[1].get_children()), 2)
        self.assertEqual(refetch(row_1).get_children()[1], cell_1)
        self.assertEqual(refetch(row_2).get_children()[1], cell_2)

    def test_three_columns(self):
        row_1 = self.table.body.add_child(widgy_site, TableRow)

        th1 = self.table.header.add_child(widgy_site, TableHeaderData)
        th2 = th1.add_sibling(widgy_site, TableHeaderData)

        cell_1 = row_1.get_children()[0]
        cell_2 = row_1.get_children()[1]

        th3 = th1.add_sibling(widgy_site, TableHeaderData)

        self.assertEqual(len(self.table.body.get_children()[0].get_children()), 3)
        self.assertEqual(refetch(row_1).get_children()[0], cell_1)
        self.assertEqual(refetch(row_1).get_children()[2], cell_2)

    def test_three_columns_front(self):
        row_1 = self.table.body.add_child(widgy_site, TableRow)

        th1 = self.table.header.add_child(widgy_site, TableHeaderData)
        th2 = th1.add_sibling(widgy_site, TableHeaderData)

        cell_1 = row_1.get_children()[0]
        cell_2 = row_1.get_children()[1]

        th3 = th2.add_sibling(widgy_site, TableHeaderData)

        self.assertEqual(len(self.table.body.get_children()[0].get_children()), 3)
        self.assertEqual(refetch(row_1).get_children()[1], cell_1)
        self.assertEqual(refetch(row_1).get_children()[2], cell_2)

    def test_add_row(self):
        self.table.header.add_child(widgy_site, TableHeaderData)
        self.table.header.add_child(widgy_site, TableHeaderData)
        self.table.body.add_child(widgy_site, TableRow)
        self.assertEqual(len(self.table.body.get_children()[0].get_children()), 2)

        self.table.body.add_child(widgy_site, TableRow)

        self.assertEqual(len(self.table.body.get_children()[1].get_children()), 2)

    def test_reorder(self):
        th1 = self.table.header.add_child(widgy_site, TableHeaderData)
        th2 = self.table.header.add_child(widgy_site, TableHeaderData)
        first_row = self.table.body.add_child(widgy_site, TableRow)
        second_row = self.table.body.add_child(widgy_site, TableRow)

        first_row_before = [i.pk for i in first_row.get_children()]
        second_row_before = [i.pk for i in second_row.get_children()]

        self.assertEqual(th1.get_next_sibling(), th2)

        th2.reposition(widgy_site, right=th1, parent=None)

        first_row, second_row = refetch(first_row), refetch(second_row)
        self.assertEqual(first_row_before, list(reversed([i.pk for i in first_row.get_children()])))
        self.assertEqual(second_row_before, list(reversed([i.pk for i in second_row.get_children()])))
        self.assertEqual(refetch(th2).get_next_sibling(), th1)
        self.assertEqual(refetch(th1).get_next_sibling(), None)

    def test_reorder_right_null(self):
        th1 = self.table.header.add_child(widgy_site, TableHeaderData)
        th2 = self.table.header.add_child(widgy_site, TableHeaderData)
        first_row = self.table.body.add_child(widgy_site, TableRow)
        second_row = self.table.body.add_child(widgy_site, TableRow)

        first_row_before = [i.pk for i in first_row.get_children()]
        second_row_before = [i.pk for i in second_row.get_children()]

        th1.reposition(widgy_site, right=None, parent=th1.get_parent())
        first_row, second_row = refetch(first_row), refetch(second_row)

        self.assertEqual(first_row_before, list(reversed([i.pk for i in first_row.get_children()])))
        self.assertEqual(second_row_before, list(reversed([i.pk for i in second_row.get_children()])))
        self.assertEqual(refetch(th1).get_next_sibling(), None)

    def test_delete_column(self):
        th1 = self.table.header.add_child(widgy_site, TableHeaderData)
        th2 = self.table.header.add_child(widgy_site, TableHeaderData)
        first_row = self.table.body.add_child(widgy_site, TableRow)
        second_row = self.table.body.add_child(widgy_site, TableRow)

        self.assertEqual(len(first_row.get_children()), 2)
        self.assertEqual(len(second_row.get_children()), 2)

        th1.delete()

        first_row, second_row = refetch(first_row), refetch(second_row)
        self.assertEqual(len(first_row.get_children()), 1)
        self.assertEqual(len(second_row.get_children()), 1)

    def test_compatibility(self):
        def invalid(parent, child_class):
            with self.assertRaises(ParentChildRejection):
                parent.add_child(widgy_site, child_class)

        # i don't know why these aren't raising
        # invalid(self.table, TableHeader)
        # invalid(self.table, TableBody)
        invalid(self.table.header, TableRow)
        invalid(self.table.body, TableHeaderData)

        row = self.table.body.add_child(widgy_site, TableRow)
        invalid(row, TableRow)
        invalid(row, TableHeaderData)

    def test_table_inside_of_table(self):
        # this mainly exercises TableElement.table
        self.table.header.add_child(widgy_site, TableHeaderData)
        tr = self.table.body.add_child(widgy_site, TableRow)
        td = tr.get_children()[0]
        table2 = td.add_child(widgy_site, Table)
        table2_tr = table2.body.add_child(widgy_site, TableRow)

        # the outer table has 1 column, the inside should have 0
        self.assertEqual(tr.get_children(), [td])
        self.assertEqual(table2_tr.get_children(), [])

    def test_move_rows(self):
        table1 = self.table
        table2 = Table.add_root(widgy_site)

        table1.header.add_child(widgy_site, TableHeaderData)
        table2.header.add_child(widgy_site, TableHeaderData)
        row = table2.body.add_child(widgy_site, TableRow)

        self.assertEqual(table2.body.get_children(), [row])
        self.assertEqual(table1.body.get_children(), [])
        # a row can be moved to another table with the same number of rows
        row.reposition(widgy_site, parent=table1.body)
        self.assertEqual(table1.body.get_children(), [row])
        self.assertEqual(table2.body.get_children(), [])

        # but not a table with a different number of rows
        table2.header.add_child(widgy_site, TableHeaderData)
        with self.assertRaises(ParentChildRejection):
            row.reposition(widgy_site, parent=table2.body)


class TestHtmlCleaning(TestCase):
    def test_it(self):
        """
        Make sure some common XSS vectors are filtered
        """

        test_cases = [
            ('<script>1', '<script>'),
            ('<a onclick="a">asdf</a>', 'onclick'),
            ("<IMG SRC=JaVaScRiPt:alert('XSS')>", 'XSS'),
            ('<div style="background: url("asdf");"></div>', 'url'),
            ('<a href="javascript:foo"></a>', 'javascript'),
            ('<link rel=stylesheet href=http://asdf>', '<link'),
            ('<meta HTTP-EQUIV="refresh" CONTENT="0;url=javascript:alert(1);">', '<meta'),
            ('<TABLE BACKGROUND="javascript:alert(1)">', 'javascript:'),
            (r"<DIV STYLE=\"background-image:\0075\0072\006C\0028'\006a\0061\0076\0061\0073\0063\0072\0069\0070\0074\003a\0061\006c\0065\0072\0074\0028.1027\0058.1053\0053\0027\0029'\0029\"></div>", 'background-image'),
            ('<p style="margin-left: expression(alert(1))">foo</p>', 'margin-left'),
            ('<HEAD><META HTTP-EQUIV="CONTENT-TYPE" CONTENT="text/html; charset=UTF-7"> </HEAD>+ADw-SCRIPT+AD4-alert(1);+ADw-/SCRIPT+AD4-', '<meta'),
            ('<style>foo</style>', '<style'),
            ('<p style="-moz-binding: url("http://example.com")">asdf</p>', '-moz-binding'),
            ('<!--<script></script>-->', '<script>'),
            ('<img """><script>alert("xss")</script>">', '<script'),
            ('<img src= onmouseover="alert(1)">', ' onmouseover'),
            ('<html xmlns:xss><?import namespace="xss" implementation="http://ha.ckers.org/xss.htc"><xss:xss>ss</xss:xss></html>',
             '<?import'),
            ('<!--[if gte IE 4]><script>alert(1);</script><![endif]-->', '<script>'),
        ]

        for html, must_not_occur in test_cases:
            cleaned = CKEditorField().clean(html)
            self.assertNotIn(must_not_occur, cleaned)


class TestLayoutChildrenAreFixed(TestCase):
    """
    A layout only has the children it was created with.  The check has to
    hold for the editor's requests too, not only for what the shelf offers.
    """
    def setUp(self):
        self.layout = DefaultLayout.add_root(widgy_site)

    def assertUnchanged(self):
        self.assertEqual(
            [type(child) for child in self.layout.get_children()],
            [MainContent, Sidebar],
        )
        self.assertEqual(MainContent.objects.count(), 1)
        self.assertEqual(Html.objects.count(), 0)

    def test_cant_add_another_default_child(self):
        with self.assertRaises(ParentChildRejection):
            self.layout.add_child(widgy_site, MainContent)
        self.assertUnchanged()

    def test_cant_add_other_widgets(self):
        with self.assertRaises(ParentChildRejection):
            self.layout.add_child(widgy_site, Html, content='x')
        self.assertUnchanged()

    def test_cant_add_sibling_of_default_child(self):
        main = self.layout.get_children()[0]
        with self.assertRaises(ParentChildRejection):
            main.add_sibling(widgy_site, MainContent)
        self.assertUnchanged()

    def test_existing_children_stay_valid(self):
        for child in self.layout.get_children():
            widgy_site.validate_relationship(self.layout, child)

    @override_settings(ROOT_URLCONF=__name__)
    def test_api_refuses(self):
        self.client.force_login(get_user_model().objects.create_superuser(
            'editor', 'editor@example.com', 'password'))
        response = self.client.post(
            widgy_site.reverse(widgy_site.node_view),
            json.dumps({
                '__class__': 'page_builder.maincontent',
                'parent_id': self.layout.node.get_api_url(widgy_site),
                'right_id': None,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 409)
        self.assertUnchanged()


class TestAccordionAutomaticallyAdds2Sections(TestCase):
    def test_adding_new_accordion_is_user_friendly(self):
        tabs = Accordion.add_root(widgy_site)
        self.assertEqual(len(tabs.get_children()), 2)
        self.assertEqual(tabs.get_children()[0].title, 'Title 1')
        self.assertEqual(tabs.get_children()[1].title, 'Title 2')


class TestVideoWidget(TestCase):
    def test_video_has_url(self):
        """Test video fetch from database."""

        content = MainContent.add_root(widgy_site)
        video = content.add_child(
            widgy_site,
            Video,
            video='https://www.youtube.com/watch?v=dQw4w9WgXcQ'
        )

        video = content.get_children()[0]
        self.assertEqual(video.video.embed_url, '//youtube.com/embed/dQw4w9WgXcQ')


@override_settings(ROOT_URLCONF=__name__)
class TestEveryWidget(TestCase):
    """
    Builds a page that uses every widget page_builder registers, then checks
    that each one renders and that the editor can load it.
    """
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            'editor', 'editor@example.com', 'password')

        layout = DefaultLayout.add_root(widgy_site)
        main, sidebar = layout.get_children()

        def add(parent, widget_class, **kwargs):
            return parent.add_child(widgy_site, widget_class, **kwargs)

        add(main, Markdown, content='Some *markdown*')
        add(main, Html, content='<p>Some html</p>')
        add(main, UnsafeHtml, content='<p>Some unsafe html</p>')
        # These each create two Sections.
        add(main, Accordion)
        add(main, Tabs)
        add(main, Image)
        table = add(main, Table)
        table_header, table_body = table.get_children()
        # Adding a column and a row makes a cell (TableData) too.
        add(table_header, TableHeaderData)
        add(table_body, TableRow)
        figure = add(main, Figure, title='A figure')
        add(figure, Image)
        add(main, Video, video='https://www.youtube.com/watch?v=dQw4w9WgXcQ')
        add(main, Button, text='A button')
        add(main, GoogleMap, address='1 Main St')

        callout_bucket = CalloutBucket.add_root(widgy_site)
        add(callout_bucket, Html, content='<p>In the callout</p>')
        callout = Callout.objects.create(name='A callout', root_node=callout_bucket.node)
        add(sidebar, CalloutWidget, callout=callout)

        cls.root_nodes = [layout.node, callout_bucket.node]

    def setUp(self):
        self.client.force_login(self.user)
        self.request = RequestFactory().get('/')
        self.request.user = self.user

    def nodes(self):
        for root_node in self.root_nodes:
            root_node = Node.objects.get(pk=root_node.pk)
            root_node.prefetch_tree()
            for node in root_node.depth_first_order():
                yield node

    def contents(self):
        return [node.content for node in self.nodes()]

    def render_context(self):
        # Widgets are normally rendered from inside a page's template, so
        # they see what the context processors provide.
        context = Context({'request': self.request})
        for processor in engines['django'].engine.template_context_processors:
            context.update(processor(self.request))
        return context

    def get_json(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return json.loads(response.content.decode('utf-8'))

    def test_every_registered_widget_is_covered(self):
        # If this fails, a widget was added to page_builder without being
        # added to the tree in setUpTestData.
        registered = set(
            cls for cls in widgy.registry if cls._meta.app_label == 'page_builder'
        )
        self.assertEqual(registered - set(type(c) for c in self.contents()), set())

    def test_render(self):
        for content in self.contents():
            with self.subTest(widget=type(content).__name__):
                self.assertIsInstance(content.render(self.render_context()), str)

    def test_rendered_page(self):
        # The layout itself extends the project's base template, so check
        # the two halves it is made of.
        main = next(c for c in self.contents() if isinstance(c, MainContent))
        html = main.render(self.render_context())
        for expected in [
            '<em>markdown</em>',
            '<p>Some html</p>',
            '<p>Some unsafe html</p>',
            'Title 1',
            '<table>',
            'A figure',
            '//youtube.com/embed/dQw4w9WgXcQ',
            'A button',
        ]:
            self.assertIn(expected, html)

        sidebar = next(c for c in self.contents() if isinstance(c, Sidebar))
        self.assertIn('In the callout', sidebar.render(self.render_context()))

    def test_editor_can_load_tree(self):
        for root_node in self.root_nodes:
            data = self.get_json(root_node.get_api_url(widgy_site))
            self.assertEqual(
                data['node']['content']['__class__'],
                root_node.content.class_name,
            )
            self.assertEqual(
                len(data['node']['children']),
                len(root_node.get_children()),
            )

    def test_editor_templates(self):
        for node in self.nodes():
            with self.subTest(widget=type(node.content).__name__):
                data = node.content.to_json(widgy_site)
                templates = self.get_json(data['template_url'])
                self.assertIn('edit_template', templates)
                if node.content.editable:
                    self.assertIn('<form', templates['edit_template'])

    def test_edit_views(self):
        for content in self.contents():
            if not content.editable:
                continue
            with self.subTest(widget=type(content).__name__):
                response = self.client.get(content.to_json(widgy_site)['edit_url'])
                self.assertEqual(response.status_code, 200)

    def test_shelf_and_possible_parents(self):
        for node in self.nodes():
            with self.subTest(widget=type(node.content).__name__):
                self.get_json(node.get_available_children_url(widgy_site))
                self.get_json(node.get_possible_parents_url(widgy_site))

    def test_main_content_shelf(self):
        main = next(c for c in self.contents() if isinstance(c, MainContent))
        shelf = self.get_json(main.node.get_available_children_url(widgy_site))
        offered = set(
            widget['__class__'] for widgets in shelf.values() for widget in widgets
        )
        for expected in ['page_builder.html', 'page_builder.table', 'page_builder.button']:
            self.assertIn(expected, offered)
        # Sections only go in accordions, rows only in tables.
        self.assertNotIn('page_builder.section', {
            widget['__class__'] for widget in shelf[main.node.get_api_url(widgy_site)]
        })

    def test_save_edit_form(self):
        html = next(c for c in self.contents() if isinstance(c, Html))
        response = self.client.put(
            html.get_api_url(widgy_site),
            json.dumps({'attributes': {'content': '<p>Changed</p>'}}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Html.objects.get(pk=html.pk).content, '<p>Changed</p>')
