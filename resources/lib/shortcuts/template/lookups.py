# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
from jurialmunkey.ftools import cached_property
from resources.lib.shortcuts.node.lookup import parse_lookup
from resources.lib.shortcuts.template.common import FormatDict


class TemplateLookups:
    """ Generator params from $LOOKUP values, evaluated in order so that later lookups can use earlier ones """

    def __init__(self, items, skinid, params):
        self.items = items
        self.skinid = skinid
        self.params = FormatDict(params)

    def get_value(self, value):
        return parse_lookup(value.format_map(self.params), self.skinid)

    def add_value(self, name, value):
        self.params[name] = self.get_value(value)
        return self.params[name]

    @cached_property
    def values(self):
        return self.get_values()

    def get_values(self):
        return {name: self.add_value(name, value) for name, value in self.items.items()}
