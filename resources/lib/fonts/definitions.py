# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import re
import xml.etree.ElementTree as ET
import xbmcvfs
from jurialmunkey.ftools import cached_property
from jurialmunkey.jsnrpc import get_jsonrpc
from resources.lib.fonts.includes import IncludeExpansion, SkinIncludes
from resources.lib.fonts.truetype import TrueTypeFont


FONTSET_SETTING = 'lookandfeel.font'
FONT_FOLDERS = ('special://skin/fonts', 'special://home/media/Fonts', 'special://xbmc/media/Fonts')
BOLD_STYLES = {'bold', 'bolditalics'}
LIGHT_STYLES = {'light', 'lighten'}
BOLD_STRENGTH = 24
LIGHT_STRENGTH = -48


def capitalize_words(text):
    return re.sub(r'(^|\s)(\S)', lambda match: match.group(1) + match.group(2).upper(), text)


CASE_STYLES = {'uppercase': str.upper, 'lowercase': str.lower, 'capitalize': capitalize_words}


class FontFiles(dict):
    """ Font files read once per build and shared between font definitions """

    def __missing__(self, filepath):
        with xbmcvfs.File(filepath) as file:
            self[filepath] = TrueTypeFont(file.readBytes())
        return self[filepath]


class FontDefinition:
    """ A <font> of the active fontset and the skin coordinate widths of its characters """

    def __init__(self, element, fontfiles):
        self.element = element
        self.fontfiles = fontfiles

    def get_value(self, tag, default=''):
        return (self.element.findtext(tag) or default).strip()

    @cached_property
    def name(self):
        return self.get_name()

    def get_name(self):
        return self.get_value('name')

    @cached_property
    def filename(self):
        return self.get_filename()

    def get_filename(self):
        return self.get_value('filename')

    @cached_property
    def size(self):
        return self.get_size()

    def get_size(self):
        return float(self.get_value('size', '20'))

    @cached_property
    def aspect(self):
        return self.get_aspect()

    def get_aspect(self):
        return float(self.get_value('aspect', '1'))

    @cached_property
    def styles(self):
        return self.get_styles()

    def get_styles(self):
        return set(self.get_value('style').lower().split())

    @cached_property
    def filepath(self):
        return self.get_filepath()

    def get_filepath(self):
        """ Full paths are used as given; bare filenames are looked up in the skin then the Kodi font folders """
        if ':' in self.filename or self.filename.startswith('/'):
            return self.filename
        filepaths = (f'{folder}/{self.filename}' for folder in FONT_FOLDERS)
        return next(filepath for filepath in filepaths if xbmcvfs.exists(filepath))

    @cached_property
    def truetype(self):
        return self.get_truetype()

    def get_truetype(self):
        return self.fontfiles[self.filepath]

    @cached_property
    def scale(self):
        return self.get_scale()

    def get_scale(self):
        return self.size * self.aspect / self.truetype.units_per_em

    @cached_property
    def strength(self):
        return self.get_strength()

    def get_strength(self):
        """ Kodi emboldens or lightens glyph outlines synthetically, widening or narrowing each advance """
        if self.styles & BOLD_STYLES:
            return self.size / BOLD_STRENGTH
        if self.styles & LIGHT_STYLES:
            return self.size / LIGHT_STRENGTH
        return 0

    @cached_property
    def case_styles(self):
        return self.get_case_styles()

    def get_case_styles(self):
        return [CASE_STYLES[style] for style in self.styles if style in CASE_STYLES]

    def get_cased(self, text):
        for case_style in self.case_styles:
            text = case_style(text)
        return text

    def get_character_width(self, character):
        return self.truetype.get_advance(character) * self.scale + self.strength


class SkinFonts:
    """ Font definitions of the active fontset in the Font.xml of a skin folder """

    def __init__(self, folder):
        self.folder = folder
        self.fontfiles = FontFiles()

    @cached_property
    def root(self):
        return self.get_root()

    def get_root(self):
        with xbmcvfs.File(f'special://skin/{self.folder}/Font.xml') as file:
            return ET.fromstring(file.read())

    @cached_property
    def fontset_id(self):
        return self.get_fontset_id()

    def get_fontset_id(self):
        return get_jsonrpc('Settings.GetSettingValue', {'setting': FONTSET_SETTING})['result']['value']

    @cached_property
    def fontset(self):
        return self.get_fontset()

    def get_fontset(self):
        """ Kodi falls back to the first fontset when the selected one is not in the skin """
        fontsets = self.root.findall('fontset')
        return next((fontset for fontset in fontsets if fontset.get('id') == self.fontset_id), fontsets[0])

    @cached_property
    def includes(self):
        return self.get_includes()

    def get_includes(self):
        return SkinIncludes(self.folder)

    @cached_property
    def definitions(self):
        return self.get_definitions()

    def get_definitions(self):
        """ Reversed so that the first definition of a font name wins, as in Kodi """
        elements = IncludeExpansion(self.includes, list(self.fontset)).elements
        fonts = [FontDefinition(element, self.fontfiles) for element in elements if element.tag == 'font']
        return {font.name: font for font in reversed(fonts)}

    def get_font(self, name):
        return self.definitions[name]
