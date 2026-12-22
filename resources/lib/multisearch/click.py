# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
from jurialmunkey.ftools import cached_property
from resources.lib.operations import RuleOperations
from resources.lib.shortcuts.futils import read_meta_from_file


CLICK_FILE = 'special://skin/shortcuts/skinvariables-multisearch-click.json'


class ResultClickActions:
    """Actions of the skin to run in place of opening the clicked search result.

    The file has the same format as the rules files of run_executebuiltin. Its rules can read the clicked result with
    ListItem infolabels. Search results do not set ListItem.IsFolder so the is_folder value is true or false instead.
    A result opens as usual when no rule gives an action or the skin does not have the file.
    """

    def __init__(self, filepath=None):
        self.filepath = filepath or CLICK_FILE

    @cached_property
    def meta(self):
        return self.get_meta()

    def get_meta(self):
        return read_meta_from_file(self.filepath) or {'actions': []}

    def get_actions(self, result):
        is_folder = 'true' if result.item.is_folder else 'false'
        return RuleOperations(self.meta, is_folder=is_folder).get_actions_list(self.meta['actions'])
