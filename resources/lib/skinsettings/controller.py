# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
from jurialmunkey.ftools import cached_property
from resources.lib.scriptwindow.controller import ScriptWindowController, ScriptWindowFile
from resources.lib.skinsettings.definition import GroupListDefinition, SkinSettingsDefinition
from resources.lib.skinsettings.dialog import SkinSettingsDialog
from resources.lib.skinsettings.state import SkinSettingsViewState
from resources.lib.skinsettings.template import (
    GroupDialogTemplate,
    GroupDialogWindowTemplate,
    get_skinsettings_template,
)
from resources.lib.skinsettings.window import (
    SkinSettingsGroupDialogWindow,
    SkinSettingsGroupListWindow,
    SkinSettingsGroupMenuWindow,
    SkinSettingsGroupPopupWindow,
    SkinSettingsWindow,
)


class SkinSettingsWindowFile(ScriptWindowFile):
    basefolder = 'special://profile/addon_data/script.skinvariables/skinsettings/'
    filename = 'script-skinvariables-skinsettings-generated.xml'

    def __init__(self, folder, definition):
        super().__init__(folder)
        self.definition = definition

    def get_template(self):
        return get_skinsettings_template(self.folder, self.definition)


class GroupDialogWindowFile(SkinSettingsWindowFile):
    """Settings window of the dialog group mode, which the skin must supply a template for."""

    def get_template(self):
        return GroupDialogWindowTemplate(self.folder, self.definition)


class SkinSettingsDialogFile(SkinSettingsWindowFile):
    """Dialog of the dialog group mode, which the skin must supply a template for."""

    filename = 'script-skinvariables-skinsettings-dialog-generated.xml'

    def get_template(self):
        return GroupDialogTemplate(self.folder, self.definition)


class DefinitionWindowController(ScriptWindowController):
    """Controller of a window that shows the items of a skin settings definition."""

    window_file_class = SkinSettingsWindowFile

    def get_window_file(self, folder):
        return self.window_file_class(folder, self.definition)

    def get_window_kwargs(self):
        return {'definition': self.definition}


class SkinSettingsDialogController(DefinitionWindowController):
    """Writes the dialog of the dialog group mode and builds it for the settings window, which shows it."""

    window_file_class = SkinSettingsDialogFile
    window_class = SkinSettingsDialog

    def __init__(self, definition):
        self.definition = definition


class SkinSettingsController(DefinitionWindowController):
    window_class = SkinSettingsWindow
    definition_class = SkinSettingsDefinition

    def __init__(self, filepath):
        self.filepath = filepath

    @cached_property
    def definition(self):
        return self.definition_class(self.filepath)

    def get_view_state(self):
        """View of the newly opened window."""
        return SkinSettingsViewState()

    def run(self):
        # Kodi keeps the window open when the skin reloads so the window restores its own view.
        self.write()
        return self.show(view_state=self.get_view_state())


class SkinSettingsGroupListController(SkinSettingsController):
    """Settings window whose groups are listed in a group list placed by the skin."""

    window_class = SkinSettingsGroupListWindow
    definition_class = GroupListDefinition


class SkinSettingsGroupMenuController(SkinSettingsGroupListController):
    """Settings window that shows the group list until a group is clicked, then the settings of that group."""

    window_class = SkinSettingsGroupMenuWindow


class SkinSettingsGroupPopupController(SkinSettingsGroupMenuController):
    """Settings window that opens the settings of a clicked group over the group list, which stays shown."""

    window_class = SkinSettingsGroupPopupWindow


class SkinSettingsGroupDialogController(SkinSettingsGroupListController):
    """Settings window that opens the settings of a clicked group in a separate dialog. The skin supplies both."""

    window_class = SkinSettingsGroupDialogWindow
    window_file_class = GroupDialogWindowFile

    @cached_property
    def dialog_controller(self):
        return SkinSettingsDialogController(self.definition)

    def get_window_kwargs(self):
        return {**super().get_window_kwargs(), 'dialog_controller': self.dialog_controller}

    def write(self):
        super().write()
        self.dialog_controller.write()


# Controllers by the groups param. Group labels are shown in the settings list when the param is not given.
GROUP_CONTROLLER_CLASSES = {
    'list': SkinSettingsGroupListController,
    'drilldown': SkinSettingsGroupMenuController,
    'popup': SkinSettingsGroupPopupController,
    'dialog': SkinSettingsGroupDialogController,
}


def run_skinsettings(run_skinsettings, groups=None, **kwargs):
    GROUP_CONTROLLER_CLASSES.get(groups, SkinSettingsController)(run_skinsettings).run()
