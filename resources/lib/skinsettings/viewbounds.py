# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
from jurialmunkey.ftools import cached_property
from resources.lib.skinsettings.staticitems import OffscreenList, StaticItem


# Container infolabels do not find controls with negative ids, so the generated ids are positive.
TOP_BOUND_ID = 430000
BOTTOM_BOUND_ID = 430001


class ViewBoundItem(StaticItem):
    """Item of a view bound for a setting, shown while the setting is in view and enabled.

    The label is the control id of the setting and the secondary label is the action that focuses it. Kodi resolves
    infolabels in actions before running them, so a skin focuses the setting with an action such as
    $INFO[Container(430000).ListItemAbsolute(0).Label2].
    """

    def __init__(self, setting):
        self.setting = setting

    def get_visible_conditions(self):
        return self.setting.focusable_conditions

    def get_tags(self):
        # Kodi localizes a label that is only a number, so the control id is written as a number to keep it.
        control_id = self.setting.control_id
        return [
            ('label', f'$NUMBER[{control_id}]', {}),
            ('label2', f'SetFocus({control_id})', {}),
            *self.visible_tags,
        ]


class ViewBound(OffscreenList):
    """Off-screen list of the settings in an order where the first item shown is a bound of the settings in view."""

    def __init__(self, settings):
        self.settings = settings

    @cached_property
    def ordered_settings(self):
        return self.get_ordered_settings()

    def get_ordered_settings(self):
        raise NotImplementedError

    def get_items(self):
        return [ViewBoundItem(setting) for setting in self.ordered_settings]


class TopViewBound(ViewBound):
    """View bound whose first item shown is the top focusable setting in view."""

    control_id = TOP_BOUND_ID

    def get_ordered_settings(self):
        return list(self.settings)


class BottomViewBound(ViewBound):
    """View bound whose first item shown is the bottom focusable setting in view."""

    control_id = BOTTOM_BOUND_ID

    def get_ordered_settings(self):
        return list(reversed(self.settings))
