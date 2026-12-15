# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import re
from itertools import islice
from jurialmunkey.ftools import cached_property
from jurialmunkey.parser import parse_paramstring


LOOKUP_REGEX = r'\$LOOKUP\[(.*?)\]'


class MenuLookup:
    """ Value of the menu item at index (default 0) among the items that match every filter """

    def __init__(self, lookup, skin, menu, item=None, node=None, mode=None, guid=None, index=0, **kwargs):
        self.lookup = lookup
        self.skin = skin
        self.menu = menu
        self.item = item
        self.node = node
        self.mode = mode
        self.guid = guid
        self.index = int(index)
        self.filters = {key[7:]: value for key, value in kwargs.items() if key.startswith('filter_')}

    @cached_property
    def directory(self):
        return self.get_directory()

    def get_directory(self):
        from resources.lib.shortcuts.node.controller import ListGetShortcutsNode
        directory = ListGetShortcutsNode(None, None)
        directory.refresh = True
        directory.skin = self.skin
        directory.menu = self.menu
        directory.item = self.item
        directory.node = self.node
        directory.mode = self.mode
        directory.guid = self.guid
        directory.edit = False
        return directory

    def matches(self, item):
        return all(key in item and item[key] == value for key, value in self.filters.items())

    @cached_property
    def result(self):
        return self.get_result()

    def get_result(self):
        if not self.directory.menunode:
            return ''
        items = (item if isinstance(item, dict) else {'value': item} for item in self.directory.menunode)
        items = (item for item in items if self.matches(item) and item)
        item = next(islice(items, self.index, None), None)
        return (item.get(self.lookup) or '') if item else ''


def get_menunode_lookup(lookup, skin, menu, item=None, node=None, mode=None, guid=None, index=0, **kwargs):
    return MenuLookup(lookup, skin, menu, item, node, mode, guid, index, **kwargs).result


def parse_lookup(string, skin):
    """ $LOOKUP[lookup_key?menu=sidemenu&filter_guid=xyz&index=0] """
    match = re.search(LOOKUP_REGEX, string)
    if not match:
        return string
    lookup, paramstring = match.group(1).split('?', 1)
    params = parse_paramstring(paramstring)
    output = get_menunode_lookup(lookup, skin=skin, **params)
    string = string.replace(match.group(0), output)
    return parse_lookup(string, skin)
