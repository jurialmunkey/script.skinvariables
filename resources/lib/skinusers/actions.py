# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import xbmc
import xbmcvfs
from xbmcgui import Dialog, INPUT_NUMERIC
from jurialmunkey.ftools import cached_property
from resources.lib.kodiutils import get_localized
from resources.lib.shortcuts.futils import ADDON_DATA, reload_shortcut_dir
from resources.lib.skinusers.model import DefaultSkinUser, NewSkinUser


class SkinUserAction:
    """Authenticate a selected user before running a protected action."""

    def __init__(self, store, slug):
        self.store = store
        self.slug = slug

    @cached_property
    def user(self):
        return self.get_user()

    def get_user(self):
        return self.store.get_user(self.slug)

    def authenticate(self):
        if not self.user.code:
            return True
        code = Dialog().input(get_localized(32057), type=INPUT_NUMERIC)
        if str(self.user.code) == str(code):
            return True
        Dialog().ok(get_localized(32063), get_localized(32060))
        return False

    def run(self):
        if self.authenticate():
            self.execute()

    def execute(self):
        raise NotImplementedError


class RenameSkinUser(SkinUserAction):
    def execute(self):
        name = Dialog().input(get_localized(32066), defaultt=self.user.meta.get('name', ''))
        if not name:
            return
        self.user.meta['name'] = name
        self.store.save()
        reload_shortcut_dir()


class DeleteSkinUser(SkinUserAction):
    def execute(self):
        message = f'{get_localized(32065).format(self.user.meta["name"])}\n{get_localized(32043)}'
        if not Dialog().yesno(get_localized(32064), message):
            return
        self.store.meta.remove(self.user.meta)
        self.store.save()
        reload_shortcut_dir()


class ToggleDefaultSkinUser:
    def run(self):
        xbmc.executebuiltin('Skin.ToggleSetting(SkinVariables.SkinUsers.DisableDefaultUser)')
        reload_shortcut_dir()


class AddSkinUser:
    def __init__(self, store):
        self.store = store

    def get_code(self):
        while Dialog().yesno(get_localized(32055), get_localized(32056)):
            code = Dialog().input(get_localized(32057), type=INPUT_NUMERIC)
            if not code:
                return
            if Dialog().input(get_localized(32058), type=INPUT_NUMERIC) == code:
                return str(code)

    def get_node_folder(self, slug=''):
        suffix = f'-{slug}' if slug else ''
        return f'{ADDON_DATA}{self.store.skinid}{suffix}/'

    def get_copy_source(self):
        """Return the slug to copy from (empty for default user), or None for default settings"""
        use_defaults = Dialog().yesno(
            get_localized(32106), get_localized(32108),
            nolabel=get_localized(32109), yeslabel=get_localized(32105))
        if use_defaults:
            return
        default = DefaultSkinUser()
        sources = [(default.name, '')] + [(user.name, user.slug) for user in self.store.users]
        index = Dialog().select(get_localized(32106), [name for name, _ in sources])
        return sources[index][1] if index >= 0 else None

    def copy_nodes(self, source, slug):
        target = self.get_node_folder(slug)
        files = [i for i in xbmcvfs.listdir(source)[1] if i.endswith('.json') and not i.startswith('.')]
        xbmcvfs.mkdirs(target)
        failed = [i for i in files if not xbmcvfs.copy(f'{source}{i}', f'{target}{i}')]
        if failed:
            Dialog().ok(get_localized(32106), f'{get_localized(32107)}\n{", ".join(failed)}')

    def run(self):
        name = Dialog().input(get_localized(32054))
        if not name:
            return
        user = NewSkinUser(name, self.get_code())
        source = self.get_copy_source()  # Ask before saving so the new user is not listed
        if source is not None:
            if not Dialog().yesno(
                    get_localized(32106), get_localized(32110),
                    nolabel=xbmc.getLocalizedString(222), yeslabel=get_localized(32111)):
                return  # Nothing has been saved yet
            self.copy_nodes(self.get_node_folder(source), user.slug)
            copied = xbmcvfs.listdir(self.get_node_folder(user.slug))[1]
            xbmc.log(f'[skinuser_copy] {self.get_node_folder(source)} -> {user.slug}: {copied}', xbmc.LOGINFO)
        self.store.meta.append(user.meta)
        self.store.save()
        reload_shortcut_dir()
