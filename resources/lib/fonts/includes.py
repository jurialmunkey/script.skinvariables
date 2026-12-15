# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import re
import xml.etree.ElementTree as ET
import xbmc
import xbmcvfs
from copy import deepcopy
from jurialmunkey.ftools import cached_property


PARAM_REGEX = re.compile(r'\$PARAM\[(.*?)\]')


def is_included(node):
    condition = node.get('condition')
    return not condition or xbmc.getCondVisibility(condition)


class IncludeDefinition:
    """ Named skin include with the default values of its params """

    def __init__(self, node):
        self.node = node

    @cached_property
    def definition(self):
        return self.get_definition()

    def get_definition(self):
        definition = self.node.find('definition')
        return self.node if definition is None else definition

    @cached_property
    def defaults(self):
        return self.get_defaults()

    def get_defaults(self):
        if self.definition is self.node:
            return {}
        return {param.get('name'): param.text or '' for param in self.node.iterfind('param')}


class SkinIncludes:
    """ Named includes of the skin, loaded lazily in document order so that the first definition wins """

    def __init__(self, folder):
        self.folder = folder
        self.includes = {}
        self.pending = self.walk('Includes.xml')

    def get_root(self, filename):
        with xbmcvfs.File(f'special://skin/{self.folder}/{filename}') as file:
            return ET.fromstring(file.read())

    def walk(self, filename):
        for node in self.get_root(filename).iterfind('include'):
            yield from self.walk_node(node)

    def walk_node(self, node):
        if not node.get('file'):
            return [node]
        if not is_included(node):
            return []
        return self.walk(node.get('file'))

    def add_include(self, node):
        if node.get('name'):
            self.includes.setdefault(node.get('name'), IncludeDefinition(node))

    def load_include(self, name):
        for node in self.pending:
            self.add_include(node)
            if name in self.includes:
                return

    def get_include(self, name):
        if name not in self.includes:
            self.load_include(name)
        return self.includes[name]


class ParamSubstitution:
    """ Copy of an element with $PARAM[name] replaced throughout; undefined params are empty """

    def __init__(self, element, params):
        self.element = deepcopy(element)
        self.params = params

    def get_param(self, match):
        return self.params.get(match.group(1), '')

    def get_substituted(self, text):
        return PARAM_REGEX.sub(self.get_param, text or '')

    def substitute_node(self, node):
        node.text = self.get_substituted(node.text)
        node.tail = self.get_substituted(node.tail)
        node.attrib.update({key: self.get_substituted(value) for key, value in node.attrib.items()})

    @cached_property
    def result(self):
        return self.get_result()

    def get_result(self):
        for node in self.element.iter():
            self.substitute_node(node)
        return self.element


class IncludeCall:
    """ An <include> node replaced by the params substituted contents of its definition """

    def __init__(self, includes, node):
        self.includes = includes
        self.node = node

    @cached_property
    def name(self):
        return self.get_name()

    def get_name(self):
        return self.node.get('content') or self.node.text.strip()

    @cached_property
    def include(self):
        return self.get_include()

    def get_include(self):
        return self.includes.get_include(self.name)

    @cached_property
    def params(self):
        return self.get_params()

    def get_params(self):
        params = {param.get('name'): param.text or '' for param in self.node.iterfind('param')}
        return {**self.include.defaults, **params}

    @cached_property
    def nodes(self):
        return self.get_nodes()

    def get_nodes(self):
        if not is_included(self.node):
            return []
        return [ParamSubstitution(child, self.params).result for child in self.include.definition]

    @cached_property
    def elements(self):
        return self.get_elements()

    def get_elements(self):
        return IncludeExpansion(self.includes, self.nodes).elements


class IncludeExpansion:
    """ Sibling nodes with any <include> nodes among them expanded recursively """

    def __init__(self, includes, nodes):
        self.includes = includes
        self.nodes = nodes

    def get_expanded(self, node):
        if node.tag != 'include':
            return [node]
        return IncludeCall(self.includes, node).elements

    @cached_property
    def elements(self):
        return self.get_elements()

    def get_elements(self):
        return [
            element
            for node in self.nodes
            for element in self.get_expanded(node)
        ]
