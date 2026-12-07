from django.core.management.base import BaseCommand
from django import urls
from django.contrib.sites.models import Site

from widgy.models import VersionTracker


class Command(BaseCommand):
    """
    Deletes orphaned VersionTrackers, the ones that are left around after
    deleting their owners.

    This command destroys the data necessary to undelete pages, so be careful.
    """
    help = (
        "Deletes orphaned VersionTrackers, the ones that are left around "
        "after deleting their owners."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--noinput', '--no-input',
            action='store_true',
            dest='force',
            default=False,
            help="Don't ask for confirmation before deleting",
        )

    def handle(self, *args, **options):
        self.force = options['force']

        for tracker in VersionTracker.objects.orphan():
            if self.confirm(tracker):
                tracker.delete()

    def get_confirmation(self, message):
        while True:
            confirm = input(message)
            if confirm in ('y', 'n'):
                return confirm == 'y'
            self.stdout.write('y/n\n')

    def confirm(self, tracker):
        if self.force:
            return True
        else:
            confirm = self.get_confirmation('delete %s?: ' % self.format_tracker(tracker))
            if not confirm:
                self.stdout.write('skipped\n')
            return confirm

    def format_tracker(self, tracker):
        try:
            url = urls.reverse('widgy.contrib.widgy_mezzanine.views.preview',
                                       kwargs={'node_pk': tracker.working_copy.pk})
            return 'http://%s%s' % (Site.objects.get_current().domain, url)
        except urls.NoReverseMatch:
            # maybe widgy_mezzanine isn't installed
            return repr(tracker)
