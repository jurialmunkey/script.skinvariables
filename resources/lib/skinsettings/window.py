# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import xbmcgui
from jurialmunkey.ftools import cached_property
from resources.lib.scriptwindow.window import CLOSE_ACTIONS, ScriptWindow, ScriptWindowMixin
from resources.lib.skinsettings.grouplist import (
    GROUP_LIST_ID,
    GROUP_OPEN_PROPERTY,
    GROUP_PROPERTY,
    SETTINGS_LIST_ID,
    AvailableGroups,
)
from resources.lib.skinsettings.items import CATEGORY_LABEL_PROPERTY, CATEGORY_PROPERTY
from resources.lib.skinsettings.search import SettingsSearch, SettingsTags, SettingsViewBounds
from resources.lib.skinsettings.state import ControlFocus, SavedViewState, SkinSettingsViewState


DESCRIPTION_CONTROL_ID = 6


class SettingsListMixin(ScriptWindowMixin):
    """Passes focus and clicks to the items of a definition and shows the description of the focused item."""

    def __init__(self, *args, definition=None, **kwargs):
        self.definition = definition

    @property
    def controls(self):
        return self.definition.controls

    def set_description(self, text):
        self.getControl(DESCRIPTION_CONTROL_ID).setText(text)


class SettingsWindowMixin(SettingsListMixin):
    """Lists settings from a definition and searches them. Subclasses arrange the view."""

    def __init__(self, *args, view_state=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.view_state = view_state
        self.search_query = ''
        self.search_tag = ''

    def get_text(self, control_id):
        return self.getControl(control_id).getText()

    def set_text(self, control_id, text):
        self.getControl(control_id).setText(text)

    @property
    def settings_search(self):
        raise NotImplementedError

    def update_search(self):
        self.set_properties(self.settings_search.properties)

    def set_search(self, query):
        self.search_query = query
        self.update_search()
        self.change_search()

    def set_tag(self, tag):
        self.search_tag = tag
        self.update_search()
        self.change_search()

    def change_search(self):
        """React to a new search, tag or search scope."""
        self.definition.search.onchangesearch(self)

    def clear_search(self):
        self.search_query = ''
        self.search_tag = ''
        self.update_search()

    def restore_search(self, query, tag):
        """Show the search without the search mode reacting to it as a new search."""
        self.search_query = query
        self.search_tag = tag
        self.update_search()
        self.definition.search.onrestore(self)

    def choose_tag(self, heading):
        # Selecting the search view first lets the tags reflect the settings that the search shows.
        self.definition.search.onchoosetag(self)
        tag_settings = self.definition.search.get_tag_settings(self, self.definition.settings)
        tags = SettingsTags(self.settings_search, tag_settings, self.window_id)
        position = xbmcgui.Dialog().select(heading, tags.labels, preselect=tags.preselect)
        if position == -1:
            return
        self.set_tag(tags.get_tag(position))

    @cached_property
    def window_id(self):
        """Id of this window. Read on first use when this window is active, which dialogs over it do not change."""
        return self.get_window_id()

    def get_window_id(self):
        return xbmcgui.getCurrentWindowId()

    @property
    def view_settings(self):
        """Settings in list order that can be in view. The view bounds look for the focusable settings among them."""
        return self.definition.ordered_settings

    def set_view_bounds(self):
        self.set_properties(SettingsViewBounds(self.view_settings, self.window_id).properties)

    def change_view(self):
        """Update the window after the settings in view can have changed."""
        self.definition.search.onchangeview(self)

    def onInit(self):
        self.view_state.apply(self)

    def onFocus(self, control_id):
        # Settings can change while a dialog opened by a click is shown so moving focus also updates the view.
        super().onFocus(control_id)
        self.change_view()

    def onClick(self, control_id):
        # Clicks change the search text or skin settings that the settings visibility can depend on.
        super().onClick(control_id)
        self.change_view()


class SkinSettingsWindow(SettingsWindowMixin, ScriptWindow):
    """Settings window that shows the settings of the selected category."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Controls whose next focus event comes from restoring the view, in the order the restore focused them.
        self.restored_focus_ids = []

    @property
    def category(self):
        """Key of the selected category."""
        return self.getProperty(CATEGORY_PROPERTY)

    def get_category_properties(self, key):
        # A view saved before any category had focus has no category to label.
        category = self.definition.categories_by_key.get(key)
        return {CATEGORY_PROPERTY: key, CATEGORY_LABEL_PROPERTY: category.label_text if category else ''}

    def set_category(self, key):
        # Returning focus to the selected category is not a change so the search mode decides whether it keeps the
        # search.
        if self.category == key:
            self.definition.search.onreturncategory(self)
            return
        self.set_properties(self.get_category_properties(key))
        self.definition.search.onchangecategory(self)
        self.change_view()

    @property
    def settings_search(self):
        return SettingsSearch(self.search_query, self.search_tag, self.definition.groups, self.definition.settings)

    def restore_view(self, category, query, tag, properties):
        # Sets the category directly because changing it would clear the search that the view restores.
        self.set_properties({**properties, **self.get_category_properties(category)})
        self.restore_search(query, tag)

    def get_restored_focus_ids(self, category, focus_id):
        # The category list returns focus to the category it last focused, which Kodi sets to its first category when
        # the window initialises after a skin reload, so the restored category is focused first.
        categories = self.definition.categories_by_key
        category_ids = [categories[category].control_id] if category in categories else []
        return list(dict.fromkeys([*category_ids, focus_id]))

    def focus_restored_control(self, control_id):
        control_focus = ControlFocus(self, control_id)
        control_focus.focus()
        if control_focus.is_focused:
            self.restored_focus_ids.append(control_id)

    def restore_focus(self, category, focus_id):
        """Focus the restored category and then the control of the restored view."""
        self.restored_focus_ids = []
        for control_id in self.get_restored_focus_ids(category, focus_id):
            self.focus_restored_control(control_id)

    def pass_restored_focus(self, control_id):
        """Whether the focus event comes from restoring the view. Any other focus event ends the restore."""
        restored_focus_ids, self.restored_focus_ids = self.restored_focus_ids, []
        if control_id not in restored_focus_ids:
            return False
        self.restored_focus_ids = restored_focus_ids[restored_focus_ids.index(control_id) + 1:]
        return True

    def get_state_properties(self):
        """Window properties of the view that a saved view restores."""
        return self.definition.search.get_state_properties(self)

    def get_saved_view(self, focus_id):
        return SavedViewState(
            self.category,
            self.search_query,
            self.search_tag,
            self.get_state_properties(),
            focus_id,
        )

    def save_view(self, control_id):
        """Save the view that the window shows again when it initialises, such as after a skin reload."""
        self.view_state = self.get_saved_view(control_id)

    def onClick(self, control_id):
        # Skin reloads start from a click. Kodi focuses its first category when the window initialises after a
        # reload, so the view is saved here before that focus can change the category.
        self.save_view(control_id)
        super().onClick(control_id)

    def onFocus(self, control_id):
        # The restored view is already set, which focus events from restoring it would change, such as a category
        # closing the open group.
        if self.pass_restored_focus(control_id):
            return
        super().onFocus(control_id)


class SkinSettingsGroupListWindow(SkinSettingsWindow):
    """Settings window that lists the groups in view in a group list. Only the settings of the selected group show.

    The group list is filled again only when the groups in view or their settings in view change. The selected group
    stays selected while it is in view, otherwise the first group is selected.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Groups in view with their settings in view, in the order the group list shows them.
        self.listed_groups = ()

    @property
    def group_list(self):
        return self.definition.group_list

    @property
    def group(self):
        """Key of the selected group."""
        return self.getProperty(GROUP_PROPERTY)

    def get_available_groups(self):
        return AvailableGroups(self.definition.ordered_groups, self.window_id).groups

    def get_group_position(self, groups):
        """Position of the selected group among the groups, or else of the first group."""
        return next((position for position, group in enumerate(groups) if group.key == self.group), 0)

    def list_groups(self, groups):
        position = self.get_group_position(groups)
        self.listed_groups = groups
        self.group_list.fill(self, groups)
        self.group_list.select(self, position)
        self.setProperty(GROUP_PROPERTY, groups[position].key if groups else '')

    def update_groups(self):
        groups = self.get_available_groups()
        if groups == self.listed_groups:
            return
        self.list_groups(groups)

    def show_group(self, position):
        """Show the settings of the group at the position in the group list. Below zero while the list is empty."""
        if position < 0:
            return
        group = self.listed_groups[position]
        self.set_description(group.description)
        if group.key == self.group:
            return
        self.setProperty(GROUP_PROPERTY, group.key)
        self.change_view()

    def focus_groups(self, position):
        """Show the group at the position in the group list when the group list receives focus."""
        self.show_group(position)

    def open_group(self):
        """Move to the settings of the selected group."""
        self.setFocusId(SETTINGS_LIST_ID)

    def change_view(self):
        # The selected group decides which settings are in view so it is updated before the search reacts to them.
        self.update_groups()
        super().change_view()

    def get_state_properties(self):
        return {**super().get_state_properties(), GROUP_PROPERTY: self.group}

    def onInit(self):
        # Kodi keeps the window but recreates its group list empty when the skin reloads so the groups are listed
        # again once the view is set. Restoring a view waits for Kodi to focus its control, by when Kodi has drawn the
        # restored view and the groups in view are evaluated against it rather than conditions cached before it.
        self.listed_groups = ()
        super().onInit()
        self.change_view()

    def onAction(self, action):
        super().onAction(action)
        # Close actions that reach here have closed the window, whose group list can no longer be read.
        if action.getId() in CLOSE_ACTIONS or self.getFocusId() != GROUP_LIST_ID:
            return
        self.group_list.onaction(self)


class SkinSettingsGroupMenuWindow(SkinSettingsGroupListWindow):
    """Group list window that shows either the group list or the settings of the selected group.

    Clicking a group opens its settings and back returns to the group list. A new search, tag or search scope, or
    focus on a category, also closes the settings. The skin shows the settings list while the group is open and the
    group list otherwise.
    """

    @property
    def is_group_open(self):
        return bool(self.getProperty(GROUP_OPEN_PROPERTY))

    def open_group(self):
        # The property shows the settings list so it is set before the list is focused.
        self.setProperty(GROUP_OPEN_PROPERTY, 'true')
        super().open_group()

    def close_group(self):
        self.setProperty(GROUP_OPEN_PROPERTY, '')

    def return_to_groups(self):
        self.close_group()
        self.setFocusId(GROUP_LIST_ID)

    def change_search(self):
        self.close_group()
        super().change_search()

    def set_category(self, key):
        # Focusing a category closes the settings even when it is the selected category.
        self.close_group()
        super().set_category(key)

    def get_state_properties(self):
        return {**super().get_state_properties(), GROUP_OPEN_PROPERTY: self.getProperty(GROUP_OPEN_PROPERTY)}

    def onAction(self, action):
        # Back returns from the open settings to the group list rather than closing the window.
        if action.getId() in CLOSE_ACTIONS and self.is_group_open:
            self.return_to_groups()
            return
        super().onAction(action)


class SkinSettingsGroupPopupWindow(SkinSettingsGroupMenuWindow):
    """Group menu window whose group list stays shown while the settings of the selected group are open.

    The skin shows the open settings as a dialog over the group list. Focus reaching the group list closes the
    settings, as leaving a dialog, so the list cannot select another group behind the open settings. Skins can
    disable the group list while the settings are open to keep focus in the settings.
    """

    def focus_groups(self, position):
        self.close_group()
        super().focus_groups(position)


class SkinSettingsGroupDialogWindow(SkinSettingsGroupListWindow):
    """Group list window that opens the settings of a clicked group in a separate dialog supplied by the skin.

    The dialog is shown without waiting for it to close, so the window keeps running the callbacks of both. The dialog
    is given the view properties that the visibility of its settings reads. A skin reload closes the dialog and
    initialises the window again, which restores its view and then opens a new dialog on the same settings.
    """

    def __init__(self, *args, dialog_controller=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.dialog_controller = dialog_controller
        # Dialog of the opened group until the dialog is closed.
        self.settings_dialog = None

    @property
    def selected_group(self):
        return self.definition.groups_by_key[self.group]

    def get_dialog_properties(self):
        return {
            **self.settings_search.properties,
            **self.get_category_properties(self.category),
            **self.get_state_properties(),
            **self.selected_group.header_properties,
        }

    def show_dialog(self, properties, view_state):
        self.settings_dialog = self.dialog_controller.get_window(
            properties=properties,
            view_state=view_state,
            onclose=self.close_dialog,
        )
        self.settings_dialog.show()

    def open_group(self):
        self.show_dialog(self.get_dialog_properties(), SkinSettingsViewState())

    def reopen_dialog(self):
        """Open a new dialog on the settings and focus of the dialog that the skin reload closed."""
        dialog = self.settings_dialog
        dialog.close()
        self.show_dialog(dialog.properties, dialog.view_state)

    def close_dialog(self):
        # Settings changed in the dialog can change the groups in view.
        self.settings_dialog = None
        self.change_view()

    def onInit(self):
        super().onInit()
        if self.settings_dialog is None:
            return
        self.reopen_dialog()
