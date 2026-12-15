# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import struct
from bisect import bisect_left
from jurialmunkey.ftools import cached_property


MISSING_GLYPH = 0


class CmapTable:
    """ Character to glyph lookup from one cmap subtable """

    def __init__(self, data, offset):
        self.data = data
        self.offset = offset

    def unpack(self, fmt, position):
        return struct.unpack_from(fmt, self.data, self.offset + position)

    def get_glyph(self, codepoint):
        raise NotImplementedError


class CmapFormat4(CmapTable):
    """ Segment mapping to delta values for the Basic Multilingual Plane """

    @cached_property
    def segment_count(self):
        return self.get_segment_count()

    def get_segment_count(self):
        return self.unpack('>H', 6)[0] // 2

    def get_segment_array(self, position):
        return self.unpack(f'>{self.segment_count}H', position)

    @cached_property
    def end_codes(self):
        return self.get_end_codes()

    def get_end_codes(self):
        return self.get_segment_array(14)

    @cached_property
    def start_codes(self):
        return self.get_start_codes()

    def get_start_codes(self):
        return self.get_segment_array(16 + self.segment_count * 2)

    @cached_property
    def id_deltas(self):
        return self.get_id_deltas()

    def get_id_deltas(self):
        return self.get_segment_array(16 + self.segment_count * 4)

    @cached_property
    def range_offsets_position(self):
        return self.get_range_offsets_position()

    def get_range_offsets_position(self):
        return 16 + self.segment_count * 6

    @cached_property
    def range_offsets(self):
        return self.get_range_offsets()

    def get_range_offsets(self):
        return self.get_segment_array(self.range_offsets_position)

    def get_range_glyph(self, segment, codepoint):
        position = (
            self.range_offsets_position
            + segment * 2
            + self.range_offsets[segment]
            + (codepoint - self.start_codes[segment]) * 2
        )
        glyph = self.unpack('>H', position)[0]
        return (glyph + self.id_deltas[segment]) % 65536 if glyph else MISSING_GLYPH

    def get_glyph(self, codepoint):
        segment = bisect_left(self.end_codes, codepoint)
        if segment == self.segment_count or self.start_codes[segment] > codepoint:
            return MISSING_GLYPH
        if self.range_offsets[segment]:
            return self.get_range_glyph(segment, codepoint)
        return (codepoint + self.id_deltas[segment]) % 65536


class CmapFormat12(CmapTable):
    """ Segmented coverage of the full Unicode range """

    @cached_property
    def groups(self):
        return self.get_groups()

    def get_groups(self):
        count = self.unpack('>I', 12)[0]
        return [self.unpack('>III', 16 + index * 12) for index in range(count)]

    @cached_property
    def end_codes(self):
        return self.get_end_codes()

    def get_end_codes(self):
        return [end_code for _, end_code, _ in self.groups]

    def get_glyph(self, codepoint):
        index = bisect_left(self.end_codes, codepoint)
        if index == len(self.groups) or self.groups[index][0] > codepoint:
            return MISSING_GLYPH
        start_code, _, start_glyph = self.groups[index]
        return start_glyph + codepoint - start_code


class TrueTypeFont:
    """ Glyph advance widths read from the tables of a TrueType or OpenType font file """

    cmap_classes = {4: CmapFormat4, 12: CmapFormat12}
    unicode_encodings = {(3, 1), (3, 10)}

    def __init__(self, data):
        self.data = data

    def unpack(self, fmt, position):
        return struct.unpack_from(fmt, self.data, position)

    @cached_property
    def tables(self):
        return self.get_tables()

    def get_tables(self):
        count = self.unpack('>H', 4)[0]
        records = (self.unpack('>4sIII', 12 + index * 16) for index in range(count))
        return {tag.decode('latin-1'): offset for tag, _, offset, _ in records}

    @cached_property
    def units_per_em(self):
        return self.get_units_per_em()

    def get_units_per_em(self):
        return self.unpack('>H', self.tables['head'] + 18)[0]

    @cached_property
    def metrics_count(self):
        return self.get_metrics_count()

    def get_metrics_count(self):
        return self.unpack('>H', self.tables['hhea'] + 34)[0]

    @cached_property
    def advances(self):
        return self.get_advances()

    def get_advances(self):
        return self.unpack('>' + 'Hh' * self.metrics_count, self.tables['hmtx'])[::2]

    def is_unicode_encoding(self, platform, encoding):
        return platform == 0 or (platform, encoding) in self.unicode_encodings

    @cached_property
    def cmap_subtables(self):
        return self.get_cmap_subtables()

    def get_cmap_subtables(self):
        """ Unicode subtables in a supported format as (format, offset) pairs """
        cmap = self.tables['cmap']
        count = self.unpack('>H', cmap + 2)[0]
        records = (self.unpack('>HHI', cmap + 4 + index * 8) for index in range(count))
        subtables = (
            (self.unpack('>H', cmap + offset)[0], cmap + offset)
            for platform, encoding, offset in records
            if self.is_unicode_encoding(platform, encoding)
        )
        return [subtable for subtable in subtables if subtable[0] in self.cmap_classes]

    @cached_property
    def cmap(self):
        return self.get_cmap()

    def get_cmap(self):
        """ Prefer the full Unicode range of format 12 over the format 4 Basic Multilingual Plane """
        cmap_format, offset = max(self.cmap_subtables)
        return self.cmap_classes[cmap_format](self.data, offset)

    def get_advance(self, character):
        """ Advance width in font units; glyphs beyond the metrics share the last advance """
        glyph = self.cmap.get_glyph(ord(character))
        return self.advances[min(glyph, self.metrics_count - 1)]
