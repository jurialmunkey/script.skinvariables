# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import xbmc
from xbmcgui import ListItem
from jurialmunkey.ftools import cached_property
from resources.lib.skinsettings.items import PROPERTY_PREFIX, SkinSettingsGroup
from resources.lib.skinsettings.search import SettingsVisibility


# Kodi keeps clicks on 2 to 4 from scripts and the template removes 7 to 18, so the group list avoids both.
GROUP_LIST_ID = 21
SETTINGS_LIST_ID = 5
GROUP_PROPERTY = f'{PROPERTY_PREFIX}.Group'
GROUP_LABEL_PROPERTY = f'{GROUP_PROPERTY}.Label'
GROUP_DESCRIPTION_PROPERTY = f'{GROUP_PROPERTY}.Description'
GROUP_ICON_PROPERTY = f'{GROUP_PROPERTY}.Icon'


class ListedGroup(SkinSettingsGroup):
    """Group listed in the group list rather than labelled in the settings list. Its settings show while selected."""

    @property
    def icon(self):
        """Icon of the group's item in the group list."""
        return str(self.meta.get('icon', ''))

    @property
    def allows_direct(self):
        """Whether the group acts as its setting in the dialog group mode while only one setting is in view."""
        return bool(self.meta.get('direct', False))

    @property
    def header_properties(self):
        """Window properties that label the settings of the group when they show apart from the group list."""
        return {
            GROUP_LABEL_PROPERTY: self.label_text,
            GROUP_DESCRIPTION_PROPERTY: self.description_text,
            GROUP_ICON_PROPERTY: self.icon,
        }

    @cached_property
    def selected_condition(self):
        return self.get_selected_condition()

    def get_selected_condition(self):
        return f'String.IsEqual(Window.Property({GROUP_PROPERTY}),{self.key})'

    def get_setting_visible(self, setting):
        return f'[{setting.available}] + [{self.selected_condition}]'


class GroupInView:
    """Item of the group list for a group with its settings in the current view, whichever group is selected.

    Equal to another item of the same group with the same settings so the list is only filled again when either
    changes.
    """

    separator = ' / '
    is_direct = False

    def __init__(self, group, settings):
        self.group = group
        self.settings = settings

    def __eq__(self, other):
        return (self.group, self.settings) == (other.group, other.settings)

    @property
    def key(self):
        return self.group.key

    @property
    def description(self):
        return self.group.description

    @cached_property
    def label2(self):
        """Labels of the settings in view."""
        return self.get_label2()

    def get_label2(self):
        return self.separator.join(setting.label_text for setting in self.settings)

    @cached_property
    def listitem_properties(self):
        return self.get_listitem_properties()

    def get_listitem_properties(self):
        return {
            'Key': self.group.key,
            'Category': self.group.category.key,
            'CategoryLabel': self.group.category.label_text,
            'Description': self.group.description_text,
        }

    def get_listitem(self):
        listitem = ListItem(label=self.group.label_text, label2=self.label2, offscreen=True)
        listitem.setArt({'icon': self.group.icon})
        listitem.setProperties(self.listitem_properties)
        return listitem


class DirectGroupInView(GroupInView):
    """Item of the group list that acts as the only setting of its group in view in place of opening the group.

    The item carries the type, secondary label and state of the setting. The state is evaluated against the window
    each time it is read so the listed item can be refreshed in place after the setting changes.
    """

    is_direct = True

    def __init__(self, group, settings, visibility):
        super().__init__(group, settings)
        self.visibility = visibility

    @property
    def setting(self):
        return self.settings[0]

    @property
    def is_enabled(self):
        return self.setting.is_enabled(self.visibility)

    @property
    def direct_properties(self):
        return self.setting.get_direct_properties(self.visibility)

    def get_listitem_properties(self):
        return {**super().get_listitem_properties(), **self.direct_properties}

    def refresh_listitem(self, listitem):
        listitem.setProperties(self.direct_properties)

    def run(self):
        """Run the setting as its control would. Disabled settings do nothing."""
        if not self.is_enabled:
            return
        self.setting.run_onclick()


class AvailableGroups(SettingsVisibility):
    """Groups with settings in the current view, whichever group is selected. Checks groups in place of settings."""

    def get_settings_in_view(self, group):
        return tuple(setting for setting in group.settings if self.is_available(setting))

    def get_group_in_view(self, group, settings):
        return GroupInView(group, settings)

    @cached_property
    def group_settings(self):
        return self.get_group_settings()

    def get_group_settings(self):
        return [
            (group, self.get_settings_in_view(group))
            for group in self.settings
            if self.is_available(group)
        ]

    @cached_property
    def groups(self):
        return self.get_groups()

    def get_groups(self):
        return tuple(
            self.get_group_in_view(group, settings)
            for group, settings in self.group_settings
            if settings
        )


class DialogAvailableGroups(AvailableGroups):
    """Groups in view for the dialog group mode. Groups that allow it act as their setting while it is the only one
    in view, such as when a search hides the other settings of the group.
    """

    @staticmethod
    def is_direct(group, settings):
        return group.allows_direct and len(settings) == 1 and settings[0].can_act_directly

    def get_group_in_view(self, group, settings):
        if self.is_direct(group, settings):
            return DirectGroupInView(group, settings, self)
        return super().get_group_in_view(group, settings)


class GroupListControl:
    """List placed by the skin that the window fills with the groups in view. Shows the settings of the selected one.

    Kodi keeps the Python object of the control after a skin reload frees the control it points at. Calls that Kodi
    sends to the control by id still reach the new control, so the list is filled through the control object, but
    the selection is read from Kodi's infolabels for the list.
    """

    control_id = GROUP_LIST_ID
    position_infolabel = f'Container({GROUP_LIST_ID}).CurrentItem'
    size_infolabel = f'Container({GROUP_LIST_ID}).NumItems'

    def get_control(self, window):
        return window.getControl(self.control_id)

    def fill(self, window, groups):
        control = self.get_control(window)
        control.reset()
        control.addItems([group.get_listitem() for group in groups])

    def get_listitem(self, window, position):
        return self.get_control(window).getListItem(position)

    def select(self, window, position):
        self.get_control(window).selectItem(position)

    @property
    def size(self):
        return int(xbmc.getInfoLabel(self.size_infolabel))

    @property
    def selected_position(self):
        """Position of the selected item. Below zero while the list is empty, for which Kodi still counts one item."""
        return self.get_selected_position()

    def get_selected_position(self):
        if not self.size:
            return -1
        return int(xbmc.getInfoLabel(self.position_infolabel)) - 1

    def onfocus(self, window):
        window.show_group(self.selected_position)

    def onclick(self, window):
        # Kodi passes the click before the action that moved the selection, so the clicked group is shown first.
        window.show_group(self.selected_position)
        window.open_group()

    def onaction(self, window):
        # Kodi moves the list selection before passing the action to the script.
        window.show_group(self.selected_position)
