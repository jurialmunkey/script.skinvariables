# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
from jurialmunkey.ftools import cached_property


class StaticItem:
    """Static list item that the template writes. Tags are (tag, text, attrib) in the order they are written."""

    @cached_property
    def tags(self):
        return self.get_tags()

    def get_tags(self):
        raise NotImplementedError

    def get_visible_conditions(self):
        raise NotImplementedError

    @cached_property
    def visible(self):
        return self.get_visible()

    def get_visible(self):
        return ' + '.join(f'[{condition}]' for condition in self.get_visible_conditions())

    @cached_property
    def visible_tags(self):
        """Visible tag of the item, left out when the item has no conditions so it always shows."""
        return self.get_visible_tags()

    def get_visible_tags(self):
        return [('visible', self.visible, {})] if self.visible else []


class OffscreenList:
    """List written outside the window with static items that Kodi shows while their conditions pass.

    Kodi updates the items of the list while hidden controls stop updating theirs, so the list is placed outside the
    window rather than hidden. Labels and conditions elsewhere read the items that the list shows.
    """

    @property
    def control_id(self):
        raise NotImplementedError

    @cached_property
    def items(self):
        return self.get_items()

    def get_items(self):
        raise NotImplementedError
