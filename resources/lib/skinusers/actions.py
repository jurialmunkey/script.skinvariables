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
    def delete_nodes(self, slug):
        if not slug or any(user.slug == slug for user in self.store.users):
            return  # Never remove the default folder or one still in use
        folder = f'{ADDON_DATA}{self.store.skinid}-{slug}/'
        if not xbmcvfs.exists(folder):
            return
        for filename in xbmcvfs.listdir(folder)[1]:
            xbmcvfs.delete(f'{folder}{filename}')
        if not xbmcvfs.rmdir(folder):
            xbmc.log(f'[skinuser_delete] Unable to remove {folder}', xbmc.LOGWARNING)

    def execute(self):
        message = f'{get_localized(32065).format(self.user.meta["name"])}\n{get_localized(32043)}'
        message = f'{message}\n{get_localized(32112)}'
        if not Dialog().yesno(get_localized(32064), message):
            return
        slug = self.user.slug
        self.store.meta.remove(self.user.meta)
        self.store.save()
        self.delete_nodes(slug)
        reload_shortcut_dir()


class ToggleDefaultSkinUser:
    def run(self):
        xbmc.executebuiltin('Skin.ToggleSetting(SkinVariables.SkinUsers.DisableDefaultUser)')
        reload_shortcut_dir()


class AddSkinUser:
    def __init__(self, store):
        self.store = store

    def ask(self, heading, message, nolabel, yeslabel):
        """Yes/No with a cancel button: returns True or False, or None on cancel or back"""
        answer = Dialog().yesnocustom(
            heading, message, customlabel=xbmc.getLocalizedString(222),
            nolabel=nolabel, yeslabel=yeslabel)
        return bool(answer) if answer in (0, 1) else None

    def get_code(self):
        """Return the pin code, None for no code, or False to abort"""
        while True:
            use_code = self.ask(
                get_localized(32055), get_localized(32056),
                xbmc.getLocalizedString(106), xbmc.getLocalizedString(107))
            if use_code is None:
                return False
            if not use_code:
                return
            code = Dialog().input(get_localized(32057), type=INPUT_NUMERIC)
            if not code:
                return False
            repeat = Dialog().input(get_localized(32058), type=INPUT_NUMERIC)
            if not repeat:
                return False
            if repeat == code:
                return str(code)

    def authenticate_source(self, slug):
        """Ask for the pin code of the source user if it has one"""
        user = next((i for i in self.store.users if i.slug == slug), None)
        if not user or not user.code:
            return True  # The default user has no pin code
        code = Dialog().input(f'{user.name}: {get_localized(32057)}', type=INPUT_NUMERIC)
        if not code:
            return False  # Back or cancel
        if str(user.code) == str(code):
            return True
        Dialog().ok(get_localized(32063), get_localized(32060))
        return False

    def get_node_folder(self, slug=''):
        suffix = f'-{slug}' if slug else ''
        return f'{ADDON_DATA}{self.store.skinid}{suffix}/'

    def get_copy_source(self):
        """Return the slug to copy from (empty for default user), None for default settings, or False to abort"""
        use_defaults = self.ask(
            get_localized(32106), get_localized(32108),
            get_localized(32109), get_localized(32105))
        if use_defaults is None:
            return False
        if use_defaults:
            return
        default = DefaultSkinUser()
        sources = [(default.name, '')] + [(user.name, user.slug) for user in self.store.users]
        index = Dialog().select(get_localized(32106), [name for name, _ in sources])
        return sources[index][1] if index >= 0 else False

    def copy_nodes(self, source, slug):
        target = self.get_node_folder(slug)
        files = [i for i in xbmcvfs.listdir(source)[1] if i.endswith('.json') and not i.startswith('.')]
        xbmcvfs.mkdirs(target)
        failed = [i for i in files if not xbmcvfs.copy(f'{source}{i}', f'{target}{i}')]
        if failed:
            Dialog().ok(get_localized(32106), f'{get_localized(32107)}\n{", ".join(failed)}')

    def get_unique_slug(self, slug):
        """Keep the name readable but never share a folder: user-Name, user-Name_2, ..."""
        taken = {user.slug.lower() for user in self.store.users}
        candidate, number = slug, 1
        while candidate.lower() in taken or xbmcvfs.exists(self.get_node_folder(candidate)):
            number += 1
            candidate = f'{slug}_{number}'
        return candidate

    def run(self):
        name = Dialog().input(get_localized(32054))
        if not name:
            return
        code = self.get_code()
        if code is False:
            return
        user = NewSkinUser(name, code)
        slug = user.meta['slug'] = self.get_unique_slug(user.slug)
        source = self.get_copy_source()  # Ask before saving so the new user is not listed
        if source is False:
            return  # List was closed, nothing has been saved yet
        if source is not None:
            if not self.authenticate_source(source):
                return
            if not Dialog().yesno(
                    get_localized(32106), get_localized(32110),
                    nolabel=xbmc.getLocalizedString(222), yeslabel=get_localized(32111)):
                return  # Nothing has been saved yet
            self.copy_nodes(self.get_node_folder(source), slug)
            copied = xbmcvfs.listdir(self.get_node_folder(slug))[1]
            xbmc.log(f'[skinuser_copy] {self.get_node_folder(source)} -> {slug}: {copied}', xbmc.LOGINFO)
        self.store.meta.append(user.meta)
        self.store.save()
        reload_shortcut_dir()
