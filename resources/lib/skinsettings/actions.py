# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html


class SettingAction:
    """Builtin of a setting definition that Kodi runs as an onclick. Actions without a condition always run."""

    def __init__(self, meta):
        self.meta = meta

    @property
    def action(self):
        return self.meta['action']

    @property
    def condition(self):
        return self.meta.get('condition', '')

    @property
    def override(self):
        attrib = {'condition': self.condition} if self.condition else {}
        return ('onclick', self.action, attrib)


class SettingActions:
    """Builtins of a setting definition, in the order that Kodi runs them."""

    def __init__(self, metas):
        self.actions = [SettingAction(meta) for meta in metas]

    @property
    def overrides(self):
        return [action.override for action in self.actions]
