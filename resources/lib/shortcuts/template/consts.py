# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import math
import xbmc
from xml.sax.saxutils import escape
from jurialmunkey.ftools import cached_property
from jurialmunkey.parser import parse_math
from resources.lib.fonts.definitions import SkinFonts
from resources.lib.fonts.label import LabelWidth
from resources.lib.operations import check_and_conditions
from resources.lib.shortcuts.template.common import FormatDict
from resources.lib.xmlhelper.serializer import make_xml_itertxt
from resources.lib.xmlhelper.skin import SkinFolders


class TemplateConstRules:
    """ Definition picked from value entries as the scripting engine picks values: the first match wins

    Strings are shorthand for a definition of only content. Entries with rules match when all of their
    rules pass after braces are filled, and their value is then picked in the same way. Lists are searched
    in order. None means that no entry matched.
    """

    def __init__(self, entries, params):
        self.entries = entries if isinstance(entries, list) else [entries]
        self.params = params

    def check_rules(self, rules):
        return check_and_conditions([rule.format_map(self.params) for rule in rules])

    def get_entry_choice(self, entry):
        if isinstance(entry, str):
            return {'content': entry}
        if isinstance(entry, list):
            return TemplateConstRules(entry, self.params).choice
        if 'rules' not in entry:
            return entry
        if self.check_rules(entry['rules']):
            return TemplateConstRules(entry['value'], self.params).choice

    @cached_property
    def choice(self):
        return self.get_choice()

    def get_choice(self):
        choices = (self.get_entry_choice(entry) for entry in self.entries)
        return next((choice for choice in choices if choice is not None), None)


class TemplateConst:
    """ Skin constant evaluated directly; numeric when min, max or pad is given """

    numeric_keys = ('min', 'max', 'pad')

    def __init__(self, name, item, parent):
        self.name = name
        self.item = item
        self.parent = parent

    def get_evaluated(self, value):
        """ Earlier constants and params fill braces, then Kodi resolves info labels, then $MATH is calculated """
        value = value.format_map(self.parent.params)
        value = xbmc.getInfoLabel(value) if '$' in value else value
        return parse_math(value)

    def get_number(self, key, default):
        return float(self.get_evaluated(self.item[key])) if key in self.item else default

    @cached_property
    def content(self):
        return self.get_content()

    def get_content(self):
        return self.get_evaluated(self.item['content'])

    @cached_property
    def pad(self):
        return self.get_pad()

    def get_pad(self):
        return self.get_number('pad', 0)

    @cached_property
    def minimum(self):
        return self.get_minimum()

    def get_minimum(self):
        return self.get_number('min', -math.inf)

    @cached_property
    def maximum(self):
        return self.get_maximum()

    def get_maximum(self):
        return self.get_number('max', math.inf)

    @cached_property
    def is_numeric(self):
        return self.get_is_numeric()

    def get_is_numeric(self):
        return any(key in self.item for key in self.numeric_keys)

    @cached_property
    def measure(self):
        return self.get_measure()

    def get_measure(self):
        return float(self.content)

    @cached_property
    def size(self):
        return self.get_size()

    def get_size(self):
        """ Padding is added to both sides before clamping, as Kodi does with textoffsetx """
        return min(max(self.measure + self.pad * 2, self.minimum), self.maximum)

    def get_formatted_size(self):
        return f'{self.size:.0f}'

    @cached_property
    def value(self):
        return self.get_value()

    def get_value(self):
        return self.get_formatted_size() if self.is_numeric else self.content

    @cached_property
    def result(self):
        return self.get_result()

    def get_result(self):
        return {'tag': 'constant', 'attrib': {'name': self.name}, 'content': escape(self.value)}


class FontTemplateConst(TemplateConst):
    """ Skin constant of the auto width of the content as a label in a font of the active fontset """

    def get_is_numeric(self):
        return True

    @cached_property
    def font(self):
        return self.get_font()

    def get_font(self):
        return self.parent.fonts.get_font(self.item['font'])

    def get_measure(self):
        return LabelWidth(self.content, self.font).width

    def get_formatted_size(self):
        """ Rounded up so that the label is never truncated """
        return f'{math.ceil(self.size)}'


class TemplateConsts:
    """ Skin constants evaluated in order so that later constants can use earlier ones in braces

    Constants whose value entries have no match are left out, leaving their braces empty.
    """

    def __init__(self, items, params):
        self.items = items
        self.params = FormatDict(params)

    @cached_property
    def fonts(self):
        return self.get_fonts()

    def get_fonts(self):
        return SkinFonts(SkinFolders().default_folder)

    def get_const(self, name, item):
        if 'font' in item:
            return FontTemplateConst(name, item, self)
        return TemplateConst(name, item, self)

    def add_const(self, name, entries):
        item = TemplateConstRules(entries, self.params).choice
        if item is None:
            return
        const = self.get_const(name, item)
        self.params[name] = const.value
        return const

    @cached_property
    def consts(self):
        return self.get_consts()

    def get_consts(self):
        consts = (self.add_const(name, entries) for name, entries in self.items.items())
        return [const for const in consts if const is not None]

    @cached_property
    def values(self):
        return self.get_values()

    def get_values(self):
        return {const.name: const.value for const in self.consts}

    @cached_property
    def text(self):
        return self.get_text()

    def get_text(self):
        return make_xml_itertxt([const.result for const in self.consts])
