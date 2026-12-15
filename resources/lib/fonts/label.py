# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import re
from jurialmunkey.ftools import cached_property


LINEBREAK_REGEX = re.compile(r'\[CR\]')
FORMATTING_REGEX = re.compile(r'\[/?(?:B|I|LIGHT|UPPERCASE|LOWERCASE|CAPITALIZE|COLOR(?: [^\]]*)?)\]')
TABS_REGEX = re.compile(r'\[TABS\].*?\[/TABS\]')


class LabelWidth:
    """ Skin coordinate width of label text in a font, measured as Kodi measures an auto width label """

    def __init__(self, label, font):
        self.label = label
        self.font = font

    @cached_property
    def text(self):
        return self.get_text()

    def get_text(self):
        text = LINEBREAK_REGEX.sub('\n', self.label)
        text = TABS_REGEX.sub('', text)
        return FORMATTING_REGEX.sub('', text)

    @cached_property
    def lines(self):
        return self.get_lines()

    def get_lines(self):
        return self.font.get_cased(self.text).split('\n')

    def get_line_width(self, line):
        return sum(self.font.get_character_width(character) for character in line)

    @cached_property
    def width(self):
        return self.get_width()

    def get_width(self):
        return max(self.get_line_width(line) for line in self.lines)
